# End-to-end tests

The API-level end-to-end flow currently lives in
`backend/tests/test_documents_ocr.py`:

1. login as researcher
2. upload a synthetic multi-page PDF
3. run OCR and wait for task completion
4. assert blocks, coordinates, text source and candidate fields
5. add a human revision and assert the original is preserved
6. approve the review
7. export JSON/CSV and verify `reviewed_text`
8. inspect dashboard and audit log

Browser-driven E2E (Playwright) is planned. It is not implemented, so no browser
test results are claimed.
