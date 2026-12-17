# API Contract

## 5.1 Roles and permissions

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

## 5.2 Endpoints (prefix `/api/v1` unless noted)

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

## 5.3 Error envelope (every non-2xx response)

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

## 5.4 Headers

- `X-Correlation-ID`: accepted if it matches `^[A-Za-z0-9_-]{8,64}$`, otherwise a new `uuid4().hex` is generated. ALWAYS returned on every response, including errors.
- `Idempotency-Key`: must match `^[A-Za-z0-9_-]{16,64}$`.

The frontend generates one idempotency key per prescription form instance and reuses it on every retry of that submission.

## 5.5 Health semantics

- `/healthz` (liveness): 200 `{"status":"alive"}`. Performs **no I/O**.
- `/readyz` (readiness): 200 only if `SELECT 1` succeeds within 1 s; else 503. MUST NOT check Redis, the records service, or any optional dependency.
- Dependency health is exposed separately via `/api/v1/ops/status` and metrics (`dependency_up`).
- Worker and dispatcher serve `/healthz` and `/metrics` on their metrics port.

## 5.6 `/ops/status` shape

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

User-visible prescription status: `pending_dispatch|queued|processing|retrying` → **pending** ("Accepted and safely stored; processing is pending."), `completed` → **completed (simulated)**`, `failed` → **failed** ("Operators have been alerted.").