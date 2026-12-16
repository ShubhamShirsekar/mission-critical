# Mission-Critical: Engineering for Healthcare Availability

**Master specification v2.** Companion files: `AGENTS.md` (builder rules), `tasks.md` (ordered backlog), `PROGRESS.md` (created by the builder).
Keywords: MUST / MUST NOT are mandatory. "Locked" means the builder may not change it.

---

## 1. Mission, audience, positioning

Build a **simulated** healthcare platform that demonstrates how to keep critical workflows dependable when components fail. It connects three workflows:

- **Appointments:** search slots, book, reschedule, cancel.
- **Prescriptions:** submit and track requests with duplicate-processing safeguards.
- **Patient records:** retrieve a synthetic record with strict access boundaries and audited access.

The story is not "a healthcare app". It is an engineering exercise in protecting critical workflows when dependencies are slow, down, overloaded or inconsistent, **with measured evidence**.

**Audience:** senior hiring managers for SRE / DevOps / platform roles. They spend ~5 minutes on the README, ~20 minutes skimming docs, and may run one command. Design for that:

- README top 30 lines: what it is, a 90-second demo, a generated results table, honest limitations.
- `make demo` runs a scripted end-to-end reviewer path (stack up, seed, baseline load, one fault drill, report).
- Every claim links to evidence in `evidence/`.

**Signals this project must visibly prove**

| Signal a senior reviewer looks for | Where it is proven |
|---|---|
| SLO / error-budget thinking, not just dashboards | §10, `docs/slo-definitions.md`, `docs/error-budget-policy.md` |
| Burn-rate alerting (multi-window) | §9.3, promtool unit tests of alert rules |
| Failure isolation (timeout, retry, breaker, bulkhead) | §8, scenarios S1, S2, S7 |
| Data correctness under retry and concurrency | §6, §7, idempotency + concurrency tests |
| Durable async work (outbox pattern, at-least-once delivery, exactly-once effect) | §7, scenarios S3, S4 |
| Alert → trace → logs correlation | §9, `docs/runbooks/observability-walkthrough.md` |
| Incident response: runbooks, timelines, blameless reports | §11, §12, `docs/incident-reports/` |
| Disaster recovery with measured RTO/RPO | §13 |
| CI/CD, supply-chain hygiene, release gate with rollback | §14 |
| Honest engineering: limitations and "MISSED" results reported | §12, §16 |

---

## 2. Scope, safety, non-goals

**Safety boundaries (MUST hold everywhere)**
- Synthetic patients, clinicians, appointments and prescriptions only. Names follow the pattern `Patient Alder-0001` (obviously fictional). No real names, no real drug names.
- Medications are `SYN-MED-*` codes with fictional names. No dose, strength, instructions or clinical logic. `quantity` is a unit count 1–90.
- No free-text clinical notes in prescriptions (reduces PHI-style leakage into logs).
- No medical advice, clinical decision support, or medication recommendations.
- The UI shows this banner on every page: **"SIMULATION — all data is fictional. Not for clinical use."**
- Demonstrate authorization and auditability. Do NOT claim regulatory compliance or clinical suitability.
- Must run locally on one developer machine with free tooling.

**Non-goals (do not build)**
Kubernetes, Terraform or any cloud resource, service mesh, real authentication/SSO, multi-region, high-availability claims, real EHR/FHIR integration, PITR/WAL archiving (listed as "next improvement"), a microservice per domain.

---

## 3. Locked decisions

### 3.1 Technology (exact patch versions are pinned in `docs/versions.md` and lockfiles; never `latest`)

| Area | Decision |
|---|---|
| Backend language | Python 3.12 |
| API framework | FastAPI, **synchronous** endpoints (`def`, not `async def`), Uvicorn, **one worker process per container** |
| DB access | SQLAlchemy 2.0 (sync) + psycopg 3, Alembic migrations, Pydantic v2, pydantic-settings |
| HTTP client | httpx (sync) |
| Retry helper | tenacity |
| Circuit breaker, bulkhead | **Own implementation** in `shared/resilience/` (small, unit-tested, injectable clock) |
| Auth | PyJWT HS256, dev-only login for synthetic users (not real authentication) |
| Logging | structlog, JSON to stdout |
| Metrics | prometheus-client (single process per container; no multiprocess mode) |
| Tracing | OpenTelemetry SDK, OTLP over HTTP to Jaeger |
| Jobs | Celery 5 with Redis broker, worker pool `threads` (concurrency 4). **Celery is only the delivery mechanism; job state and retries live in PostgreSQL (§7).** |
| Database | PostgreSQL 16 |
| Cache/broker | Redis 7 with AOF persistence (`appendonly yes`, `appendfsync everysec`) |
| Frontend | Node LTS (22 unless `docs/versions.md` says otherwise), React 18, TypeScript `strict`, Vite, Vitest + Testing Library, ESLint |
| Web serving | nginx (static files + `/api` reverse proxy) |
| Observability | Prometheus, Alertmanager, Grafana (provisioned from files), Jaeger all-in-one, a tiny `alert-sink` service |
| Load testing | k6 (run via Docker image) |
| Backend quality | ruff, mypy, pytest, pip-audit |
| Orchestration | Docker Compose v2, one backend image (multiple commands), non-root user |
| CI | GitHub Actions |

### 3.2 Architecture decisions (summarised; written up as ADRs in T-003)
- ADR-001 **Modular monolith + one separate service.** The gateway (`apps/api`) contains the appointments and prescriptions modules. The patient-records service (`apps/records`) is a separate process because it is the unreliable dependency used to demonstrate breaker/bulkhead/degradation.
- ADR-002 **PostgreSQL is the source of truth for jobs.** Redis loss never loses an accepted prescription. The API **never** calls Redis on a request path.
- ADR-003 **Synchronous Python stack** for simpler, more predictable behaviour (explicit thread/pool limits make saturation scenarios reproducible).
- ADR-004 **No Kubernetes/cloud** until evidence exists; Compose is enough to demonstrate the reliability properties.
- ADR-005 **Single PostgreSQL instance** is an accepted shared fate. Documented honestly; scenario S5 shows fast failure instead of hanging.

### 3.3 Environment variables (all in `.env.example` with fake values)
`APP_ENV` (`dev`|`prod`|`release-sim`), `SERVICE_NAME`, `APP_VERSION`, `LOG_LEVEL`, `DATABASE_URL` (`postgresql+psycopg://mc_app:…@postgres:5432/mc`), `MIGRATION_DATABASE_URL` (role `mc_owner`), `REDIS_URL`, `JWT_SECRET`, `RECORDS_URL` (`http://records:8001`), `FAULTS_ENABLED`, `FAULT_TOKEN`, `OTLP_ENDPOINT` (`http://jaeger:4318`), `SIMULATED_DEFECT` (only honoured when `APP_ENV=release-sim`).

### 3.4 Ports (host = container)
web 8080 · api 8000 · records 8001 · worker metrics 9101 · dispatcher metrics 9102 · prometheus 9090 · alertmanager 9093 · alert-sink 9094 · grafana 3000 · jaeger UI 16686 · OTLP/HTTP 4318 · postgres 5432 · redis 6379.

### 3.5 Compose services
Project name `mc`. Core (no profile): `postgres`, `redis`, `api`, `records`, `worker`, `dispatcher`, `web`. Profile `obs`: `prometheus`, `alertmanager`, `alert-sink`, `grafana`, `jaeger`. Overlay `compose.release.yaml`: `router`, `api-v1`, `api-v2` (§14.3).

---

## 4. Architecture

```mermaid
flowchart LR
  UI[Browser] --> WEB[web nginx :8080]
  WEB -->|/api| API[api gateway :8000]
  API -->|SQL| PG[(PostgreSQL)]
  API -->|HTTP: timeout, retry GET, breaker, bulkhead| REC[records service :8001]
  REC -->|SQL incl. audit| PG
  DISP[dispatcher :9102] -->|SQL poll, state changes| PG
  DISP -->|publish job_id| RED[(Redis)]
  RED --> WRK[worker :9101]
  WRK -->|SQL claim + finalize| PG
  PROM[Prometheus] -.scrape.-> API
  PROM -.scrape.-> REC
  PROM -.scrape.-> DISP
  PROM -.scrape.-> WRK
  PROM --> AM[Alertmanager] --> SINK[alert-sink :9094]
  GRAF[Grafana] --> PROM
  API -.OTLP.-> JAE[Jaeger]
```

```mermaid
sequenceDiagram
  participant UI
  participant API
  participant PG as PostgreSQL
  participant D as Dispatcher
  participant R as Redis
  participant W as Worker
  UI->>API: POST /prescriptions (Idempotency-Key)
  API->>PG: one txn: insert request + job(pending_dispatch)
  API-->>UI: 202 pending
  D->>PG: poll eligible jobs (FOR UPDATE SKIP LOCKED)
  D->>R: publish job_id
  D->>PG: state=queued, lease set
  R->>W: deliver job_id
  W->>PG: claim (queued -> processing)
  W->>PG: one txn: insert fulfillment (unique) + state=completed
  UI->>API: GET /prescriptions/{id}
  API-->>UI: completed
```

User story (must be visible in the UI): one clinic employee books an appointment, reviews a synthetic record, submits a prescription request; an Operations view shows each workflow as `healthy` / `degraded` / `down`, what is safely queued, and what an operator should do next.

---

## 5. Contracts

### 5.1 Roles and permissions
Synthetic users (seeded, passwordless dev login): 2 each of `receptionist`, `nurse`, `physician`, `ops_admin`.

| Capability | receptionist | nurse | physician | ops_admin |
|---|---|---|---|---|
| List clinicians, slots, patient directory (id + display_name only) | ✔ | ✔ | ✔ | ✔ |
| Book / reschedule / cancel / list appointments | ✔ | ✔ | ✔ | ✘ |
| Read patient record | ✘ | ✔ | ✔ | ✘ |
| Submit prescription | ✘ | ✘ | ✔ | ✘ |
| View prescription status | ✘ | ✔ | ✔ | ✔ |
| Ops endpoints (status, jobs, requeue, audit) | ✘ | ✘ | ✘ | ✔ |

`ops_admin` MUST NOT read patient records (separation of duties).

### 5.2 Endpoints (prefix `/api/v1` unless noted)

| Method + path | Roles | Success | Notes |
|---|---|---|---|
| `POST /auth/dev-login` `{username}` | none | 200 `{token, role, user}` | Only when `APP_ENV != prod`. Token TTL 8 h. |
| `GET /clinicians` | any | 200 | |
| `GET /patients?q=` | any | 200 | Directory only: `id`, `display_name`. |
| `GET /slots?clinician_id&date_from&date_to` | any | 200 | Open slots only. |
| `GET /appointments?patient_id=` | appt roles | 200 | |
| `POST /appointments` `{patient_id, slot_id}` | appt roles | 201 | 409 `SLOT_TAKEN` |
| `POST /appointments/{id}/reschedule` `{new_slot_id}` | appt roles | 200 | 409 `SLOT_TAKEN`, 409 `INVALID_STATE` |
| `POST /appointments/{id}/cancel` | appt roles | 200 | Cancelling an already-cancelled appointment returns 200 unchanged. |
| `GET /patients/{id}/record` | nurse, physician | 200 | Proxied to records service. 503 `RECORDS_UNAVAILABLE` when degraded. |
| `POST /prescriptions` `{patient_id, medication_code, quantity}` + header `Idempotency-Key` | physician | **202** | Replay with same key+payload returns the same 202 body plus header `Idempotent-Replay: true`. Same key + different payload → 409 `IDEMPOTENCY_CONFLICT`. |
| `GET /prescriptions/{id}` | nurse, physician, ops_admin | 200 | |
| `GET /prescriptions?patient_id=` | nurse, physician, ops_admin | 200 | |
| `GET /ops/status` | ops_admin | 200 | Workflow + dependency health (JSON in §5.6). Never blocks on dependencies. |
| `GET /ops/jobs?state=` | ops_admin | 200 | |
| `POST /ops/jobs/{id}/requeue` | ops_admin | 200 | Only from `failed`. Writes `audit_events`. |
| `GET /ops/audit?limit=` | ops_admin | 200 | Recent `record_access_audit` rows. |
| `GET /healthz`, `GET /readyz`, `GET /metrics` (no prefix, no auth) | none | 200 | §5.5 |
| `POST /_faults/...` (no prefix) | fault token | 200 | Dev only, §11.0 |

The records service exposes `GET /records/{patient_id}`, `/healthz`, `/readyz`, `/metrics`, and `/_faults/...`.

### 5.3 Error envelope (every non-2xx response)
```json
{"error": {"code": "SLOT_TAKEN", "message": "Human readable, no PHI", "correlation_id": "abc123...", "details": null}}
```
| Code | HTTP | When |
|---|---|---|
| `VALIDATION_ERROR` | 422 | Pydantic/body/query validation fails |
| `IDEMPOTENCY_KEY_REQUIRED` | 400 | Missing/invalid `Idempotency-Key` |
| `UNAUTHENTICATED` | 401 | Missing/invalid/expired token |
| `FORBIDDEN` | 403 | Role not allowed |
| `NOT_FOUND` | 404 | Unknown id |
| `SLOT_TAKEN` | 409 | Slot not open |
| `INVALID_STATE` | 409 | e.g. reschedule a cancelled appointment |
| `IDEMPOTENCY_CONFLICT` | 409 | Same key, different payload |
| `RECORDS_UNAVAILABLE` | 503 | Records dependency degraded. Headers `Retry-After`, `X-Degraded: patient-records` |
| `DEPENDENCY_UNAVAILABLE` | 503 | Database unreachable / pool exhausted / statement timeout. Header `Retry-After: 5` |
| `INTERNAL_ERROR` | 500 | Unexpected. No stack trace in the body. |

### 5.4 Headers
- `X-Correlation-ID`: accepted if it matches `^[A-Za-z0-9_-]{8,64}$`, otherwise a new `uuid4().hex` is generated. ALWAYS returned on every response, including errors.
- `Idempotency-Key`: must match `^[A-Za-z0-9_-]{16,64}$`.
- The frontend generates one idempotency key per prescription form instance and reuses it on every retry of that submission.

### 5.5 Health semantics
- `/healthz` (liveness): 200 `{"status":"alive"}`. Performs **no I/O**.
- `/readyz` (readiness): 200 only if `SELECT 1` succeeds within 1 s; else 503. MUST NOT check Redis, the records service, or any optional dependency (otherwise one optional dependency failure would remove the whole service).
- Dependency health is exposed separately via `/api/v1/ops/status` and metrics (`dependency_up`).
- Worker and dispatcher serve `/healthz` and `/metrics` on their metrics port.

### 5.6 `/ops/status` shape
```json
{"generated_at":"2026-01-01T00:00:00Z",
 "workflows":{
  "appointments":{"status":"healthy","reason":null},
  "patient_records":{"status":"down","reason":"circuit breaker open; retry in 9s"},
  "prescriptions":{"status":"degraded","reason":"redis unavailable; 12 jobs pending dispatch"}},
 "dependencies":{"postgres":"up","redis":"down","patient_records":"up"},
 "queue":{"pending_dispatch":12,"queued":0,"processing":0,"retrying":0,"completed":340,"failed":0,"oldest_pending_age_seconds":42.1},
 "faults_active":[]}
```
Derivation rules (computed from in-memory probe results; the request path never does slow I/O):
- `appointments`: `healthy` if DB ping ok, else `down`.
- `patient_records`: breaker `closed` and probe ok → `healthy`; breaker `half_open` or probe failing → `degraded`; breaker `open` → `down`.
- `prescriptions`: `down` if DB down. Else `healthy` only if Redis probe ok AND a worker heartbeat is < 15 s old AND `oldest_pending_age_seconds` < 30. Otherwise `degraded` with a reason (submissions are still accepted and stored).
- A background probe thread in the API pings records `/healthz` and Redis `PING` every 5 s with 0.5 s timeouts. This is the only place the API touches Redis.

User-visible prescription status: `pending_dispatch|queued|processing|retrying` → **pending** ("Accepted and safely stored; processing is pending."), `completed` → **completed (simulated)**, `failed` → **failed** ("Operators have been alerted.").

---

## 6. Data model (PostgreSQL, Alembic; constraints live in the DB, not only in code)

Roles: `mc_owner` (runs migrations), `mc_app` (DML only). `record_access_audit` and `audit_events` are **insert-only** for `mc_app` (`REVOKE UPDATE, DELETE`). A test proves an UPDATE/DELETE is rejected.

- `users(id uuid pk, username text unique, role text check in 4 roles, display_name text)`
- `patients(id uuid pk, display_name text)`
- `patient_records(patient_id uuid pk fk, summary text, conditions jsonb, updated_at timestamptz)` — synthetic filler such as "Condition-A".
- `clinicians(id uuid pk, display_name text, specialty text)`
- `slots(id uuid pk, clinician_id fk, starts_at timestamptz, ends_at timestamptz, status text check in ('open','booked'), unique(clinician_id, starts_at))` — 30-minute slots.
- `appointments(id uuid pk, patient_id fk, clinician_id fk, slot_id fk, status text check in ('booked','cancelled'), created_by fk, created_at, updated_at, version int)`; **unique partial index on `(slot_id) WHERE status='booked'`**.
- `medications(code text pk, name text, simulate text check in ('none','transient_fail','permanent_fail','slow'))` — see §7.4.
- `prescription_requests(id uuid pk, patient_id fk, medication_code fk, quantity int check 1..90, idempotency_key text, request_hash text, created_by fk, created_at, unique(created_by, idempotency_key))`
- `prescription_jobs(id uuid pk, prescription_id uuid unique fk, state text check in the 6 states, attempts int default 0, max_attempts int default 5, next_attempt_at timestamptz, lease_expires_at timestamptz, last_error text, correlation_id text, traceparent text, created_at, updated_at, completed_at)`
- `prescription_fulfillments(id uuid pk, prescription_id uuid **unique** fk, fulfilled_at timestamptz, simulated_ref text)` — the logical side effect.
- `record_access_audit(id bigserial pk, occurred_at timestamptz, actor_user_id uuid, actor_role text, patient_id uuid, outcome text check in ('allowed','denied','not_found','unavailable'), correlation_id text)`
- `audit_events(id bigserial pk, occurred_at timestamptz, entity_type text, entity_id text, from_state text, to_state text, actor text, correlation_id text, detail jsonb)` — state transitions and operator actions.
- `service_heartbeats(service text, instance text, beat_at timestamptz, primary key(service, instance))` — worker/dispatcher write every 5 s.
- `rpo_probe(seq bigint pk, written_at timestamptz)` — used only by recovery drills (§13).

Indexes: `slots(clinician_id, starts_at) where status='open'`, `prescription_jobs(state, next_attempt_at)`, `prescription_jobs(lease_expires_at)`.

Seed (deterministic, `seed=42`): 8 users, 200 patients, 10 clinicians, slots for the next 14 days (weekdays 09:00–16:30 UTC), 13 medications (10 normal `SYN-MED-001`..`SYN-MED-010` with `simulate='none'`, plus `SYN-MED-TRANSIENT`, `SYN-MED-POISON` and `SYN-MED-SLOW` used only by tests and drills), and `seed/manifest.json` with table counts and a checksum of non-timestamp content.

---

## 7. Prescription pipeline

### 7.1 States and legal transitions (enforced in code AND covered by an exhaustive unit test)

| From | To | Actor | Condition |
|---|---|---|---|
| (new) | `pending_dispatch` | api | submit, same txn as the request row |
| `pending_dispatch` | `queued` | dispatcher | publish to Redis succeeded; sets `lease_expires_at = now()+60s` |
| `queued` | `queued` | dispatcher | lease expired → republish and refresh lease (redelivery; no state change event) |
| `queued` | `processing` | worker | claim succeeded |
| `processing` | `completed` | worker | success (terminal) |
| `processing` | `retrying` | worker | error and `attempts < max_attempts` |
| `processing` | `failed` | worker | error and `attempts >= max_attempts` |
| `processing` | `retrying` | dispatcher | lease expired (worker lost) and `attempts < max_attempts` |
| `processing` | `failed` | dispatcher | lease expired and `attempts >= max_attempts` |
| `retrying` | `queued` | dispatcher | `next_attempt_at <= now()` and publish succeeded |
| `failed` | `pending_dispatch` | ops_admin | requeue; resets `attempts` to 0; writes `audit_events` |

Every real state change writes an `audit_events` row in the same transaction. Nothing else is allowed.

### 7.2 Submit (API)
One transaction:
1. Validate payload, patient, medication.
2. `request_hash = sha256(canonical_json({patient_id, medication_code, quantity}))`.
3. `INSERT INTO prescription_requests … ON CONFLICT (created_by, idempotency_key) DO NOTHING RETURNING id`.
4. If no row returned: load the existing row. Same hash → return the original 202 body with `Idempotent-Replay: true`. Different hash → 409 `IDEMPOTENCY_CONFLICT`.
5. If inserted: insert the job (`pending_dispatch`, `correlation_id`, `traceparent`) and an `audit_events` row.
6. Commit, then respond 202. **If the commit fails or the DB is down, respond 503 — never 202.**

The API does NOT publish to Redis.

### 7.3 Dispatcher loop (every 1 s; a standalone process, not Celery beat)
1. Open a transaction. `SELECT … FROM prescription_jobs WHERE state='pending_dispatch' OR (state='retrying' AND next_attempt_at <= now()) OR (state IN ('queued','processing') AND lease_expires_at < now()) ORDER BY created_at LIMIT 50 FOR UPDATE SKIP LOCKED`.
2. For `processing` with expired lease: apply the transition rule from §7.1 (→ `retrying` or `failed`) and continue; the next loop publishes it.
3. For the others: `apply_async(args=[job_id])` (message contains only the job id), then set `state='queued'`, `lease_expires_at=now()+60s`, write the audit event.
4. If publishing raises (Redis down): roll back that item, increment `dispatch_attempts_total{outcome="error"}`, sleep with backoff (1 s doubling to 10 s, with jitter), continue. Jobs stay `pending_dispatch`; nothing is lost.
5. Every loop: update gauges (`prescription_jobs{state}`, oldest pending age, Redis queue depth) and `dependency_up`, and write the heartbeat row. If PostgreSQL is unreachable, set `dependency_up{dependency="postgres"}=0` and retry with backoff.

### 7.4 Worker task `process_prescription(job_id)`
Celery settings: `acks_late=True`, `worker_prefetch_multiplier=1`, `task_time_limit=30`, `task_soft_time_limit=20`, `broker_connection_retry_on_startup=True`, Redis `visibility_timeout=120`. The task never relies on Celery retries.
1. **Claim:** `UPDATE prescription_jobs SET state='processing', attempts=attempts+1, lease_expires_at=now()+interval '60 seconds', updated_at=now() WHERE id=:id AND state='queued' RETURNING …`. Zero rows → log `job_claim_skipped`, return (stale/duplicate delivery is a harmless no-op).
2. **Work:** call the simulated pharmacy. Behaviour by `medications.simulate`: `none` → succeed after ~50 ms; `transient_fail` → raise while `attempts <= 2`, then succeed; `permanent_fail` → always raise; `slow` → sleep 10 s then succeed.
3. **Success:** one transaction: `INSERT INTO prescription_fulfillments … ON CONFLICT (prescription_id) DO NOTHING`; `UPDATE … SET state='completed', completed_at=now() WHERE id=:id AND state='processing'`; audit event.
4. **Failure:** one transaction: `attempts >= max_attempts` → `failed`, else `retrying` with `next_attempt_at = now() + backoff(attempts)`; store `last_error` as exception class + short message (no PHI, ≤200 chars); audit event.
5. Backoff: full jitter, `delay = uniform(0, min(60, 2 * 2**(attempts-1)))` seconds (`base=2`, `cap=60`, both env-configurable).

**Guarantee statement (use these exact words in docs):** delivery is *at-least-once*; the *logical effect* is exactly-once because of the claim guard and the `UNIQUE(prescription_id)` constraint on fulfillments.

---

## 8. Resilience policy

### 8.1 Timeouts, retries, pools (all values configurable via env, these are defaults)

| Call | Connect | Read / total | Retries | Notes |
|---|---|---|---|---|
| gateway → records | 0.5 s | 1.5 s per attempt | **GET only**: max 2 retries, full-jitter backoff (base 0.1 s, cap 0.5 s), retry only on timeout / connection error / 502 / 503 / 504, overall deadline 3 s | bulkhead + breaker apply (§8.2, §8.3) |
| any service → PostgreSQL | 2 s | `statement_timeout=3000` ms (worker 5000 ms) | none in request path | `pool_size=5`, `max_overflow=5`, `pool_timeout=2` s, `pool_pre_ping=True` |
| dispatcher → Redis | 0.5 s | 0.5 s | loop-level backoff 1 s → 10 s with jitter | |
| API probe → records / Redis | 0.5 s | 0.5 s | none | background thread only |
| Celery task | – | soft 20 s / hard 30 s | none (state machine retries) | lease 60 s |
| Browser → API | – | 8 s | GET retried once; POST retried only with the same `Idempotency-Key` | |

Non-idempotent operations (booking, cancel, reschedule) are NOT retried automatically by the gateway.

### 8.2 Circuit breaker (`shared/resilience/breaker.py`)
States `closed` → `open` → `half_open` → (`closed` | `open`).
- Rolling window of the last 10 call outcomes; trips when at least 6 calls are recorded and failure ratio ≥ 0.5.
- Failures = timeout, connection error, HTTP 5xx. 4xx are NOT failures. Calls rejected while open are NOT recorded.
- `open` lasts 15 s, then `half_open` allows exactly 1 probe call; success → `closed` (window cleared), failure → `open` again.
- Thread-safe (lock), clock injectable for tests, exposes `remaining_open_seconds()`.
- Metrics: `circuit_breaker_state{dependency}` (0 closed, 1 open, 2 half_open), `circuit_breaker_transitions_total{dependency,to_state}`.

### 8.3 Bulkhead (`shared/resilience/bulkhead.py`)
Non-blocking semaphore: at most 8 concurrent in-flight calls to records. When full, reject immediately (`outcome="rejected_bulkhead"`) → 503 `RECORDS_UNAVAILABLE`. Purpose: slow record reads must never consume the thread pool that serves appointments.
Call order: `bulkhead.acquire → for each attempt: breaker.allow → HTTP call → breaker.record → (retry?) → bulkhead.release`.

### 8.4 Degraded behaviour (what the user sees)
- Records unavailable: 503 `RECORDS_UNAVAILABLE`, UI text "Patient records are temporarily unavailable. Appointments are unaffected." The gateway writes a `record_access_audit` row with `outcome='unavailable'`.
- Redis down or workers stopped: prescriptions still accepted (202, shown as pending); Ops view shows `degraded` with the reason.
- PostgreSQL unreachable or pool exhausted: fast 503 `DEPENDENCY_UNAVAILABLE` (≤ ~2.5 s), never a hang, never a false success. `/readyz` → 503, `/healthz` stays 200.

---

## 9. Observability specification

### 9.1 Logs
JSON, one object per line, to stdout. Required fields: `ts` (UTC ISO), `level`, `service`, `event`, `correlation_id`, `trace_id`, `span_id`. Request logs add `method`, `route` (template), `status`, `duration_ms`. May include UUID ids and `actor_role`. MUST NOT include names, record contents, tokens, passwords or request bodies. A test seeds a known name/summary, exercises every endpoint, and asserts those strings never appear in captured logs.
Correlation ID flows: browser/gateway → records (header) → job row (`prescription_jobs.correlation_id`) → worker logs/spans. Searchable via `scripts/trace_logs.sh <correlation_id>` (`docker compose logs --no-color | jq`). Loki is optional stretch, not required.

### 9.2 Metrics catalogue (names and labels are fixed)
Label rule: `route` is the FastAPI route **template** (`/api/v1/appointments/{id}`), `unmatched` otherwise. Never use ids, usernames or raw paths as label values.

| Metric | Type | Labels |
|---|---|---|
| `http_requests_total` | counter | `service, method, route, status` |
| `http_request_duration_seconds` | histogram, buckets `0.005,0.01,0.025,0.05,0.1,0.2,0.3,0.4,0.5,0.75,1,1.5,2,3,5` | `service, method, route` |
| `http_requests_in_flight` | gauge | `service` |
| `dependency_calls_total` | counter | `dependency, outcome` (`ok,timeout,error,rejected_open,rejected_bulkhead`) |
| `dependency_call_duration_seconds` | histogram | `dependency, outcome` |
| `circuit_breaker_state` | gauge | `dependency` |
| `circuit_breaker_transitions_total` | counter | `dependency, to_state` |
| `bulkhead_in_use` | gauge | `dependency` |
| `db_pool_checked_out` | gauge | `service` |
| `db_pool_timeouts_total` | counter | `service` |
| `dependency_up` | gauge | `service, dependency` (`postgres,redis,patient_records`) |
| `record_access_total` | counter | `outcome` |
| `prescription_jobs` | gauge | `state` (all 6 states, dispatcher) |
| `prescription_oldest_pending_age_seconds` | gauge | – (dispatcher) |
| `redis_queue_depth` | gauge | – (dispatcher, `LLEN celery`) |
| `dispatch_attempts_total` | counter | `outcome` (`ok,error`) |
| `job_transitions_total` | counter | `to_state` |
| `worker_jobs_processed_total` | counter | `outcome` (`completed,retry,failed,skipped`) |
| `worker_job_duration_seconds` | histogram | – |
| `worker_heartbeat_timestamp_seconds` | gauge | – |
| `fault_injection_active` | gauge | `service, kind` |
| `app_info` | gauge (=1) | `service, version` |

### 9.3 Recording rules, SLI definitions, alerts
Prometheus `scrape_interval: 5s`, `evaluation_interval: 5s`. Jobs: `api`, `records`, `worker`, `dispatcher`, `prometheus`.

**SLI definition.** Appointment routes = `route=~"/api/v1/(slots|appointments|clinicians).*"`, `service="api"`. *Bad* = status 5xx. *Valid* = all requests (4xx such as 409 `SLOT_TAKEN` are correct behaviour and count as good).

Worked recording-rule pattern (copy this pattern for other windows):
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
Create the same for windows `30s`, `10m`. Latency: `histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket{…}[2m])))`.

Multi-window multi-burn-rate (SRE Workbook style). Error budget for 99.5% is 0.005. **Lab windows** (compressed so drills finish in minutes) are used in `rules/`; the production-equivalent windows are documented in `docs/slo-definitions.md`.

| Alert | Condition (lab) | `for` | Severity |
|---|---|---|---|
| `AppointmentApiFastBurn` | `error_ratio:rate2m > 14.4*0.005` AND `error_ratio:rate30s > 14.4*0.005` AND `requests:rate2m > 0.5` | 10s | page |
| `AppointmentApiSlowBurn` | `error_ratio:rate10m > 6*0.005` AND `error_ratio:rate2m > 6*0.005` AND `requests:rate2m > 0.5` | 1m | ticket |
| `AppointmentLatencyP95High` | appointments p95 (2m) > 0.3 and `requests:rate2m > 0.5` | 1m | ticket |
| `RecordsBreakerOpen` | `circuit_breaker_state{dependency="patient_records"} == 1` | 10s | ticket |
| `RecordsLatencyP95High` | records route p95 (2m) > 0.4 | 1m | ticket |
| `PrescriptionBacklog` | `prescription_oldest_pending_age_seconds > 60` | 15s | ticket |
| `WorkerDown` | `up{job="worker"} == 0` OR `time() - worker_heartbeat_timestamp_seconds > 20` | 15s | page |
| `PrescriptionJobsFailed` | `prescription_jobs{state="failed"} > 0` | 0s | ticket |
| `DependencyDown` | `dependency_up == 0` | 10s | page |
| `TargetDown` | `up{job=~"api|records|dispatcher"} == 0` | 15s | page |

Every alert has `summary`, `description` and `runbook` annotations (path to a file in `docs/runbooks/`). Alertmanager: `group_wait: 0s`, `group_interval: 10s`, `repeat_interval: 1m` (lab), single receiver = webhook to `alert-sink`. `alert-sink` stores each received alert with its **receive timestamp** and exposes `GET /alerts`; this timestamp is the official "alert timestamp" for time-to-detect.
Alert rules MUST be tested with `promtool test rules` using synthetic time series (healthy → no alert; burning → alert fires; low traffic → no alert), in addition to being tested by real drills.

### 9.4 Dashboards (generated by `observability/grafana/generate_dashboards.py`, provisioned from files)
1. **SLO overview:** SLI per SLO, error-budget consumed over the lab window, burn rate, workflow status.
2. **API RED:** rate, errors, p50/p95/p99 by route, in-flight.
3. **Dependencies & resilience:** breaker state, dependency call outcomes, bulkhead, DB pool, `dependency_up`.
4. **Prescription pipeline:** jobs by state, oldest pending age, queue depth, processing rate, retries/failures.
5. **Fault lab & release:** `fault_injection_active`, canary vs baseline error ratio and latency.
Drills POST Grafana annotations (fault start, fault removed, recovered). `scripts/check_dashboards.py` verifies every panel query returns without error against live Prometheus.

### 9.5 Traces
Server spans for every request (attribute `correlation_id`), client spans for httpx and SQLAlchemy. On submit, store `traceparent` in the job row. The worker extracts it and creates `process_prescription` as a child, so the API request and the job share one `trace_id`. Test with an in-memory span exporter.

---

## 10. Service-level objectives (initial **targets**, not results)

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
`docs/error-budget-policy.md`: when the budget for SLO-1 is exhausted in a window, releases freeze and reliability work takes priority; the release gate (§14.3) is the mechanism that enforces rollback.
`docs/slo-definitions.md` MUST define: load profile (§12.2), window, excluded requests (health, metrics, ops, auth), and the production-equivalent burn-rate windows (1 h/5 m at 14.4×, 6 h/30 m at 6×, 3 d/6 h at 1×).

---

## 11. Failure lab

### 11.0 Drill harness (`scripts/drill.py <scenario-id>`, `make drill S=<id>`)
Steps: (1) preflight: stack healthy, canary passes, `fault_injection_active` all 0; (2) start baseline load (k6, background) and an independent **prober** that calls one *unrelated* workflow every 200 ms; (3) record `baseline_start`; (4) inject the fault and record `fault_start`; (5) poll `alert-sink` every 1 s for the expected alert, record `alert_received`; (6) hold the fault for the scenario duration, run scenario assertions; (7) remove the fault, record `fault_removed`; (8) poll the canary every 1 s until recovery criteria hold, record `recovered`; (9) run integrity checks (`scripts/integrity.py`); (10) write `evidence/<date>/<scenario>/run-<n>/result.json`, Grafana annotations, exit non-zero if any assertion failed.
`result.json` keys: `scenario, run_id, git_sha, env` (output of `scripts/env_info.sh`), `timestamps{baseline_start,fault_start,alert_received,fault_removed,recovered}`, `time_to_detect_s`, `time_to_recover_s`, `unrelated_workflow{name,requests,good,availability}`, `assertions[]`, `integrity[]`, `passed`.
Each scenario is run **3 times**; all runs are kept and reported (median, min, max). No cherry-picking.
`integrity.py` checks: no slot double-booked; ≤ 1 fulfillment per prescription; every prescription has exactly one job; every `audit_events` transition is legal per §7.1; every sampled record-read correlation id has ≥ 1 audit row; no job stuck in `processing` past its lease after recovery.
Fault control: dev-only HTTP endpoints on `api` and `records` (`POST /_faults/latency {ms}`, `/_faults/errors {ratio,status}`, `/_faults/hang`, `/_faults/reset`, `GET /_faults`) protected by header `X-Fault-Token`, optional `route_prefix`. They are mounted only if `FAULTS_ENABLED=true` and `APP_ENV` in (`dev`,`release-sim`). A test proves they are absent when `APP_ENV=prod`. Infrastructure faults use `scripts/fault.sh` wrapping `docker compose stop|start`. Health, metrics and fault endpoints are exempt from injected faults.

### 11.1–11.7 Scenarios (IDs are used in filenames)
| # | ID | Inject | Expected behaviour | Detection | Recovered when | Unrelated workflow |
|---|---|---|---|---|---|---|
| S1 | `records-latency` | records +3000 ms latency | Reads time out (1.5 s), GETs retried, breaker opens, later reads fast-fail 503 `RECORDS_UNAVAILABLE`; audit rows with `unavailable` | `RecordsBreakerOpen` | fault reset, breaker `closed`, a record read returns 200 | appointments availability ≥ 99.5 % and p95 < 300 ms |
| S2 | `records-errors` | records returns 500 on 50 % of requests | Mixed 200/503; retries mask some errors; breaker may flap but never produces a retry storm (assert call amplification ≤ 3×) | `RecordsBreakerOpen` or error alerts | reset; 20 consecutive record reads succeed | appointments |
| S3 | `redis-down` | `docker compose stop redis` | Prescriptions still 202 `pending_dispatch`; dispatcher logs errors with backoff; `/readyz` stays 200; appointments and records unaffected | `DependencyDown` (redis) and `PrescriptionBacklog` | start redis; all pending jobs reach `completed`; zero duplicates | appointments + records |
| S4 | `worker-stop` | `docker compose stop worker` | Submissions accepted; jobs accumulate in `queued`; backlog grows | `WorkerDown`, `PrescriptionBacklog` | start worker; backlog drained to 0 (record drain rate) | appointments + records |
| S5 | `pg-constrained` | `ALTER ROLE mc_app CONNECTION LIMIT 3` plus a script holding connections | Requests fail **fast** (≤ ~2.5 s) with 503 `DEPENDENCY_UNAVAILABLE`; no hangs, no half-written data; `/readyz` 503, `/healthz` 200. Honest note: appointments depend on PostgreSQL, so no unrelated workflow is expected to survive | `DependencyDown`/`AppointmentApiFastBurn` | limit removed (`CONNECTION LIMIT -1`), connections released, canary passes | not applicable (documented) |
| S6 | `bad-release` | API error injection (ratio 0.5, status 500) on appointment routes, simulating a faulty deploy | Elevated 5xx | `AppointmentApiFastBurn` | fault reset ("rollback"); incident timeline generated | records + prescriptions |
| S7 | `records-hang` | records never answers (`/_faults/hang`) while ≥ 30 concurrent record reads and normal appointment traffic run | Bulkhead and timeouts keep the thread pool free; appointment p95 stays < 300 ms | `RecordsBreakerOpen` | reset | appointments |

Priority if time is short: S1, S3, S4 (minimum three measured incident reports), then S6, S7, S2, S5.

---

## 12. Evidence protocol

1. Raw outputs go to `evidence/<YYYY-MM-DD>/<name>/` (JSON, k6 summaries, logs excerpts). Committed unless > 5 MB.
2. `scripts/make_report.py` renders Markdown tables from the raw files (median/min/max over the 3 runs, incident timeline from `result.json` + alert-sink + `audit_events`). README results are inside `<!-- GENERATED:START -->…<!-- GENERATED:END -->` markers and CI fails if regenerating changes the file (`make report && git diff --exit-code`).
3. Hand-written text (analysis, lessons) MUST NOT state numbers that do not appear in the generated tables.
4. Every reported metric states: command, environment (`scripts/env_info.sh`: CPU, RAM, OS, Docker version, git SHA), date, run count.
5. Local simulation results are never presented as real hospital production outcomes.

### 12.2 Load profiles (k6, `scripts/k6/`)
- `baseline.js`: `constant-arrival-rate` 20 req/s for 5 min. Mix: 70 % appointments (list slots; book then cancel a random open slot, 409 counted as good), 15 % record reads, 15 % prescription submits (normal medications, unique idempotency keys). Logs in via dev-login in `setup()`.
- `spike.js`: ramp 20 → 100 req/s for 1 min, hold, ramp down.
Both write `--summary-export` JSON into `evidence/`.

### 12.3 Document templates
**Runbook** (`docs/runbooks/NN-name.md`) headings, in order: Symptoms · Impact · Diagnosis · Mitigation · Recovery · Verification · Escalation criteria. Contain exact commands with expected output; destructive commands marked **DESTRUCTIVE**; rollback path where applicable.
**Incident report** (`docs/incident-reports/<scenario>.md`): Summary · Impact · Timeline (generated) · Detection · Containment · Recovery · Integrity verification · What went well · What went poorly · Action items · Evidence links. Blameless tone.
**ADR** (`docs/adr/NNN-title.md`): Context · Decision · Consequences · Alternatives considered.

---

## 13. Backup and recovery

- `make backup`: `pg_dump -Fc` via `docker compose exec`, to `./backups/mc-<UTC timestamp>.dump` plus `.sha256`; keeps the newest 5.
- `scripts/backup_loop.sh <interval_seconds>`: repeats the backup (drill uses 30 s).
- `make restore-drill YES=1`: builds a clean Compose project `mcrestore` (separate volume), restores the newest dump, runs migrations check and `scripts/verify_restore.py`.
- `verify_restore.py` checks: Alembic head; row counts match `seed/manifest.json` for static tables; key constraints exist (unique `prescription_fulfillments.prescription_id`, partial unique index on appointments, insert-only grants on audit tables); invariants from `integrity.py`. **A restore is not "successful" until all checks pass.**
- **DR drill (`scripts/dr_drill.py`)**: write `rpo_probe` rows once per second and record the last *acknowledged* `seq`; run `backup_loop`; simulate disaster (`docker compose rm -sfv postgres` + remove its volume); restore; verify. **RTO** = disaster time → verification passed + canary passed. **RPO (data-loss window)** = `written_at(last acknowledged seq) − written_at(last restored seq)`. Run 3 times; report all.
- Limits stated in docs: logical backups only; no PITR; one host.

---

## 14. CI/CD and release safety

### 14.1 `.github/workflows/ci.yml` (on push and pull_request)
Jobs (each uploads logs/results as artifacts): 1 frontend lint + typecheck + Vitest; 2 Python ruff + mypy + unit tests; 3 integration tests with PostgreSQL and Redis service containers; 4 migration check (`upgrade head` → `downgrade base` → `upgrade head` on a disposable DB); 5 idempotency and failure-handling tests (`pytest -m reliability_ci`); 6 `promtool check rules` and `promtool test rules`; 7 build images; 8 Compose smoke test (`scripts/smoke.sh`); 9 security: gitleaks, pip-audit, `npm audit --audit-level=high`, Trivy image scan (fail on CRITICAL, ignore unfixed); 10 report freshness (`make report && git diff --exit-code`). Job 8 `needs` jobs 1–7. Use the current major version tag of each Action (look it up; do not guess; if no web access, record the choice in `docs/decision-requests.md`). Add `dependabot.yml` for pip, npm, docker, github-actions.
`.github/workflows/nightly-drills.yml` (schedule + manual): runs one drill and uploads evidence. Optional.

### 14.2 Container hygiene
Multi-stage backend image, non-root user, pinned base image tag, no dev dependencies, `HEALTHCHECK` on `/healthz`. A test (`tests/unit/test_dockerfile.py`) asserts non-root `USER` and no `latest` tags.

### 14.3 Release simulation (local, honest scope)
`compose.release.yaml` adds `router` (nginx weighted upstream), `api-v1` (baseline) and `api-v2` (candidate built with `APP_ENV=release-sim`, `APP_VERSION=v2-bad`, `SIMULATED_DEFECT=appointments_5xx_30pct`). Prometheus scrapes both with a `version` target label. `scripts/release_gate.py` shifts traffic 10 % → v2, then every 5 s for up to 60 s compares v2 vs v1 over the last 30 s: if v2 has ≥ 20 requests and its 5xx ratio > max(5 %, 3× v1's ratio) **or** p95 > 2× v1's p95 → **rollback** (weights to 0 %); else after 60 clean seconds → **promote** (50 %, then 100 %). It writes `evidence/<date>/release/run-<n>/decision.json` (decision, signals, timestamps). Run: a bad candidate three times (expect rollback), a good candidate (`SIMULATED_DEFECT=none`) three times (expect promote). `docs/release-safety.md` documents the decision rule, the rollback command, and the limitation: *this is a simulated defect in a local router, not production canary infrastructure*.

---

## 15. Repository layout and Makefile contract (locked names)

```text
mission-critical-healthcare/
├── AGENTS.md  plan.md  tasks.md  PROGRESS.md  README.md  Makefile
├── pyproject.toml  requirements.lock  .env.example  compose.yaml  compose.release.yaml
├── Dockerfile.backend
├── apps/
│   ├── web/            # React + TypeScript (own Dockerfile + nginx.conf)
│   ├── api/            # FastAPI gateway; modules: appointments, prescriptions, ops, records_client
│   ├── records/        # patient-records FastAPI service
│   ├── dispatcher/     # dispatcher loop + job metrics
│   └── worker/         # Celery app and tasks
├── shared/             # config, logging, errors, db, auth, metrics, telemetry, faults, jobs/state.py, resilience/
├── migrations/         # Alembic
├── seed/manifest.json
├── tests/{unit,integration,contract,reliability,recovery}/
├── observability/{prometheus,alertmanager,alert-sink,grafana}/
├── release-sim/
├── scripts/            # seed, smoke, canary, prober, drill, integrity, fault.sh, backup, restore, report, env_info.sh, k6/
├── evidence/
├── docs/{architecture.md,slo-definitions.md,error-budget-policy.md,failure-assumptions.md,test-plan.md,versions.md,retry-policy.md,release-safety.md,decision-requests.md,case-study.md,demo-script.md,adr/,runbooks/,incident-reports/,recovery-drills/}
└── .github/{workflows/,dependabot.yml}
```

**Makefile targets (all must exist by the task that first needs them)**
`help`, `venv`, `install`, `lint`, `typecheck`, `test-unit`, `test-integration`, `test-reliability`, `test` (= unit + integration), `up-infra`, `up`, `up-obs`, `down`, `reset` (needs `YES=1`), `migrate`, `migrate-check`, `seed`, `smoke`, `load-baseline`, `load-spike`, `drill S=<id>`, `integrity`, `report`, `backup`, `restore-drill`, `dr-drill`, `promtool`, `release-sim-bad`, `release-sim-good`, `resume-bullets`, `verify` (lint + typecheck + unit + integration + migrate-check + promtool + web checks), `demo`.
`pytest` markers: `unit` (no external deps), `integration` (PostgreSQL/Redis), `reliability` (full stack), `reliability_ci` (subset safe for CI), `recovery`. Integration tests use database `mc_test` (never `mc`), migrated once per session.

---

## 16. Portfolio packaging, Definition of Done, resume framing

### 16.1 README structure
1. Title, one-paragraph pitch, simulation banner.
2. 90-second demo link/GIF and architecture diagram.
3. Generated results table (SLO status, TTD/TTR per scenario, RTO/RPO, p50/p95/p99, CI status).
4. "What this demonstrates" (the §1 signal table with links).
5. Quick start with three tiers (§17): two-command demo bundle (no clone), Codespaces button, full clone (`make up && make seed`, `make demo`).
6. Failure lab summary and links to incident reports.
7. Honest limitations (single host, shared PostgreSQL, lab burn-rate windows compressed, logical backups only, local-hardware numbers, dev-login is not real authentication, simulated defects).
8. Next reliability improvement (e.g., PITR, replicas, Kubernetes + progressive delivery).

### 16.2 Definition of done (all must be true)
- A clean checkout starts with documented commands; `make seed` is reproducible.
- `make verify` passes; CI is green.
- Core workflows, authorization and idempotency have automated tests, including negative checks.
- Failure scenarios trigger and reset safely; **at least three incident reports** contain measured evidence from 3 runs each.
- Metrics, traces, logs, dashboards and alerts are demonstrably connected (walkthrough doc + `check_dashboards.py` green).
- Backup restore and integrity verification exercised; RTO/RPO measured and reported.
- `make report` is clean; no hand-written numbers (`scripts/check_claims.py` passes).
- README contains architecture, screenshots, demo steps, SLO definitions, generated results, limitations, and the simulation statement.

### 16.3 Resume framing (generated by `make resume-bullets` from evidence; never hand-filled)
> Built a simulated healthcare platform (FastAPI, PostgreSQL, Celery/Redis, React) with timeout/retry/circuit-breaker/bulkhead isolation, outbox-style durable job processing with idempotent handlers, burn-rate alerting, and tested backup recovery. In **{N}** repeatable failure drills measured median time-to-detect **{x} s** and time-to-recover **{y} s**, appointment-API p95 **{z} ms** under injected dependency failure, and restore **RTO {a} s / RPO {b} s**.

If a value has no evidence, the script prints `NOT YET MEASURED` and the bullet must not be used. Mention Kubernetes, Terraform or a cloud provider only if later implemented and tested.

### 16.4 Cut line (if time runs out)
Portfolio-viable minimum: Phases 0–4 (≥ 3 scenarios), the restore drill from Phase 5, and the basic CI job set. Release simulation (14.3), nightly drills, Playwright screenshots and extra scenarios are optional. Never skip evidence generation to add features.

---

## 17. Distribution: how a reviewer runs it (locked)

Goal: a reviewer with only Docker installed can run the system in two commands, without cloning the repo. Hosting a live public instance is a **non-goal** (free tiers sleep, expire or lack workers; a public dev-login would be unsafe).

| Tier | Needs | What works |
|---|---|---|
| A. Evidence site | a browser | Static site on GitHub Pages: architecture, generated results, incident reports, demo video. Always on, no backend. |
| B. Demo bundle | Docker only | Whole stack from prebuilt images via one file `compose.demo.yaml`. Drills that use HTTP fault endpoints are possible only from the repo; the bundle is for exploring the UI, dashboards, alerts and traces. |
| C. Codespaces / clone | browser, or git + Docker + make | Everything, including container-level drills (S3, S4, S5), backup/restore and DR drills. |

**Images** (published by CI on tag `v*`, multi-arch `linux/amd64,linux/arm64`, to `ghcr.io/shubhamshirsekar/<name>:<tag>`, lowercase): `mc-backend` (api, records, worker, dispatcher, migrate/seed via different commands), `mc-web`, `mc-alert-sink`, `mc-prometheus`, `mc-alertmanager`, `mc-grafana` (the last three are the pinned upstream image plus baked-in config, rules and dashboards). Tags: the version (`v1.0.0`) and never `latest`.

**`compose.demo.yaml` rules**
- Self-contained: no bind mounts of repo files, no `build:` sections. Only published images.
- Image tag from `${MC_TAG:-v1.0.0}`.
- One-shot `init` service runs migrations then seed, then exits; other services `depends_on` it with `service_completed_successfully`.
- All published ports bind to `127.0.0.1` only (dev-login and fault endpoints are enabled in this bundle).
- Uses `APP_ENV=dev`, `FAULTS_ENABLED=false`, fake secrets clearly labelled `demo-only`.
- Quick start shown in the README:
  `curl -fsSLO https://raw.githubusercontent.com/ShubhamShirsekar/mission-critical/main/compose.demo.yaml`
  `docker compose -f compose.demo.yaml up -d --wait`
  then web `http://localhost:8080`, Grafana `http://localhost:3000`, Jaeger `http://localhost:16686`; stop with `docker compose -f compose.demo.yaml down -v`.

**Codespaces:** `.devcontainer/devcontainer.json` with the Docker-in-Docker feature, forwarded ports 8080, 3000, 9090, 16686, and a post-create command that runs `make install`.
