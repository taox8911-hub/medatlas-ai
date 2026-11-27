# Orthanc (optional)

Orthanc is an optional DICOM server, enabled with the Compose profile `dicom`:

```bash
docker compose --profile dicom up -d orthanc
```

Current status:

- A typed REST client exists in `modules/medical_imaging/orthanc.py`
  (health, upload, study/series/instance queries, instance file).
- It is **not** wired into the API and the DICOM upload/Study API is not
  implemented.
- Orthanc is GPL-3.0; it runs as a separate service. Review distribution
  obligations before bundling.

Default ports: 8042 (HTTP), 4242 (DICOM). Do not expose them publicly without
authentication and TLS.
