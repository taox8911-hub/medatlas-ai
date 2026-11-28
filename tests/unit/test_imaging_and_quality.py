from __future__ import annotations

import hashlib
from io import BytesIO

import pytest
from pydicom.dataset import FileDataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian, generate_uid

from modules.common import (
    CorruptInputError,
    QualityInsufficientError,
)
from modules.medical_chart.ecg import analyze_ecg_document
from modules.medical_chart.temperature import (
    AxisCalibration,
    ChartCalibrationError,
    analyze_temperature_chart,
)
from modules.medical_imaging import (
    OrthancClient,
    OrthancUnavailableError,
    anonymize_dataset,
    has_phi,
    read_dicom,
)
from modules.medical_imaging.inference import (
    SeriesVolume,
    load_series_volume,
    run_torchscript_segmentation,
)
from modules.medical_imaging.monai_adapter import ModelSpec, run_segmentation
from modules.quality_control import (
    sha256_bytes,
    verify_ecg_export,
    verify_file_checksum,
    verify_ocr_export,
)


def synthetic_dicom() -> bytes:
    file_meta = FileMetaDataset()
    file_meta.MediaStorageSOPClassUID = "1.2.840.10008.5.1.4.1.1.2"
    file_meta.MediaStorageSOPInstanceUID = generate_uid()
    file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
    dataset = FileDataset(None, {}, file_meta=file_meta, preamble=b"\0" * 128)
    dataset.SOPInstanceUID = file_meta.MediaStorageSOPInstanceUID
    dataset.StudyInstanceUID = generate_uid()
    dataset.SeriesInstanceUID = generate_uid()
    dataset.Modality = "CT"
    dataset.PatientName = "Test^Patient"
    dataset.PatientID = "MRN-12345"
    dataset.PatientBirthDate = "19800101"
    dataset.InstitutionName = "Test Hospital"
    dataset.StudyDate = "20260101"
    dataset.Rows = 2
    dataset.Columns = 2
    dataset.SamplesPerPixel = 1
    dataset.PhotometricInterpretation = "MONOCHROME2"
    dataset.BitsAllocated = 16
    dataset.BitsStored = 16
    dataset.HighBit = 15
    dataset.PixelRepresentation = 0
    dataset.PixelData = b"\x00\x01" * 4
    buffer = BytesIO()
    dataset.save_as(buffer, enforce_file_format=True)
    return buffer.getvalue()


def test_dicom_metadata_and_integrity() -> None:
    data = synthetic_dicom()
    metadata, dataset = read_dicom(data)
    assert metadata.modality == "CT"
    assert metadata.study_instance_uid
    assert metadata.has_pixel_data is True
    assert metadata.integrity["valid"] is True
    assert metadata.patient_id_hash and metadata.patient_id_hash != "MRN-12345"
    assert has_phi(dataset) is True


def test_dicom_anonymisation_removes_phi() -> None:
    _, dataset = read_dicom(synthetic_dicom())
    anonymize_dataset(dataset)
    assert has_phi(dataset) is False
    assert dataset.PatientName == "ANONYMIZED"
    assert dataset.PatientID == "ANONYMIZED"
    assert dataset.StudyInstanceUID  # UIDs retained for study association


def test_multiframe_dicom_rescale_applies_to_every_frame() -> None:
    _, dataset = read_dicom(synthetic_dicom())
    dataset.NumberOfFrames = 2
    dataset.PixelData = b"\x00\x01" * 8
    dataset.RescaleSlope = 2
    dataset.RescaleIntercept = -10
    buffer = BytesIO()
    dataset.save_as(buffer, enforce_file_format=True)

    volume = load_series_volume([{"id": "multiframe", "data": buffer.getvalue()}])
    assert volume.array.shape == (2, 2, 2)
    assert volume.instance_ids == ["multiframe", "multiframe"]
    assert volume.array.max() == 502
    assert volume.array.min() == 502


def test_invalid_dicom_fails_loudly() -> None:
    with pytest.raises(CorruptInputError):
        read_dicom(b"definitely not dicom")


def test_orthanc_client_uses_rest_api() -> None:
    import httpx

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/system":
            return httpx.Response(200, json={"Name": "Orthanc", "Version": "1.12.0"})
        if request.url.path == "/studies":
            return httpx.Response(200, json=["study-1", "study-2"])
        if request.url.path == "/instances" and request.method == "POST":
            return httpx.Response(200, json={"ID": "instance-1", "Status": "Success"})
        return httpx.Response(404)

    client = OrthancClient(transport=httpx.MockTransport(handler))
    try:
        assert client.health()["available"] is True
        assert client.list_studies() == ["study-1", "study-2"]
        assert client.upload_instance(b"dicom")["ID"] == "instance-1"
    finally:
        client.close()


def test_orthanc_outage_is_not_an_empty_result() -> None:
    import httpx

    def handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    client = OrthancClient(transport=httpx.MockTransport(handler))
    try:
        with pytest.raises(OrthancUnavailableError):
            client.list_studies()
    finally:
        client.close()


def test_unimplemented_imaging_inference_is_explicit() -> None:
    spec = ModelSpec(name="demo", task_type="segmentation", version="0", weight_path="missing.pt")
    with pytest.raises(Exception) as excinfo:
        run_segmentation(spec, "scan.nii.gz")
    assert "not installed" in str(excinfo.value) or "weight" in str(excinfo.value)


def test_ecg_and_chart_pipelines_do_not_fake_results() -> None:
    with pytest.raises(QualityInsufficientError):
        analyze_ecg_document(b"not-an-image", source_document_id="synthetic")
    with pytest.raises(QualityInsufficientError):
        analyze_temperature_chart(b"not-an-image", source_document_id="synthetic")


def test_temperature_axis_calibration() -> None:
    axis = AxisCalibration(pixel_min=100, pixel_max=300, value_min=36.0, value_max=42.0)
    assert axis.value_at(200) == pytest.approx(39.0)
    assert axis.pixel_at(39.0) == pytest.approx(200.0)
    with pytest.raises(ChartCalibrationError):
        AxisCalibration(pixel_min=100, pixel_max=100, value_min=36.0, value_max=42.0)


def test_quality_control_checks() -> None:
    data = b"medical document"
    digest = hashlib.sha256(data).hexdigest()
    assert sha256_bytes(data) == digest
    ok, actual = verify_file_checksum(data, digest)
    assert ok and actual == digest
    ok, _ = verify_file_checksum(data, "0" * 64)
    assert ok is False

    valid_payload = {
        "document_id": "doc-1",
        "engine": "rapidocr",
        "pages": [
            {
                "page_number": 1,
                "blocks": [
                    {
                        "block_id": "b1",
                        "text": "text",
                        "bbox": [0, 0, 1, 1],
                        "source": {"page_number": 1},
                    }
                ],
            }
        ],
    }
    assert verify_ocr_export(valid_payload).ok is True
    invalid = {"document_id": "doc-1", "engine": "rapidocr", "pages": []}
    report = verify_ocr_export(invalid)
    assert report.ok is False
    assert any(issue.code == "missing_pages" for issue in report.issues)

    ecg_payload = {
        "calibration": {"seconds_per_pixel": 0.01},
        "leads": [{"lead": "II", "samples": [], "amplitude_unit": "mV", "time_unit": "s"}],
    }
    ecg_report = verify_ecg_export(ecg_payload)
    assert ecg_report.ok is False
    assert any(issue.code == "empty_samples" for issue in ecg_report.issues)


@pytest.mark.ocr
def test_batched_inference_matches_single_slice(tmp_path) -> None:
    import numpy as np
    import torch

    module = torch.nn.Sequential(torch.nn.Conv2d(1, 1, kernel_size=1), torch.nn.Sigmoid())
    traced = torch.jit.trace(module, torch.zeros(1, 1, 8, 8))
    model_path = tmp_path / "single_channel.pt"
    traced.save(str(model_path))

    rng = np.random.default_rng(7)
    volume = SeriesVolume(
        array=rng.random((3, 8, 8)).astype(np.float32),
        instance_ids=["a", "b", "c"],
    )
    single = run_torchscript_segmentation(
        volume, weight_path=str(model_path), input_size=(8, 8), batch_size=1, empty_cache=False
    )
    batched = run_torchscript_segmentation(
        volume, weight_path=str(model_path), input_size=(8, 8), batch_size=3, empty_cache=False
    )
    assert single.mask.shape == (3, 8, 8)
    assert np.array_equal(single.mask, batched.mask)
    assert batched.metadata["batch_size"] == 3
    # empty_cache is only ever reported for a CUDA run, never claimed on CPU.
    assert batched.metadata["empty_cache"] is False


@pytest.mark.ocr
def test_multichannel_segmentation_output_is_rejected(tmp_path) -> None:
    import numpy as np
    import torch

    module = torch.nn.Sequential(torch.nn.Conv2d(1, 2, kernel_size=1))
    traced = torch.jit.trace(module, torch.zeros(1, 1, 8, 8))
    model_path = tmp_path / "two_channel.pt"
    traced.save(str(model_path))

    volume = SeriesVolume(
        array=np.zeros((1, 8, 8), dtype=np.float32),
        instance_ids=["synthetic-instance"],
    )
    with pytest.raises(QualityInsufficientError, match="single-channel"):
        run_torchscript_segmentation(
            volume,
            weight_path=str(model_path),
            input_size=(8, 8),
            apply_sigmoid=False,
        )
