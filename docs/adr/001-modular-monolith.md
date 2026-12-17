# ADR-001: Modular monolith + one separate service

## Context
The project needs to demonstrate reliable critical workflows when components fail. It connects three workflows: Appointments, Prescriptions, and Patient records. The system must run locally on one developer machine with free tooling.

## Decision
Build as a modular monolith with one separate service. The gateway (`apps/api`) contains the appointments and prescriptions modules. The patient-records service (`apps/records`) is a separate process because it is the unreliable dependency used to demonstrate breaker/bulkhead/degradation.

## Consequences
- Simpler deployment than microservices (single Docker Compose setup)
- Clearer ownership of domains within one codebase
- The records service can be independently degraded without affecting the whole system
- Added complexity of inter-process communication for the records API

## Alternatives considered
- **Full microservices**: Each domain in its own service with Kubernetes. Overkill for demonstration purposes and adds unnecessary complexity.
- **Single monolith**: Everything in one process. Simpler but doesn't demonstrate isolation patterns like circuit breakers and bulkheads.
- **Modular monolith with separate DB**: Same as current decision but with separate databases per domain. Adds DB management complexity without significant benefit for a single-machine demo.

---
*This is a locked decision from `plan.md` §3.2. Do not modify without an ADR explaining why.*