# ADR-005: Single PostgreSQL instance is an accepted shared fate

## Context
The system runs with a single PostgreSQL instance. Scenario S5 documents fast failure instead of hanging when PostgreSQL is unreachable or pool is exhausted.

## Decision
Accept single PostgreSQL instance as shared fate. Documented honestly; scenario S5 shows fast failure (503 DEPENDENCY_UNAVAILABLE within ~2.5 s) instead of hanging. No PITR or replicas until needed.

## Consequences
- Fast failure on PostgreSQL unreachability: /readyz → 503, /healthz stays 200
- No hide-the-ball: outages are visible and documented
- RPO risk: data written but not yet checkpointed could be lost
- Simpler architecture: no replica coordination, failover logic

## Alternatives considered
- **PostgreSQL replicas**: Would provide read scaling and failover but add complexity, replication lag, and failover logic. Not needed until query volume justifies it.

---
*This is a locked decision from `plan.md` §3.4. Do not modify without an ADR explaining why.*