# ADR-002: PostgreSQL is the source of truth for jobs

## Context
The system uses both PostgreSQL and Redis. Prescriptions involve durable job processing with states managed by the dispatcher and worker. It's critical that job state is not lost if Redis fails.

## Decision
PostgreSQL is the source of truth for jobs. Redis loss never loses an accepted prescription. The API never calls Redis on a request path.

## Consequences
- Prescriptions are still accepted (202 response) even if Redis is down
- Dispatcher and worker logic must handle Redis unavailability gracefully
- Recovery from Redis failure is simpler since there's no divergence between Redis and PostgreSQL state
- The system can continue operating with degraded dependencies

## Alternatives considered
- **Redis as source of truth**: Would allow faster operations but risks losing pending jobs if Redis crashes. Not acceptable for a reliability demonstration.
- **Equal source of truth with dual writes**: Would require complex synchronization. Error-prone and not worth the complexity.

---
*This is a locked decision from `plan.md` §3.2. Do not modify without an ADR explaining why.*