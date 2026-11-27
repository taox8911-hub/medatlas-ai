# Contributing to MedAtlas AI

Thanks for helping build a real, maintainable medical document AI platform.

## Ground rules

1. **No fabricated results.** Never return fixed JSON, random values, empty
   waveforms or placeholder images as if they were model output. If a feature
   depends on unavailable hardware/models, return an explicit error or mark the
   feature as unavailable.
2. **Status honesty.** Update `PROJECT_STATUS.md` when a feature moves between
   `interface_only`, `partial`, `implemented_untested` and
   `implemented_tested`.
3. **No patient data.** Commits, issues and tests must use synthetic data or
   public data with a documented license. See `DATASETS.md`.
4. **Modular boundaries.** Do not call AI frameworks from FastAPI route
   functions. Inference belongs in `modules/` and the isolated workers.
5. **License compliance.** New dependencies and model weights must be added to
   `THIRD_PARTY_DEPENDENCIES.md` / `MODEL_LICENSES.md` with their license.

## Development workflow

```bash
# Backend
python -m venv .venv
.venv/Scripts/python -m pip install -r backend/requirements.txt -r backend/requirements-dev.txt
python scripts/init_database.py --create-admin
cd backend && ../.venv/Scripts/python -m uvicorn app.main:app --reload

# Frontend
cd frontend
npm install
npm run dev
```

Windows: use `.venv\Scripts\python.exe` and PowerShell syntax. Linux/macOS: use
`.venv/bin/python`.

## Before opening a pull request

```bash
.venv/Scripts/python -m pytest -q
.venv/Scripts/python -m ruff check backend modules tests scripts
.venv/Scripts/python -m ruff format --check backend modules tests scripts
.venv/Scripts/python -m mypy backend/app

cd frontend
npm run lint
npm run typecheck
npm test
npm run build
```

Add tests that verify **business outcomes** (recognised text, coordinates,
revision history, permission denial, calibration values), not only HTTP 200.

## Code style

- Python 3.10+, type annotations, Ruff formatting (100 columns).
- TypeScript strict mode; no `any` unless justified.
- Chinese-first UI copy; new user-facing text should use the i18n dictionary
  where practical.
- Comments explain *why*, not *what*.

## Commit messages

Use imperative, scoped messages, for example:

- `feat(ocr): add PDF rotation fallback to image OCR`
- `fix(review): reject revisions after approval`
- `docs(status): mark Docker stack as untested`

## Architecture decisions

Record non-trivial decisions in `docs/architecture/` as an ADR. If a public
project (e.g. a table model or OHIF) is not a good fit, document why instead of
forcing it into the stack.

## Reporting security issues

Do not open a public issue for a vulnerability. See `SECURITY.md`.
