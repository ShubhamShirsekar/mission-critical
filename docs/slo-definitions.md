# Service-Level Objectives (initial targets, not results)

| ID | Indicator | Target | Measurement |
|---|---|---|---|
| SLO-1 | Appointment API availability | ≥ 99.5 % good in the 5-minute baseline window (error budget 0.5 %) | `1 - 5xx/valid` on appointment routes |
| SLO-2 | Appointment API latency | p95 < 300 ms in baseline | server-side histogram |
| SLO-3 | Patient-record API latency | p95 < 400 ms in baseline, healthy dependency | server-side histogram |
| SLO-4 | Prescription durability | 100 % of 202 responses have a persisted request and job; rejected requests reported as errors | reconcile k6-accepted ids with DB |
| SLO-5 | Duplicate processing | 0 logical duplicates | unique constraints + tests |
| SLO-6 | Prescription freshness | 99 % of normal-medication requests reach `completed` ≤ 30 s after acceptance in baseline | `completed_at - created_at` |
| SLO-7 | Detection of injected failure | < 60 s | fault start → alert-sink receive time |
| SLO-8 | Recovery after recoverable fault | < 180 s | fault removed → first successful synthetic transaction (or backlog drained) |
| SLO-9 | Audit coverage | 100 % of tested record-read requests have ≥ 1 audit row (matched by correlation id; retries may produce more than one row) | request log vs audit table |

Report status per SLO as `NOT YET MEASURED`, `MET` or `MISSED`, with the run id. **A MISSED result is reported honestly.** Targets are not retuned after the fact without an ADR explaining why.

## Load Profile

### Baseline (`scripts/k6/baseline.js`)
- `constant-arrival-rate` 20 req/s for 5 min
- Mix: 70 % appointments (list slots; book then cancel a random open slot, 409 counted as good), 15 % record reads, 15 % prescription submits (normal medications, unique idempotency keys)
- Logs in via dev-login in `setup()`

### Spike (`scripts/k6/spike.js`)
- Ramp 20 → 100 req/s for 1 min, hold, ramp down

Both write `--summary-export` JSON into `evidence/`.

## Windows and Burn-Rate

### Lab windows (compressed for drills)
- 5-minute evaluation window
- 30-second evaluation window (for quick drills)

### Production-equivalent burn-rate windows
- **1 h / 5 m at 14.4×**: If error ratio exceeds 14.4 × 0.005 = 0.072 in 5 min, budget exhausted
- **6 h / 30 m at 6×**: If error ratio exceeds 6 × 0.005 = 0.03 in 30 min, budget exhausted
- **3 d / 6 h at 1×**: If error ratio exceeds 1 × 0.005 = 0.005 in 6 h, budget exhausted

### SLO-1 Error Budget
- Budget: 0.5 % (can spend 0.005 error ratio)
- When budget exhausted in a window, releases freeze and reliability work takes priority
- Release gate (§14.3) is the mechanism that enforces rollback

### Excluded requests (from SLO measurement)
- Health checks (`/healthz`, `/readyz`)
- Metrics endpoint (`/metrics`)
- Ops endpoints (`/ops/status`, `/ops/jobs`, `/ops/audit`)
- Auth endpoints (`/auth/dev-login`)
- Alertmanager and Prometheus self-scrapes

## SLO Definitions (prometheus recording rules)

### Appointment API SLI
```yaml
groups:
- name: sli
  rules:
  - record: sli:appointments:requests:rate2m
    expr: sum(rate(http_requests_total{service="api",route=~"/api/v1/(slots|appointments|clinicians).*"}[2m]))
  - record: sli:appointments:errors:rate2m
    expr: sum(rate(http_requests_total{service="api",route=~"/api/v1/(slots|appointments|clinicians).*",status=~"5.."}[2m]))
  - record: sli:appointments:error_ratio:rate2m
    expr: sli:appointments:errors:rate2m / sli:appointments:requests:rate2m
```

Same pattern for windows `30s` and `10m`.

Latency: `histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket{...}[2m])))`.

### Prescription Pipeline SLI
Similar recording rules for prescription routes, job state transitions, and dependency health.