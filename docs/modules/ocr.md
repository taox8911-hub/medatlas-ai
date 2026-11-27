# OCR Module

Path: `modules/ocr/`

## Implemented

- Input: PDF (digital text layer and scanned/image pages), PNG, JPEG, TIFF
  (multi-frame), BMP.
- PDF text layer via PDFium characters → lines with pixel bboxes.
- Image OCR via RapidOCR PP-OCRv4 ONNX (real inference, CPU verified).
- Unified block model with original text, normalized text, bbox, confidence,
  source region and extraction method.
- Conservative table extraction (`modules/table_extraction`).
- Regex candidate field extraction with provenance and `review_required=true`.

## Pipeline

```text
DocumentPage (stored PNG + text_layer JSON)
  → has_text_layer and chars >= min_text_chars
      → digital lines
    else
      → OCREngine.extract(image)
  → normalize text, build blocks
  → optional table clustering (block type "table")
  → raw_text
  → result_metadata: algorithm_version, tables, candidate_fields
```

## Block contract

See `docs/api/README.md` for the JSON shape. Invariants:

- `bbox` is `[x0, y0, x1, y1]` in the rendered page's pixel coordinates.
- `confidence` is `1.0` for digital text layers (not a model probability) and
  arises from the OCR engine for image pages. The UI labels the extraction
  method so this distinction is visible.
- `source.extraction_method` is `pdf_text_layer` or `ocr:<engine>`.
- Original text is never overwritten by the review process.

## Engines

`OCREngine` requires `detect`, `recognize`, `extract`, `health_check`.

| Engine | Status | Notes |
| --- | --- | --- |
| RapidOCR (PP-OCRv4 ONNX) | verified CPU | weights bundled in the wheel |
| PaddleOCR | not implemented | API differs by version; adapter future work |
| Disabled | explicit error | no silent empty output |

`create_engine("cuda")` fails when `CUDAExecutionProvider` is unavailable.

## Table extraction

Layout clustering groups text blocks into rows by vertical overlap and columns by
x clustering. It only emits a table when at least two rows have a consistent
number of cells. Not covered:

- borderless tables with irregular spacing,
- merged cells / multi-level headers,
- cross-page tables.

Confidence is deliberately low (≤ 0.85) and the UI shows "排版启发式".

## Medical field candidates

Regex patterns cover patient name, gender, age, exam date, diagnosis text and a
generic lab-result line. This is **not** a clinical NLP model. Candidates are
stored with block provenance and must be reviewed; OCR reading a diagnosis does
not make it a confirmed diagnosis.

## Limitations

- Rotated PDF pages use OCR rather than the text layer to avoid misaligned boxes.
- No handwriting-specific OCR model.
- No reading-order reconstruction for multi-column layouts.
- No table structure model (Table Transformer not integrated).
- OCR model/version traceability is recorded; accuracy is not clinically validated.

## Tests

- `tests/unit/test_ocr_pipeline.py`
- `tests/unit/test_document_parser.py`
- `backend/tests/test_documents_ocr.py` (real PDF text layer + real image OCR)
