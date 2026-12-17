# ADR-003: Synchronous Python stack for simpler, more predictable behaviour

## Context
The system needs to demonstrate reproducible saturation scenarios when components fail. Timing and saturation need to be predictable and measurable.

## Decision
Use a synchronous Python stack (Uvicorn with one worker process per container) for simpler, more predictable behaviour. Explicit thread/pool limits make saturation scenarios reproducible.

## Consequences
- Deterministic test scenarios: timeouts, retries, and failures happen at predictable times
- Easier to reason about concurrency issues since there's only one worker process
- Celery provides the delivery mechanism, but job state and retries live in PostgreSQL
- Cannot use async/await patterns which would add non-determinism

## Alternatives considered
- **Async Python stack**: Would allow higher concurrency but introduces non-deterministic timing due to event loop scheduling. Not suitable for reliability drills that need reproducible results.
- **Kubernetes with horizontal pod scaling**: Would allow scaling out under load but adds infrastructure complexity. Not available until evidence exists (ADR-004).

---
*This is a locked decision from `plan.md` §3.2. Do not modify without an ADR explaining why.*