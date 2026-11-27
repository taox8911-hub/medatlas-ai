# ADR-0002: Task dispatcher abstraction (local thread vs Celery)

- **Status:** Accepted
- **Date:** 2026-11-27

## Context

Developers need to run OCR without Redis or containers. Production needs
isolated workers, retries, queue separation and observability.

## Decision

`TaskDispatcher` has two implementations:

- `LocalDispatcher`: `ThreadPoolExecutor` inside the API process, used for the
  `development`/`test` environments and local quickstart.
- `CeleryDispatcher`: sends `medatlas.ocr` to the `ocr` queue.

Both call the same `execute_ocr_task(task_id)` service. The worker creates its
own SQLAlchemy session and updates task/document progress incrementally.

## Consequences

- End-to-end OCR works with zero infrastructure.
- Local mode is not suitable for production (no retries, process death loses
  in-flight work). Interrupted `running` tasks are marked failed on startup.
- Celery/Redis integration still requires integration testing.
