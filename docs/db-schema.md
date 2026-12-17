# Database Schema (PostgreSQL, Alembic)

## Roles
- `mc_owner` (runs migrations)
- `mc_app` (DML only). `record_access_audit` and `audit_events` are **insert-only** for `mc_app` (`REVOKE UPDATE, DELETE`). A test proves an UPDATE/DELETE is rejected.

## Tables

### `users(id uuid pk, username text unique, role text check in 4 roles, display_name text)`
### `patients(id uuid pk, display_name text)`
### `patient_records(patient_id uuid pk fk, summary text, conditions jsonb, updated_at timestamptz)` — synthetic filler such as "Condition-A".
### `clinicians(id uuid pk, display_name text, specialty text)`
### `slots(id uuid pk, clinician_id fk, starts_at timestamptz, ends_at timestamptz, status text check in ('open','booked'), unique(clinician_id, starts_at))` — 30-minute slots.
### `appointments(id uuid pk, patient_id fk, clinician_id fk, slot_id fk, status text check in ('booked','cancelled'), created_by fk, created_at, updated_at, version int)`; **unique partial index on `(slot_id) WHERE status='booked'`**.
### `medications(code text pk, name text, simulate text check in ('none','transient_fail','permanent_fail','slow'))` — see §7.4.
### `prescription_requests(id uuid pk, patient_id fk, medication_code fk, quantity int check 1..90, idempotency_key text, request_hash text, created_by fk, created_at, unique(created_by, idempotency_key))`
### `prescription_jobs(id uuid pk, prescription_id uuid unique fk, state text check in the 6 states, attempts int default 0, max_attempts int default 5, next_attempt_at timestamptz, lease_expires_at timestamptz, last_error text, correlation_id text, traceparent text, created_at, updated_at, completed_at)`
### `prescription_fulfillments(id uuid pk, prescription_id uuid unique fk, fulfilled_at timestamptz, simulated_ref text)` — the logical side effect.
### `record_access_audit(id bigserial pk, occurred_at timestamptz, actor_user_id uuid, actor_role text, patient_id uuid, outcome text check in ('allowed','denied','not_found','unavailable'), correlation_id text)`
### `audit_events(id bigserial pk, occurred_at timestamptz, entity_type text, entity_id text, from_state text, to_state text, actor text, correlation_id text, detail jsonb)` — state transitions and operator actions.
### `service_heartbeats(service text, instance text, beat_at timestamptz, primary key(service, instance))` — worker/dispatcher write every 5 s.
### `rpo_probe(seq bigint pk, written_at timestamptz)` — used only by recovery drills (§13).

## Indexes
- `slots(clinician_id, starts_at) where status='open'`
- `prescription_jobs(state, next_attempt_at)`
- `prescription_jobs(lease_expires_at)`

## Seed (deterministic, `seed=42`)
- 8 users
- 200 patients
- 10 clinicians
- Slots for the next 14 days (weekdays 09:00–16:30 UTC)
- 13 medications (10 normal `SYN-MED-001`..`SYN-MED-010` with `simulate='none'`, plus `SYN-MED-TRANSIENT`, `SYN-MED-POISON` and `SYN-MED-SLOW`)
- `seed/manifest.json` with table counts and a checksum of non-timestamp content.