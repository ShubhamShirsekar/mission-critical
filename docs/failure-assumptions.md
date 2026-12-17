# Failure Assumptions

## Overview
This document describes what can fail in the system and what we assume about those failures. All assumptions are explicitly stated and tested.

## Component Failure assumptions

### PostgreSQL
- **Can fail**: Connection refused, pool exhaustion, statement timeout
- **Assumption**: Fast failure (≤ ~2.5 s) with 503 `DEPENDENCY_UNAVAILABLE`; never a hang; `/readyz` → 503, `/healthz` stays 200
- **Scenario S5**: `ALTER ROLE mc_app CONNECTION LIMIT 3` plus connection-holding script; assertions: 503 in ≤ 3 s, `/healthz` 200, `/readyz` 503

### Redis
- **Can fail**: Connection refused, command timeout, data loss (AOF not fully flushed)
- **Assumption**: Prescriptions still accepted (202 `pending_dispatch`); dispatcher logs errors with backoff; `/readyz` stays 200 (does NOT check Redis); appointments and records unaffected
- **Scenario S3**: `docker compose stop redis`; assertions: prescriptions still 202 `pending_dispatch`, zero duplicates, start redis; all pending jobs reach `completed`

### Records service
- **Can fail**: Timeout, 500 error, hang (no response), circuit breaker open
- **Assumption**: Gateway writes `record_access_audit` row with `outcome='unavailable'`; UI shows "Patient records are temporarily unavailable. Appointments are unaffected."; breaker opens after 6 failures with ≥ 50% failure ratio
- **Scenario S1**: Records +3000 ms latency; reads time out (1.5 s), GETs retried, breaker opens, later reads fast-fail 503 `RECORDS_UNAVAILABLE`; audit rows with `unavailable`; `RecordsBreakerOpen` alert
- **Scenario S2**: Records returns 500 on 50% of requests; mixed 200/503; retries mask some errors; breaker may flap but never produces a retry storm (assert call amplification ≤ 3×)
- **Scenario S7**: Records never answers (`/_faults/hang`) while ≥ 30 concurrent record reads and normal appointment traffic run; bulkhead and timeouts keep the thread pool free; appointment p95 stays < 300 ms

### Dispatcher
- **Can fail**: Redis publish error, PostgreSQL unreachable, loop-level backoff exhaustion
- **Assumption**: Loop-level backoff 1 s → 10 s with jitter; if publishing raises: roll back that item, increment `dispatch_attempts_total{outcome="error}", continue; jobs stay `pending_dispatch`; nothing is lost
- **Scenario S4**: `docker compose stop worker`; submissions accepted; jobs accumulate in `queued`; backlog grows; start worker; backlog drained to 0 (record drain rate)

### Worker
- **Can fail**: Soft timeout (20 s), hard timeout (30 s), transient failures, permanent failures, poison messages
- **Assumption**: `acks_late=True`, `worker_prefetch_multiplier=1`, `task_time_limit=30`, `task_soft_time_limit=20`; backoff: full jitter, `delay = uniform(0, min(60, 2 * 2**(attempts-1)))` seconds (`base=2`, `cap=60`); `SYN-MED-TRANSIENT` → `retrying` twice then `completed`; `SYN-MED-POISON` → `failed` after `max_attempts` with `last_error` set
- **Scenario S4**: `docker compose stop worker`; assertions: job ends `completed` exactly once (lease expiry path); `SYN-MED-POISON` → ends `failed`, visible via `/ops/jobs?state=failed`, not retried beyond `max_attempts`; requeue works

### API Gateway
- **Can fail**: Validation errors, timeout, dependency unavailable, circuit breaker open, bulkhead rejected
- **Assumption**: `APP_ENV` validated enum (`dev`|`prod`|`release-sim`); unexpected exceptions return `INTERNAL_ERROR` with no stack trace in the body; envelope always includes `correlation_id`; 4xx outcomes don't count as circuit breaker failures
- **Headers**: `X-Correlation-ID` accepted if matches `^[A-Za-z0-9_-]{8,64}$`, otherwise new `uuid4().hex` generated; ALWAYS returned on every response including errors

### Frontend
- **Can fail**: Network errors, UI state inconsistencies
- **Assumption**: Banner "SIMULATION — all data is fictional. Not for clinical use." shown on every page; no real names or drug names; `quantity` is unit count 1–90; medications are `SYN-MED-*` codes with fictional names

## Workflow-specific assumptions

### Appointments
- Slot status is `'open'` or `'booked'`
- Unique partial index on `(slot_id) WHERE status='booked'`
- Concurrent bookings: exactly 1 success, N-1 × `SLOT_TAKEN`
- Cancel returns 200 unchanged for already-cancelled appointments
- Reschedule: lock appointment `FOR UPDATE`; if `booked` → set `cancelled` and reopen slot; if already `cancelled` return unchanged

### Prescriptions
- Idempotency key must match `^[A-Za-z0-9_-]{16,64}$`
- Same key + same payload → 202 body with `Idempotent-Replay: true`
- Same key + different payload → 409 `IDEMPOTENCY_CONFLICT`
- 20 parallel submissions with one key → exactly one request row and one job row
- DB failure during submit → 503 (never 202)

### Patient records
- Nurse/physician can read; receptionist/ops_admin cannot (separation of duties)
- Audit row written first and committed before record data returned
- Unknown patient → audit `not_found` then 404
- If audit insert fails → 503 `DEPENDENCY_UNAVAILABLE` and no record data returned (fail closed)

## Non-failure assumptions (must hold)

### Safety
- Synthetic patients, clinicians, appointments and prescriptions only
- Names follow pattern `Patient Alder-0001` (obviously fictional)
- Medications are `SYN-MED-*` codes with fictional names
- No dose, strength, instructions or clinical logic
- `quantity` is a unit count 1–90
- No free-text clinical notes in prescriptions
- UI banner: "SIMULATION — all data is fictional. Not for clinical use."
- No medical advice, clinical decision support, or medication recommendations

### Performance (lab windows compressed)
- Burn-rate windows compressed so drills finish in minutes
- Production-equivalent windows documented in `docs/slo-definitions.md`
- Error budget for 99.5% is 0.005

### Data integrity
- Unique constraints enforced in DB
- Atomic transactions for state changes
- Audit events written in same transaction as state changes