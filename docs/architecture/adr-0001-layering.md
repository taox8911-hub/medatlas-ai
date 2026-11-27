# ADR-0001: Layered backend with reusable analysis modules

- **Status:** Accepted
- **Date:** 2026-11-27

## Context

AI code tends to be written directly in HTTP handlers, making it impossible to
reuse in workers or test without a server. The planned platform also needs
separate inference environments.

## Decision

- Backend follows API → application service → repository → infrastructure.
- Analysis code lives in top-level `modules/` and must not import `app`.
- Workers import both `app` (task/db orchestration) and `modules` (algorithms).
- Each module returns typed data structures/dicts with explicit errors.

## Consequences

- OCR/ECG/chart/imaging logic can be tested without FastAPI.
- Docker images can include different module dependency sets.
- Some duplication between API schemas and module contracts is accepted for
  boundary clarity.
