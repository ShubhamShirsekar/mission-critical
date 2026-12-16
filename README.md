# Mission-Critical: Healthcare Platform (Simulation)

**SIMULATION — all data is fictional. Not for clinical use.**

A simulated healthcare platform demonstrating how to keep critical workflows dependable when components fail, with measured evidence.

## 90-Second Demo

1. Start the stack: `make up`
2. Seed data: `make seed`
3. View the UI: `http://localhost:8080`
4. Book an appointment, read a record, submit a prescription
5. Run a fault drill: `make drill S=records-latency`
6. View results: `make report`

## Architecture

```mermaid
flowchart LR
  UI[Browser] --> WEB[web nginx :8080]
  WEB -->|/api| API[api gateway :8000]
  API -->|SQL| PG[(PostgreSQL)]
  API -->|HTTP: timeout, retry GET, breaker, bulkhead| REC[records service :8001]
  REC -->|SQL incl. audit| PG
  DISP[dispatcher :9102] -->|SQL poll, state changes| PG
  RECORDS_PIPELINE[prescription pipeline]|PG
```

## Signals proven

| Signal | Proven |
|---|---|
| SLO / error-budget thinking | `docs/slo-definitions.md`, `docs/error-budget-policy.md` |
| Burn-rate alerting (multi-window) | `docs/slo-definitions.md` |
| Failure isolation (timeout, retry, breaker, bulkhead) | Scenarios S1, S2, S7 |
| Data correctness under retry and concurrency | Tests for idempotency + concurrency |
| Durable async work (outbox pattern) | Scenarios S3, S4 |
| Alert → trace → logs correlation | `docs/runbooks/observability-walkthrough.md` |
| Incident response: runbooks, timelines | `docs/incident-reports/` |
| Disaster recovery with measured RTO/RPO | Phase 5 drills |
| CI/CD, supply-chain hygiene | `.github/workflows/ci.yml` |
| Honest engineering: limitations | This README |

## Quick Start (Tier A: Evidence Site)

```bash
# View the static evidence site (GitHub Pages)
open https://shubhamshirsekar.github.io/mission-critical/
```

## Quick Start (Tier B: Demo Bundle)

```bash
curl -fsSLO https://raw.githubusercontent.com/ShubhamShirsekar/mission-critical/main/compose.demo.yaml
docker compose -f compose.demo.yaml up -d --wait
# UI: http://localhost:8080, Grafana: http://localhost:3000, Jaeger: http://localhost:16686
docker compose -f compose.demo.yaml down -v
```

## Quick Start (Tier C: Codespaces / Clone)

```bash
make up && make seed && make demo
```

---

*Generated results and incident reports are in `evidence/` and linked from the README.
*Constraints, non-goals, and safety boundaries are in `plan.md` §2-3.