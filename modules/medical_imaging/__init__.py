"""Medical imaging module.

Implemented: DICOM metadata reading, PHI anonymisation helpers, integrity
checks and an Orthanc REST client.
Not implemented: OHIF integration, DICOM web serving and MONAI inference.
"""

from modules.medical_imaging.dicom import (
    DicomMetadata,
    anonymize_dataset,
    has_phi,
    read_dicom,
)
from modules.medical_imaging.monai_adapter import ModelSpec, run_segmentation, runtime_status
from modules.medical_imaging.orthanc import (
    OrthancClient,
    OrthancConfig,
    OrthancError,
    OrthancUnavailableError,
)

__all__ = [
    "DicomMetadata",
    "ModelSpec",
    "OrthancClient",
    "OrthancConfig",
    "OrthancError",
    "OrthancUnavailableError",
    "anonymize_dataset",
    "has_phi",
    "read_dicom",
    "run_segmentation",
    "runtime_status",
]
