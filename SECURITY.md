# Security Policy

MedAtlas AI processes potentially sensitive medical documents. Security and
privacy issues are treated as high priority.

## Supported versions

| Version | Supported |
| --- | --- |
| 0.1.x | Yes |

## Reporting a vulnerability

**Do not open a public GitHub issue.**

Report privately to the maintainers (configure a security contact before public
release). Include:

- affected version/commit,
- reproduction steps,
- impact assessment (e.g. patient data exposure, auth bypass),
- any suggested mitigation.

We aim to acknowledge reports within 72 hours. Please allow time for a fix
before public disclosure.

## Security model and known limitations

- Authentication uses JWT bearer tokens signed with `MEDATLAS_SECRET_KEY`;
  bcrypt (cost 12) hashes passwords. Tokens are stored in browser local storage.
- Role checks are enforced server-side for every write endpoint.
- Uploads are size-limited and validated by content, not only extension.
- Storage keys are server-generated; user filenames never become paths.
- The API can run with a local filesystem backend for development. Production
  Compose uses MinIO.
- Audit logs record authentication, uploads, OCR task lifecycle, revisions,
  reviews and exports.
- Logs apply basic redaction for patient-name/MRN patterns. This is **not** a
  guarantee that all PHI is removed from arbitrary messages.
- DICOM anonymisation helpers are not a validated PS3.15 implementation.
- No rate limiting or account lockout is implemented yet.
- Tokens cannot be revoked before expiry (stateless JWT); use short lifetimes in
  sensitive deployments and add a revocation strategy before production use.

## Deployment hardening checklist

- [ ] Set a strong random `MEDATLAS_SECRET_KEY` (≥ 32 characters).
- [ ] Change the bootstrap admin password immediately; delete
      `data/initial_admin.txt` if the init script created it.
- [ ] Run behind TLS (reverse proxy or ingress); do not expose port 8000 directly.
- [ ] Restrict CORS origins to the actual frontend host.
- [ ] Use dedicated database/MinIO credentials, not defaults.
- [ ] Keep `MEDATLAS_ENVIRONMENT=production` (debug disabled, unsafe secrets rejected).
- [ ] Store patient data only on encrypted, access-controlled volumes.
- [ ] Configure backups and retention/deletion policies.
- [ ] Review dependency and model licenses before distribution.

## Out of scope

This project is not a certified medical device and does not provide clinical
decision support. Do not report diagnostic disagreements as security issues.
