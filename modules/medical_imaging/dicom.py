"""DICOM reading, PHI anonymisation and integrity checks."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from io import BytesIO
from typing import Any

from modules.common import CorruptInputError

PHI_TAGS = [
    "PatientName",
    "PatientID",
    "PatientBirthDate",
    "PatientAddress",
    "PatientTelephoneNumbers",
    "OtherPatientIDs",
    "OtherPatientNames",
    "ReferringPhysicianName",
    "PerformingPhysicianName",
    "InstitutionName",
    "InstitutionAddress",
    "StationName",
    "DeviceSerialNumber",
    "AccessionNumber",
]

REQUIRED_TAGS = ["StudyInstanceUID", "SeriesInstanceUID", "SOPInstanceUID", "Modality"]


@dataclass
class DicomMetadata:
    study_instance_uid: str | None
    series_instance_uid: str | None
    sop_instance_uid: str | None
    modality: str | None
    study_date: str | None
    series_number: int | None
    instance_number: int | None
    rows: int | None
    columns: int | None
    photometric_interpretation: str | None
    bits_allocated: int | None
    transfer_syntax_uid: str | None
    patient_id_hash: str | None
    has_pixel_data: bool
    file_meta: dict[str, Any] = field(default_factory=dict)
    integrity: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "study_instance_uid": self.study_instance_uid,
            "series_instance_uid": self.series_instance_uid,
            "sop_instance_uid": self.sop_instance_uid,
            "modality": self.modality,
            "study_date": self.study_date,
            "series_number": self.series_number,
            "instance_number": self.instance_number,
            "rows": self.rows,
            "columns": self.columns,
            "photometric_interpretation": self.photometric_interpretation,
            "bits_allocated": self.bits_allocated,
            "transfer_syntax_uid": self.transfer_syntax_uid,
            "patient_id_hash": self.patient_id_hash,
            "has_pixel_data": self.has_pixel_data,
            "file_meta": self.file_meta,
            "integrity": self.integrity,
        }


def _hash_identifier(value: str | None) -> str | None:
    if not value:
        return None
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:16]


def read_dicom(data: bytes, *, check_pixels: bool = True) -> tuple[DicomMetadata, Any]:
    """Parse DICOM bytes and return safe metadata plus the dataset.

    The dataset may still contain PHI: callers must anonymise or restrict access.
    """
    try:
        import pydicom
        from pydicom.errors import InvalidDicomError
    except ImportError as exc:  # pragma: no cover
        raise CorruptInputError("pydicom is not installed; DICOM support is unavailable.") from exc

    try:
        dataset = pydicom.dcmread(BytesIO(data), force=False)
    except (InvalidDicomError, Exception) as exc:
        raise CorruptInputError("The file is not a valid DICOM object.") from exc

    missing = [
        tag for tag in REQUIRED_TAGS if not hasattr(dataset, tag) and not _has_tag(dataset, tag)
    ]
    has_pixels = "PixelData" in dataset
    integrity = {
        "required_tags_present": not missing,
        "missing_tags": missing,
        "pixel_data_present": has_pixels,
        "file_meta_present": bool(getattr(dataset, "file_meta", None)),
    }
    expected_length = None
    if check_pixels and has_pixels:
        rows = int(getattr(dataset, "Rows", 0) or 0)
        cols = int(getattr(dataset, "Columns", 0) or 0)
        frames = int(getattr(dataset, "NumberOfFrames", 1) or 1)
        samples = int(getattr(dataset, "SamplesPerPixel", 1) or 1)
        bits = int(getattr(dataset, "BitsAllocated", 0) or 0)
        if rows and cols and bits:
            expected_length = rows * cols * frames * samples * (bits // 8)
            actual = len(dataset.PixelData)
            integrity["pixel_data_length_ok"] = actual >= expected_length
            integrity["expected_pixel_bytes"] = expected_length
            integrity["actual_pixel_bytes"] = actual
    integrity["valid"] = bool(
        integrity["required_tags_present"]
        and integrity["file_meta_present"]
        and (not has_pixels or integrity.get("pixel_data_length_ok", True))
    )

    patient_id = _get_str(dataset, "PatientID")
    metadata = DicomMetadata(
        study_instance_uid=_get_str(dataset, "StudyInstanceUID"),
        series_instance_uid=_get_str(dataset, "SeriesInstanceUID"),
        sop_instance_uid=_get_str(dataset, "SOPInstanceUID"),
        modality=_get_str(dataset, "Modality"),
        study_date=_get_str(dataset, "StudyDate"),
        series_number=_get_int(dataset, "SeriesNumber"),
        instance_number=_get_int(dataset, "InstanceNumber"),
        rows=_get_int(dataset, "Rows"),
        columns=_get_int(dataset, "Columns"),
        photometric_interpretation=_get_str(dataset, "PhotometricInterpretation"),
        bits_allocated=_get_int(dataset, "BitsAllocated"),
        transfer_syntax_uid=_get_str(getattr(dataset, "file_meta", None), "TransferSyntaxUID"),
        patient_id_hash=_hash_identifier(patient_id),
        has_pixel_data=has_pixels,
        file_meta={
            "media_storage_sop_class_uid": _get_str(
                getattr(dataset, "file_meta", None), "MediaStorageSOPClassUID"
            ),
        },
        integrity=integrity,
    )
    return metadata, dataset


def anonymize_dataset(dataset: Any, *, replacement: str = "ANONYMIZED") -> Any:
    """Remove or replace PHI tags in-place and return the dataset.

    UIDs are retained for study/series association; institutional and patient
    identifiers are replaced.  This is not a substitute for a validated DICOM
    de-identification profile such as PS3.15 Basic Application Level
    Confidentiality Profile.
    """
    for tag_name in PHI_TAGS:
        if hasattr(dataset, tag_name):
            try:
                if tag_name in {"PatientBirthDate"}:
                    # DICOM DA values must be empty or a valid YYYYMMDD date.
                    setattr(dataset, tag_name, "")
                else:
                    setattr(dataset, tag_name, replacement)
            except Exception:  # pragma: no cover - VR constraints
                delattr(dataset, tag_name)
    if hasattr(dataset, "PatientAge"):
        dataset.PatientAge = ""
    return dataset


def has_phi(dataset: Any) -> bool:
    for tag_name in PHI_TAGS:
        value = getattr(dataset, tag_name, None)
        if value not in (None, "", "ANONYMIZED"):
            return True
    return False


def _has_tag(dataset: Any, tag_name: str) -> bool:
    try:
        return tag_name in dataset
    except Exception:
        return hasattr(dataset, tag_name)


def _get_str(dataset: Any, name: str) -> str | None:
    if dataset is None:
        return None
    value = getattr(dataset, name, None)
    return str(value) if value not in (None, "") else None


def _get_int(dataset: Any, name: str) -> int | None:
    value = getattr(dataset, name, None)
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None
