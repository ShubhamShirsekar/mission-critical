# ADR-004: No Kubernetes/cloud until evidence exists

## Context
The project is designed as a simulated healthcare platform to demonstrate reliability engineering patterns. Initially, there's no production traffic or compliance requirements that demand cloud-scale infrastructure.

## Decision
Use Docker Compose v2 for orchestration instead of Kubernetes. Compose is enough to demonstrate the reliability properties (timeouts, retries, circuit breakers, bulkheads, backup restore). Kubernetes can be added later when evidence exists.

## Consequences
- Lower barrier to entry: anyone with Docker can run the stack
- Predictable resource usage: single host, no cluster coordination
- Easier to debug: one host's logs, one set of metrics
- Cannot demonstrate Kubernetes-native patterns (rolling updates, self-healing, etc.) until added

## Alternatives considered
- **Kubernetes (minikube/kind)**: More realistic for production but adds significant setup overhead, requires more resources, and shifts focus from the reliability patterns themselves.

---
*This is a locked decision from `plan.md` §3.4. Do not modify without an ADR explaining why.*