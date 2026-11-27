from __future__ import annotations

import pytest

from modules.common.text import compact_text, normalize_text
from modules.medical_data import SourceRef, StructuredField


def test_normalize_text_folds_fullwidth_and_whitespace() -> None:
    assert normalize_text("患者姓名：　张三") == "患者姓名: 张三"
    assert normalize_text("WBC   6.2\t10^9/L") == "WBC 6.2 10^9/L"
    assert normalize_text("Line1\r\nLine2") == "Line1\nLine2"


def test_compact_text_removes_all_whitespace() -> None:
    assert compact_text("Patient Name: Alice") == "PatientName:Alice"


def test_structured_field_keeps_original_and_appends_revisions() -> None:
    field = StructuredField(
        field_name="patient_name",
        value="Alice",
        source=SourceRef(document_id="d1", page_number=1, block_id="b1"),
        confidence=0.8,
    )
    field.revise("Alice Chen", revised_by="reviewer-1", reason="surname missing")
    assert field.original_value == "Alice"
    assert field.value == "Alice Chen"
    assert len(field.revisions) == 1
    payload = field.to_dict()
    assert payload["original_value"] == "Alice"
    assert payload["revisions"][0]["revised_value"] == "Alice Chen"
    assert payload["source"]["document_id"] == "d1"


def test_structured_field_requires_source_reference() -> None:
    with pytest.raises(TypeError):
        StructuredField(field_name="x", value=1)  # type: ignore[call-arg]
