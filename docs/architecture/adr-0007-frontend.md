# ADR-0007: Frontend design system and polling strategy

- **Status:** Accepted
- **Date:** 2026-11-27

## Context

The product is a desktop-first medical workstation, not a marketing site. OCR
tasks run asynchronously; the UI must show truthful progress and allow review
without real-time infrastructure.

## Decision

- React 19 + TypeScript strict + Vite, Ant Design components, TanStack Query.
- A small CSS token system (`--brand`, spacing, panels) layered over Ant Design
  theme tokens; Chinese-first copy with an EN dictionary for shell/common text.
- Zustand persists only the auth session and language.
- OCR task polling uses TanStack Query `refetchInterval`: 1.5 s while
  queued/running, document status 2.5 s while processing.
- Images are fetched with the bearer token as blobs, then rendered in Konva with
  bbox rectangles. The API never exposes unauthenticated object URLs.
- ECGs/charts/imaging pages are explicit unavailable states; no synthetic data.
- Loading, error and empty states are shared components.

## Consequences

- Polling is simple and works without WebSockets; it adds request load for many
  concurrent tasks (acceptable for v0.1).
- Blob URLs are revoked on unmount to avoid memory leaks.
- Full real-time progress requires WebSocket/SSE later.
