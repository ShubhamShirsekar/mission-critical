# tasks.md — Ordered backlog

Rules: follow `AGENTS.md`. Do tasks in ID order, one at a time. Gaps in numbering are intentional. `H-` tasks are for the human: stop and ask. `Read:` lists the only `plan.md` sections you need. `Verify:` must pass with real output before you commit. A task with **Negative check** requires the procedure in `AGENTS.md` §3.

Branches and pull requests: never commit to `main`. Each phase has one branch (the `Branch:` line under its heading). Every task is a commit on that branch, pushed after each commit. The phase gate task (`T-0x9`-style) updates the README status table, opens ONE pull request for the whole phase (`AGENTS.md` §3a) and then STOPS: the human reviews, merges with a merge commit and creates the `phase-N` tag. Do not start the next phase before the human confirms the merge.

---

# PHASE 0 — Foundations and design
Branch: `phase-0-foundations`

### H-001 Prerequisites (HUMAN)
Human installs/has: Docker with Compose v2, GNU make, Python 3.12, Node LTS (22 unless decided otherwise), git, jq, curl, a GitHub repository. Human creates `docs/versions.md` rows (see T-001) or lets the builder resolve them. Repository: `https://github.com/ShubhamShirsekar/mission-critical`. Human makes sure the builder's machine can push to it without a prompt (SSH key or credential helper) and confirms with `git ls-remote https://github.com/ShubhamShirsekar/mission-critical.git`. Human also: runs `gh auth login` (so `gh pr create` works), sets `git config --global user.name/user.email`, pushes the three planning files to `main` once, then protects `main` on GitHub (Settings → Rules → Rulesets, or Branch protection): require a pull request before merging, block force pushes. Required status checks are added after Phase 6. Builder: stop and ask if `docker compose version`, `python3.12 --version`, `node --version`, `jq --version`, `gh --version` fail, or if `git ls-remote` fails.

### T-001 Repository skeleton
Needs: H-001 · Read: §2, §3, §15
Make: directory tree from §15 (empty dirs with `.gitkeep`), `.gitignore` (`.venv`, `venv`, node_modules, `.pi/`, `*:Zone.Identifier`, `.env`, `.data`, `backups/`, `evidence/tmp/`), `.env.example` (all vars of §3.3, fake values), `README.md` stub (title + simulation banner + "work in progress"), `LICENSE` (MIT), `.gitattributes` (`* text=auto eol=lf`), `PROGRESS.md`, `docs/versions.md`, `docs/decision-requests.md`.
Do: In `docs/versions.md` list every image/tool from §3.1 with an **exact resolved version** (resolve images with `docker pull <image>:<major>` then `docker image inspect`; never `latest`). The human already initialised the repository and pushed the planning files to `main`: do NOT run `git init`. Follow `AGENTS.md` §3a to create the branch `phase-0-foundations`, and commit there. Existing root files that conflict with §15 (an empty `requirements.txt`, a `venv/` folder, a stub `README.md`) may be replaced or removed. Never modify or delete `AGENTS.md`, `plan.md` or `tasks.md`.
Verify: `git branch --show-current && git log --oneline | head -3 && git remote -v && git status -sb | head -2 && ls docs && docker compose version && python3.12 --version`

### T-002 Python project, Makefile, quality tooling
Needs: T-001 · Read: §3.1, §15
Make: `pyproject.toml` (ruff, mypy strict-ish, pytest with the 5 markers from §15, package dirs `apps`, `shared`), `Makefile` with every target name from §15 (unimplemented ones print `not implemented yet` and exit 1), `requirements.lock`, `tests/unit/test_smoke.py` (one trivial real test of an importable `shared` module).
Do: `make venv install` creates `.venv` and installs; `requirements.lock` produced with `pip freeze` after installing compatible ranges.
Verify: `make help | head -30 && make lint && make typecheck && make test-unit`

### T-003 Design documents
Needs: T-001 · Read: §1, §4, §5, §6, §8, §10, §11, §12.3
Make: `docs/architecture.md` (the two Mermaid diagrams from §4 + component table + request flows), `docs/failure-assumptions.md` (what can fail, what we assume), `docs/test-plan.md` (map §9 testing layers to marker names and make targets), `docs/slo-definitions.md` (§10 tables, load profile §12.2, windows, exclusions, production burn-rate windows), `docs/error-budget-policy.md`, `docs/adr/001..005-*.md` (§3.2, ADR template §12.3), `docs/api-contract.md` (§5 tables), `docs/db-schema.md` (§6).
Do: Copy decisions from plan.md; do not invent new ones. No measured numbers anywhere.
Verify: `ls docs docs/adr && grep -c '```mermaid' docs/architecture.md` (expect 2)

### T-004 Core infrastructure in Compose
Needs: T-002 · Read: §3.4, §3.5, §6 (roles)
Make: `compose.yaml` with `postgres` (16, healthcheck, volume) and `redis` (7, `--appendonly yes --appendfsync everysec`, healthcheck), `scripts/db-init.sql` (creates databases `mc`, `mc_test`; roles `mc_owner`, `mc_app` with passwords from env; `GRANT CONNECT`). Make targets `up-infra`, `down`, `reset` (guard: `YES=1`, prints what is deleted).
Verify: `make up-infra && docker compose ps && docker compose exec -T postgres psql -U postgres -c '\du' | head -20 && docker compose exec -T redis redis-cli ping`

### T-005 Phase 0 gate
Needs: T-003, T-004 · Read: §16.2
Do: Check the Phase 0 acceptance: docs explain boundaries; no real data needed; scope and non-goals explicit. Update README status table. Open the phase pull request (`AGENTS.md` §3a) and STOP until the human merges it and tags `phase-0`.
Verify: `make lint && make test-unit && git status -sb | head -3`

---

# PHASE 1 — Working workflows (synthetic data)
Branch: `phase-1-workflows`

### T-010 Config module
Needs: T-005 · Read: §3.3
Make: `shared/config.py` (pydantic-settings `Settings`, cached `get_settings()`), `tests/unit/test_config.py`.
Do: `APP_ENV` is a validated enum. Timeouts/pool values from §8.1 are fields with those defaults.
Verify: `make test-unit ARGS=tests/unit/test_config.py`

### T-011 Structured logging and correlation context
Needs: T-010 · Read: §9.1, §5.4
Make: `shared/logging.py` (structlog JSON; contextvars for `correlation_id`, `trace_id`, `span_id`), `shared/correlation.py` (validation regex, generation), tests.
Do: Test the regex accepts/rejects the cases in §5.4. Test that JSON lines contain the required fields.
Verify: `make test-unit ARGS="tests/unit/test_logging.py tests/unit/test_correlation.py"`

### T-012 Error envelope
Needs: T-010 · Read: §5.3
Make: `shared/errors.py` (`AppError(code, http_status, message, headers)`, all codes from §5.3, FastAPI exception handlers for `AppError`, validation errors, unexpected exceptions), tests.
Do: Unexpected exceptions return `INTERNAL_ERROR` with no stack trace in the body. The envelope always includes `correlation_id`.
Verify: `make test-unit ARGS=tests/unit/test_errors.py`

### T-013 Database layer
Needs: T-010, T-004 · Read: §8.1 (Postgres row), §6
Make: `shared/db.py` (engine factory with `connect_timeout=2`, `options=-c statement_timeout=…`, pool settings, `session_scope()`), `db_pool_checked_out` hooks deferred to T-051, tests.
Do: Map `sqlalchemy.exc.OperationalError`, `TimeoutError` (pool) and statement timeout to `AppError(DEPENDENCY_UNAVAILABLE)`.
Verify: `make test-integration ARGS=tests/integration/test_db.py` (tests: simple query; statement timeout via `pg_sleep(5)` raises mapped error within ~3.5 s; pool exhaustion raises mapped error within ~2.5 s)

### T-014 Migration 001: core tables
Needs: T-013 · Read: §6
Make: Alembic config under `migrations/`, revision 001 creating `users, patients, patient_records, clinicians, slots, appointments, record_access_audit, audit_events, service_heartbeats, rpo_probe`, all constraints/indexes from §6, grants for `mc_app` (DML only; **REVOKE UPDATE, DELETE on `record_access_audit` and `audit_events`**), `make migrate`, `make migrate-check` (upgrade head → downgrade base → upgrade head on `mc_test`).
Verify: `make migrate && make migrate-check`
Then: `tests/integration/test_schema.py` asserts: partial unique index on appointments exists; UPDATE and DELETE on audit tables as `mc_app` fail with permission denied; inserting two `booked` appointments for the same slot fails.
Verify: `make test-integration ARGS=tests/integration/test_schema.py`
**Negative check:** drop the partial unique index in a scratch DB and confirm the double-booking test fails.

### T-015 Migration 002: prescription tables
Needs: T-014 · Read: §6, §7
Make: revision 002 with `medications, prescription_requests, prescription_jobs, prescription_fulfillments`, constraints/indexes per §6 (including `UNIQUE(prescription_id)` on fulfillments and jobs, `UNIQUE(created_by, idempotency_key)`), grants.
Verify: `make migrate-check && make test-integration ARGS=tests/integration/test_schema.py`

### T-016 Deterministic seed
Needs: T-015 · Read: §6 (seed paragraph), §2
Make: `scripts/seed.py` (`make seed`: guarded by `APP_ENV=dev`; truncates data tables then inserts; seeded RNG `42`), `seed/manifest.json` generator, tests.
Do: Patient names `Patient Alder-0001`…; medications per §6 with fictional names (e.g. "Synthamed A"). `manifest.json` stores row counts and a checksum over non-timestamp content.
Verify: `make seed && make seed && python -m scripts.seed --check` (second run produces the identical checksum; `--check` exits 0)

### T-017 Auth and roles
Needs: T-012, T-015 · Read: §5.1
Make: `shared/auth.py` (create/verify JWT HS256, `require_roles(...)` dependency, `Principal`), tests.
Do: Expired, tampered, missing tokens → 401 `UNAUTHENTICATED`; wrong role → 403 `FORBIDDEN`. Permission matrix as a table in code with a unit test that asserts every cell of §5.1.
Verify: `make test-unit ARGS=tests/unit/test_auth.py`

### T-018 API skeleton, middleware, health
Needs: T-011, T-012, T-017 · Read: §5.4, §5.5
Make: `apps/api/main.py` (app factory), middleware (correlation id, access log with `route` template, error handlers), `/healthz`, `/readyz`, `POST /api/v1/auth/dev-login`, tests via `TestClient` + real DB.
Do: `/readyz` checks only `SELECT 1` (1 s timeout). Dev-login returns 404 when `APP_ENV=prod`. Response header `X-Correlation-ID` on every response, including errors.
Verify: `make test-integration ARGS=tests/integration/test_api_basics.py`

### T-019 Appointments: domain logic
Needs: T-018, T-016 · Read: §5.2, §6
Make: `apps/api/appointments/service.py` + repository, `tests/integration/test_appointments_service.py`.
Do: Book: one txn: `UPDATE slots SET status='booked' WHERE id=:id AND status='open' RETURNING …`; none → 404 if the slot does not exist else 409 `SLOT_TAKEN`; insert appointment + `audit_events`. Cancel: lock appointment `FOR UPDATE`; if `booked` → set `cancelled` and reopen slot; if already `cancelled` return unchanged. Reschedule: lock the appointment, then `SELECT … FROM slots WHERE id IN (old,new) ORDER BY id FOR UPDATE` (ascending id avoids deadlocks), check the new slot is `open`, update both slots and the appointment (`version+1`) in one txn.
Tests must include: 20 threads booking the same slot → exactly 1 success, 19 × `SLOT_TAKEN`; cancel twice; reschedule happy path; reschedule to a taken slot leaves everything unchanged; two concurrent reschedules swapping slots never deadlock.
Verify: `make test-integration ARGS=tests/integration/test_appointments_service.py`
**Negative check:** remove the `status='open'` condition and confirm the concurrency test fails.

### T-020 Appointments, clinicians, patients, slots endpoints
Needs: T-019 · Read: §5.2, §5.3
Make: routers for `GET /clinicians`, `GET /patients`, `GET /slots`, `GET/POST /appointments…`, contract tests (status codes, error codes, role matrix).
Verify: `make test-integration ARGS=tests/integration/test_appointments_api.py`

### T-021 Records service
Needs: T-018 · Read: §5.1, §6, §9.1
Make: `apps/records/main.py` with `GET /records/{patient_id}`, `/healthz`, `/readyz`, tests.
Do: Verify JWT itself. Order of operations: authenticate → authorize role (nurse/physician) → **write audit row first and commit** → read record. Denied → audit `denied` then 403. Unknown patient → audit `not_found` then 404. If the audit insert fails → 503 `DEPENDENCY_UNAVAILABLE` and **no record data returned** (fail closed). Accept `X-Correlation-ID` and store it in the audit row.
Verify: `make test-integration ARGS=tests/integration/test_records_service.py` (tests: allowed, denied for receptionist and ops_admin, not found, audit row counts for each, fail-closed when audit insert is forced to fail)
**Negative check:** write the audit row after the read and confirm the fail-closed test fails.

### T-022 Gateway → records (plain client for now)
Needs: T-021 · Read: §5.2, §8.1
Make: `apps/api/records_client.py` using httpx with the timeouts from §8.1 (no retry/breaker yet), route `GET /api/v1/patients/{id}/record` forwarding `Authorization` and `X-Correlation-ID`. On timeout/connection error: write a `record_access_audit` row with outcome `unavailable` and return 503 `RECORDS_UNAVAILABLE`.
Verify: `make test-integration ARGS=tests/integration/test_records_proxy.py` (runs the real records app on a free port in a fixture)

### T-023 Prescriptions: submit and status
Needs: T-018, T-016 · Read: §5.2, §7.1, §7.2
Make: `apps/api/prescriptions/` service + router, `shared/jobs/state.py` (states, legal transition table from §7.1, `assert_legal(from,to)`), tests.
Do: Implement §7.2 exactly. 202 body: `{id, status:"pending", detail_state, created_at}`. `GET /prescriptions/{id}` maps states per §5.6. Unit test `test_state_machine.py` iterates ALL (from,to) pairs of the 6 states and asserts only the pairs in §7.1 are legal.
Integration tests: same key + same payload twice → one row each, second response has `Idempotent-Replay: true`; same key + different payload → 409; 20 parallel submissions with one key → exactly one request row and one job row; DB failure during submit → 503 (never 202); missing key → 400.
Verify: `make test-unit ARGS=tests/unit/test_state_machine.py && make test-integration ARGS=tests/integration/test_prescriptions_api.py`
**Negative check:** drop `UNIQUE(created_by, idempotency_key)` in a scratch DB and confirm the parallel-submission test fails.

### T-024 Frontend scaffold
Needs: T-005 · Read: §2, §5.4
Make: `apps/web` (Vite React TS strict, ESLint, Vitest), banner component with the exact text from §2 on every page, `api/client.ts` (adds `X-Correlation-ID`, parses the error envelope, 8 s timeout, GET retried once), dev-login screen (select a synthetic user), role-aware navigation.
Verify: `cd apps/web && npm ci && npm run lint && npm run typecheck && npm test -- --run && npm run build`

### T-025 Frontend: appointments view
Needs: T-024, T-020 · Read: §5.2
Make: clinician + date picker, slot list, book / reschedule / cancel with clear error messages (e.g. `SLOT_TAKEN`), Vitest tests with a mocked fetch.
Verify: `cd apps/web && npm test -- --run`

### T-026 Frontend: patient record view
Needs: T-024, T-022 · Read: §8.4
Make: record view; on `RECORDS_UNAVAILABLE` show exactly "Patient records are temporarily unavailable. Appointments are unaffected." with a retry button honouring `Retry-After`; hidden for roles without access. Tests for 200, 403, 503.
Verify: `cd apps/web && npm test -- --run`

### T-027 Frontend: prescriptions view
Needs: T-024, T-023 · Read: §5.6, §5.4
Make: submit form (one idempotency key generated per form instance, reused on retry), status list that polls every 3 s while pending. UI strings per §5.6 mapping. Tests: retry reuses the same key; pending text shown after 202.
Verify: `cd apps/web && npm test -- --run`

### T-028 Containerise the core stack
Needs: T-018, T-021, T-024 · Read: §3.5, §14.2
Make: `Dockerfile.backend` (multi-stage, non-root, pinned base, HEALTHCHECK), `apps/web/Dockerfile` + `nginx.conf` (static + `/api` proxy), Compose services `api`, `records`, `web`, `scripts/smoke.sh` (health checks, dev-login, list slots, book + cancel, record read, prescription submit → 202), `make up` / `make smoke`, `tests/unit/test_dockerfile.py`.
Verify: `make up && make migrate && make seed && make smoke` (smoke exits 0 and prints each step)

### T-029 Phase 1 gate
Needs: T-025, T-026, T-027, T-028 · Read: §16.2
Do: Run the full list: `make verify` (create the `verify` target now from available checks), core workflows work via Compose, invalid requests give predictable errors, unauthorized record access is rejected and audited, replayed idempotency keys create no second request. Update README status table. Open the phase pull request (`AGENTS.md` §3a) and STOP until the human merges it and tags `phase-1`.
Verify: `make verify`

---

# PHASE 2 — Background work and failure handling
Branch: `phase-2-pipeline`

### T-040 Celery app
Needs: T-029 · Read: §7.4
Make: `apps/worker/celery_app.py` (settings from §7.4, queue `celery`), entrypoint `celery -A apps.worker.celery_app worker --pool=threads --concurrency=4`, Compose service `worker` (waits for postgres, redis).
Verify: `make up && docker compose logs --tail 20 worker | grep -i 'ready'`

### T-041 Pharmacy simulator
Needs: T-040 · Read: §7.4 step 2
Make: `apps/worker/pharmacy.py` (behaviours by `medications.simulate`), unit tests with a fake clock/sleep.
Verify: `make test-unit ARGS=tests/unit/test_pharmacy.py`

### T-042 Worker task
Needs: T-041, T-023 · Read: §7.1, §7.4
Make: `apps/worker/tasks.py` `process_prescription(job_id)` exactly per §7.4 (claim, work, success txn, failure txn, backoff function in `shared/jobs/backoff.py`), `tests/integration/test_worker_task.py` (call the function directly against real PostgreSQL).
Tests: normal → `completed` and exactly 1 fulfillment; `SYN-MED-TRANSIENT` → `retrying` twice then `completed`; `SYN-MED-POISON` → `failed` after `max_attempts` with `last_error` set; calling the task twice for the same job → 1 fulfillment, second call is a skipped no-op; backoff delays always within `[0, min(cap, base·2^(n-1))]` (unit test, 1000 samples); every transition writes a legal `audit_events` row.
Verify: `make test-unit ARGS=tests/unit/test_backoff.py && make test-integration ARGS=tests/integration/test_worker_task.py`
**Negative check:** remove the `state='queued'` condition from the claim and confirm the duplicate-delivery test fails.

### T-043 Dispatcher
Needs: T-042 · Read: §7.3
Make: `apps/dispatcher/main.py` (loop, injectable `publish` callable and clock), heartbeat writes, Compose service `dispatcher`, tests.
Tests (real PostgreSQL, fake `publish`): `pending_dispatch` → `queued`; publish raising → job stays `pending_dispatch` and loop continues with backoff; `retrying` job not published before `next_attempt_at`; expired `queued` lease → republished; expired `processing` lease → `retrying`, or `failed` at `max_attempts`; two dispatcher instances never publish the same job twice in one pass (`SKIP LOCKED`).
Verify: `make test-integration ARGS=tests/integration/test_dispatcher.py`

### T-044 End-to-end pipeline in Compose
Needs: T-043 · Read: §7
Make: `tests/reliability/test_pipeline_e2e.py` (marker `reliability`): submit 10 prescriptions via the API against the running stack and wait (max 30 s) until all `completed`.
Verify: `make up && make test-reliability ARGS=tests/reliability/test_pipeline_e2e.py`

### T-045 Operator endpoints
Needs: T-043 · Read: §5.2, §7.1
Make: `GET /ops/jobs`, `POST /ops/jobs/{id}/requeue` (only from `failed`; resets attempts; writes `audit_events` with actor), `GET /ops/audit`, `scripts/requeue_failed.sh <job_id>`, tests for role restriction and state restriction.
Verify: `make test-integration ARGS=tests/integration/test_ops_jobs.py`

### T-046 Reliability tests: restart and replay
Needs: T-044, T-045 · Read: §7, §11 (S3, S4)
Make: `tests/reliability/test_worker_resilience.py` with scripted `docker compose` actions via `subprocess` (timeouts on every call):
1. stop worker → submit 5 → all `queued` or `pending_dispatch`, none lost → start worker → all `completed`.
2. `SYN-MED-SLOW` job: kill the worker mid-task (`docker compose kill worker`), restart → job ends `completed` exactly once (lease expiry path).
3. stop redis → submit 5 → API returns 202 and `/readyz` stays 200 → start redis → all `completed`, 5 fulfillments.
4. `SYN-MED-POISON` → ends `failed`, visible via `/ops/jobs?state=failed`, not retried beyond `max_attempts`; requeue works.
Also write `docs/retry-policy.md` (table: job type, attempts, backoff, timeouts, lease, terminal behaviour).
Verify: `make test-reliability ARGS=tests/reliability/test_worker_resilience.py`

### T-049 Phase 2 gate
Needs: T-046 · Read: §16.2
Do: `make verify`; confirm acceptance: stopping a worker loses no accepted job; restarting resumes; replays don't duplicate; permanent failures become visible and stop. Update README status table. Open the phase pull request (`AGENTS.md` §3a) and STOP until the human merges it and tags `phase-2`.
Verify: `make verify && make test-reliability`

---

# PHASE 3 — Observability
Branch: `phase-3-observability`

### T-050 Metrics core
Needs: T-049 · Read: §9.2
Make: `shared/metrics.py` (registry, metric definitions with the exact names/labels from §9.2, HTTP middleware using route **templates**), tests.
Do: Test that requesting 50 different appointment ids produces exactly 1 `route` label value; unknown paths produce `unmatched`.
Verify: `make test-unit ARGS=tests/unit/test_metrics.py`

### T-051 Instrument api and records
Needs: T-050 · Read: §9.2, §5.5
Make: `/metrics` on `api` and `records`, `app_info`, `db_pool_checked_out` and `db_pool_timeouts_total` hooks, `record_access_total`, `dependency_calls_total` / duration around the records client, `http_requests_in_flight`.
Verify: `make up && curl -s localhost:8000/metrics | grep -E 'http_requests_total|app_info|db_pool' | head` and `make test-integration ARGS=tests/integration/test_metrics_endpoint.py`

### T-052 Instrument dispatcher and worker
Needs: T-050, T-043 · Read: §7.3, §9.2
Make: metrics HTTP server (`/metrics`, `/healthz`) on 9102 (dispatcher) and 9101 (worker, started on Celery `worker_ready`), gauges for job states, oldest pending age, `redis_queue_depth` (`LLEN celery`, 0.5 s timeout), `dependency_up`, heartbeat metric and DB heartbeat rows, `worker_jobs_processed_total`, `job_transitions_total`.
Verify: `make up && curl -s localhost:9102/metrics | grep -E 'prescription_jobs|dependency_up' | head && curl -s localhost:9101/metrics | grep worker_heartbeat`

### T-053 Tracing
Needs: T-051 · Read: §9.5
Make: `shared/telemetry.py` (SDK setup, OTLP HTTP exporter to `OTLP_ENDPOINT`, FastAPI/httpx/SQLAlchemy instrumentation; no-op if endpoint unset), submit stores `traceparent`, worker extracts it, tests with an in-memory exporter asserting that the API request span and `process_prescription` span share one `trace_id`, and that `correlation_id` is a span attribute.
Verify: `make test-integration ARGS=tests/integration/test_tracing.py`

### T-054 Observability stack in Compose
Needs: T-051, T-052 · Read: §3.5, §9.3
Make: profile `obs`: `prometheus` (config with scrape jobs and 5 s intervals), `alertmanager` (config per §9.3), `alert-sink` (tiny FastAPI app: `POST /alerts` stores payload with receive timestamp, `GET /alerts`, `DELETE /alerts` for tests), `jaeger` all-in-one, `grafana` (provisioned datasources). `make up-obs`.
Verify: `make up-obs && curl -s localhost:9090/api/v1/targets | jq '[.data.activeTargets[] | {job: .labels.job, health}]'` (all `up`) and `curl -s localhost:9094/alerts`

### T-055 Recording rules and alert rules
Needs: T-054 · Read: §9.3
Make: `observability/prometheus/rules/sli.yml`, `alerts.yml` (all 10 alerts of §9.3 with annotations including `runbook` paths such as `docs/runbooks/01-appointment-latency-or-errors.md`), `observability/prometheus/tests/*.yml` (promtool unit tests: healthy → no alert; 100 % 5xx with traffic → `AppointmentApiFastBurn` fires; 100 % 5xx with ~0 traffic → does not fire; breaker open → `RecordsBreakerOpen`; backlog age → `PrescriptionBacklog`).
Verify: `docker run --rm -v "$PWD/observability/prometheus:/p" --entrypoint promtool <pinned prom image> check rules /p/rules/*.yml` and the same with `test rules /p/tests/*.yml` (wrap in `make promtool`, include it in `make verify`)
**Negative check:** change the threshold of one alert so a test must fail, confirm `promtool test rules` fails, restore.

### T-056 Dashboards
Needs: T-055 · Read: §9.4
Make: `observability/grafana/generate_dashboards.py` (plain Python building dashboard JSON with helper functions), provisioning config, `scripts/check_dashboards.py`.
Do: Generate the 5 dashboards. `check_dashboards.py` runs each panel query against live Prometheus and fails on any error.
Verify: `make up-obs && python scripts/check_dashboards.py` (exit 0)

### T-057 Load profiles
Needs: T-054 · Read: §12.2
Make: `scripts/k6/baseline.js`, `scripts/k6/spike.js`, `scripts/env_info.sh`, `make load-baseline` / `make load-spike` writing summaries to `evidence/<date>/load-*/`. Run k6 via its pinned Docker image on the Compose network.
Verify: `make up-obs && make load-baseline && ls evidence/*/load-baseline*/` and show the k6 threshold line (do **not** copy numbers into docs by hand).

### T-058 Alert → trace → logs walkthrough
Needs: T-053, T-056 · Read: §9.1, §9.5
Make: `scripts/trace_logs.sh <correlation_id>` (docker logs + jq filter), `docs/runbooks/observability-walkthrough.md` (steps: alert → dashboard → find a correlation id in a response header → Jaeger trace → matching logs), test `tests/reliability/test_correlation.py` asserting one request's correlation id appears in the response header, the API log, the records log and (for a prescription) the worker log.
Verify: `make test-reliability ARGS=tests/reliability/test_correlation.py`

### T-059 Phase 3 gate
Needs: T-055, T-056, T-057, T-058 · Read: §16.2
Do: Prove one alert end to end with a real controlled fault: run `make up-obs`, then `docker compose stop worker`, wait up to 60 s, and confirm `WorkerDown` appears at `localhost:9094/alerts`; then `docker compose start worker` and confirm it resolves. (Full fault injection comes in Phase 4.) Update README. Open the phase pull request (`AGENTS.md` §3a) and STOP until the human merges it and tags `phase-3`.
Verify: `make verify && curl -s localhost:9094/alerts | jq 'length'`

---

# PHASE 4 — Resilience patterns and controlled failure lab
Branch: `phase-4-failure-lab`

### T-060 Circuit breaker
Needs: T-059 · Read: §8.2
Make: `shared/resilience/breaker.py`, `tests/unit/test_breaker.py` (fake clock).
Tests: stays closed below 6 calls; trips at ≥ 6 calls and ≥ 50 % failures; rejects while open; goes half-open after 15 s; a single probe; success closes and clears the window; failure reopens; 4xx outcomes don't count; thread-safety test with 50 threads.
Verify: `make test-unit ARGS=tests/unit/test_breaker.py`
**Negative check:** make the breaker count 4xx as failures and confirm the 4xx test fails.

### T-061 Retry and bulkhead
Needs: T-059 · Read: §8.1, §8.3
Make: `shared/resilience/retry.py` (tenacity, full-jitter, only for GET, only on the listed errors, overall deadline), `shared/resilience/bulkhead.py`, unit tests (POST is never retried; 4xx never retried; attempts ≤ 3; deadline respected; bulkhead rejects the 9th concurrent caller immediately).
Verify: `make test-unit ARGS="tests/unit/test_retry.py tests/unit/test_bulkhead.py"`

### T-062 Resilient records client
Needs: T-060, T-061, T-051 · Read: §8
Make: rework `apps/api/records_client.py` to the call order in §8.3, metrics (`dependency_calls_total`, durations, breaker state, bulkhead gauge), degraded mapping (503 `RECORDS_UNAVAILABLE`, `Retry-After`, `X-Degraded: patient-records`, audit row `unavailable`), integration tests against a fake records server that can be slow / hang / return 500 / recover.
Verify: `make test-integration ARGS=tests/integration/test_resilient_records_client.py` (asserts: slow server → breaker opens and later calls return in < 50 ms; recovery after 15 s + probe; 30 concurrent calls to a hanging server never exceed 8 in flight; appointments endpoint latency unaffected during the hang)

### T-063 Ops status aggregator and Operations view
Needs: T-062, T-052, T-045 · Read: §5.6
Make: probe thread (records `/healthz`, Redis PING, every 5 s, 0.5 s timeouts) and `GET /ops/status` per the derivation rules; frontend Operations view (workflow cards with status colour + reason, queue counts, failed-jobs table with requeue button, recent audit list, "faults active" banner); tests (backend derivation table-driven; frontend renders each status).
Verify: `make test-integration ARGS=tests/integration/test_ops_status.py && cd apps/web && npm test -- --run`

### T-064 Fault injection
Needs: T-062 · Read: §11.0
Make: `shared/faults.py` (middleware + router, token check, `route_prefix`, exempt paths, `fault_injection_active` gauge), mounted in `api` and `records` only under the gating rule, `scripts/fault.sh` (`api|records <latency|errors|hang|reset>` and `redis|worker stop|start`), tests.
Do: Test that with `APP_ENV=prod` the `/_faults` routes return 404 even if `FAULTS_ENABLED=true`, and that a wrong token returns 403.
Verify: `make test-integration ARGS=tests/integration/test_faults.py`

### T-065 Canary and prober
Needs: T-063 · Read: §11.0
Make: `scripts/canary.py` (one synthetic end-to-end check per workflow: appointments = list + book + cancel; records = read; prescriptions = submit then poll until `completed`; returns JSON with per-workflow pass/fail and durations), `scripts/prober.py` (hits one workflow every 200 ms for a duration and writes counts of good/total).
Verify: `make up-obs && python scripts/canary.py | jq .`

### T-066 Integrity checks
Needs: T-065 · Read: §11.0 (`integrity.py`)
Make: `scripts/integrity.py` + `make integrity`. Implement each check as a pure SQL query function. Tests run the queries against a scratch schema in `mc_test` containing copies of the tables WITHOUT constraints, with hand-inserted violating rows (double-booked slot, two fulfillments for one prescription, prescription without a job, illegal transition in `audit_events`, record-read correlation id without audit row), and assert each violation is detected. A clean run on the real seeded schema returns all checks passed.
Verify: `make test-integration ARGS=tests/integration/test_integrity.py && make integrity`

### T-067 Drill harness
Needs: T-064, T-065, T-066, T-057 · Read: §11.0, §12
Make: `scripts/drill.py` (steps 1–10 of §11.0), `scripts/scenarios/` (one small module per scenario defining inject, remove, expected alert, assertions, recovery check, unrelated workflow, durations), Grafana annotations helper, `make drill S=<id>`, `result.json` schema validator `scripts/validate_result.py`.
Do: Implement scenario `records-latency` (S1) end to end first, as the reference; other scenarios copy its structure.
Verify: `make up-obs && make drill S=records-latency && python scripts/validate_result.py evidence/*/records-latency/run-1/result.json`

### T-068 Report generator
Needs: T-067 · Read: §12
Make: `scripts/make_report.py` (reads `evidence/`; writes the generated README block, `docs/incident-reports/<scenario>.generated.md` with the timeline and tables, SLO status table with `NOT YET MEASURED|MET|MISSED`), `scripts/check_claims.py` (fails if README/docs contain latency/percent/duration numbers outside generated blocks, except an allow-list of the SLO *targets*), `make report`.
Verify: `make report && git diff --stat && python scripts/check_claims.py`

### T-070 Scenario S1: records latency
Needs: T-068 · Read: §11 table row S1
Do: Run `make drill S=records-latency` 3 times. Write `docs/incident-reports/records-latency.md` from the template; narrative only (numbers come from the generated file, referenced by link). Write runbook `docs/runbooks/02-patient-record-dependency-unavailable.md` using exact commands you executed.
Verify: `ls evidence/*/records-latency/ | head && python scripts/validate_result.py evidence/*/records-latency/run-*/result.json && make report`

### T-071 Scenario S3: Redis unavailable
Needs: T-068 · Read: §11 S3
Do: Implement the scenario module; run 3 times; incident report; runbook `06-redis-unavailable.md`.
Verify: `make drill S=redis-down` exits 0 and `python scripts/validate_result.py evidence/*/redis-down/run-*/result.json`

### T-072 Scenario S4: worker stop
Needs: T-068 · Read: §11 S4
Do: Implement; run 3 times; record backlog growth and drain rate from Prometheus range queries into `result.json`; incident report; runbooks `03-prescription-queue-backlog.md` and `04-worker-repeatedly-failing-jobs.md`.
Verify: `make drill S=worker-stop` exits 0 and `python scripts/validate_result.py evidence/*/worker-stop/run-*/result.json`

### T-073 Scenario S6: bad release (fault-flag version)
Needs: T-068 · Read: §11 S6
Do: Implement via API error injection on appointment routes; run 3 times; incident report with generated timeline; runbook `01-appointment-latency-or-errors.md` and `07-failed-deployment-or-migration.md`.
Verify: `make drill S=bad-release` exits 0 and the generated report contains the timeline

### T-074 Scenario S7: records hang with concurrent load
Needs: T-068 · Read: §11 S7
Do: Implement (30 concurrent record reads via a small Python thread pool or k6 scenario); assert appointment p95 from the prober stays under the SLO-2 target during the fault; 3 runs; incident report.
Verify: `make drill S=records-hang` exits 0

### T-075 Scenario S2: records intermittent errors
Needs: T-068 · Read: §11 S2
Do: Implement; assert call amplification ≤ 3× (records requests received ÷ gateway record reads); 3 runs; incident report.
Verify: `make drill S=records-errors` exits 0

### T-076 Scenario S5: PostgreSQL connections constrained
Needs: T-068 · Read: §11 S5
Make: `scripts/faults/pg_connections.sh` (holds N connections using `pg_sleep` sessions, then releases; `CONNECTION LIMIT` change and restore). **DESTRUCTIVE only to the local dev database role limit; always restores to `-1` in a `trap`.**
Do: Implement; assert 503 `DEPENDENCY_UNAVAILABLE` arrives in ≤ 3 s, `/healthz` 200, `/readyz` 503; 3 runs; incident report; runbook `05-postgres-unavailable-or-pool-exhausted.md`.
Verify: `make drill S=pg-constrained` exits 0 and `psql` shows `rolconnlimit = -1` afterwards

### T-079 Phase 4 gate
Needs: T-070, T-071, T-072 (T-073..T-076 should be done, may be deferred) · Read: §16.2
Do: Every finished scenario has a script, 3 evidence runs, a generated timeline and a written incident report; faults reset to known-good; unrelated-workflow evidence present. At least 3 incident reports exist. `make report` clean. Open the phase pull request (`AGENTS.md` §3a) and STOP until the human merges it and tags `phase-4`.
Verify: `make verify && make report && git diff --exit-code`

---

# PHASE 5 — Recovery and resilience validation
Branch: `phase-5-recovery`

### T-080 Backup
Needs: T-079 · Read: §13
Make: `scripts/backup.sh` (`make backup`; `pg_dump -Fc` via `docker compose exec -T`, timestamped file + `.sha256`, keep newest 5), `scripts/backup_loop.sh`.
Verify: `make backup && ls -l backups | tail -3 && sha256sum -c backups/*.sha256 | tail -2`

### T-081 Restore into a clean environment
Needs: T-080 · Read: §13
Make: `scripts/restore.sh` (Compose project `mcrestore`, new volume, loads the newest dump, `YES=1` required, prints what it creates and deletes), `make restore-drill`.
Verify: `make restore-drill YES=1 | tail -20`

### T-082 Restore verification
Needs: T-081 · Read: §13 (`verify_restore.py`)
Make: `scripts/verify_restore.py` (checks listed in §13) plus tests that a deliberately truncated restore (missing table or constraint in a scratch DB) is detected.
Verify: `make restore-drill YES=1 && python scripts/verify_restore.py --project mcrestore` (exit 0)

### T-083 Disaster-recovery drill
Needs: T-082 · Read: §13 (DR drill)
Make: `scripts/dr_drill.py` (`make dr-drill YES=1`): starts `rpo_probe` writer and `backup_loop 30`, records the last acknowledged seq, destroys the primary database container and volume, restores, verifies, canary, computes RTO and RPO, writes `evidence/<date>/dr/run-<n>/result.json`. Run 3 times. Write `docs/recovery-drills/dr-drill.md` (narrative + links to generated tables).
Verify: `make dr-drill YES=1 && python scripts/validate_result.py --kind dr evidence/*/dr/run-*/result.json`

### T-084 Runbooks complete
Needs: T-083, T-079 · Read: §12.3, §9.3
Make: the 8 runbooks from the plan's list (numbered `01`–`08`, filenames used in alert annotations), in the §12.3 format; runbook 08 is "Restore from backup and verify". Every command was actually executed once; mark destructive ones. `scripts/check_runbooks.py` verifies headings and that every alert's `runbook` annotation points to an existing file.
Verify: `python scripts/check_runbooks.py`

### T-089 Phase 5 gate
Needs: T-084 · Read: §16.2
Do: Clean-environment restore reproduced from docs only; restore success depends on integrity checks passing; RTO/RPO reported by the generator, not typed. README status table. Open the phase pull request (`AGENTS.md` §3a) and STOP until the human merges it and tags `phase-5`.
Verify: `make verify && make report && git diff --exit-code`

---

# PHASE 6 — CI/CD and release safety
Branch: `phase-6-cicd`

### T-090 CI workflow
Needs: T-089 · Read: §14.1
Make: `.github/workflows/ci.yml` with the 10 jobs of §14.1 (job names clear and stable), artifact uploads, caching of pip/npm. Look up the current major version of each GitHub Action; if you cannot, record that in `docs/decision-requests.md` and use the version the human specifies.
Verify: `python -c "import yaml; d=yaml.safe_load(open('.github/workflows/ci.yml')); print(len(d['jobs']), 'jobs')"` (expect 10). Locally, run each job's commands once by hand. Do NOT claim CI is green: CI has only run when the human reports a workflow run. Write `CI not yet run on GitHub` in PROGRESS.md until then.

### T-091 Security and supply chain
Needs: T-090 · Read: §14.1 (job 9), §14.2
Make: `.github/dependabot.yml`, gitleaks job config, pip-audit/npm-audit/Trivy steps, `docs/security-notes.md` (what is covered, what is not; no compliance claims).
Verify: `pip-audit -r requirements.lock | tail -5 && (cd apps/web && npm audit --audit-level=high | tail -5)`

### T-092 Release simulation
Needs: T-073, T-091 · Read: §14.3
Make: `compose.release.yaml`, `release-sim/nginx.conf.template` with weights from env, `release-sim/set_weights.sh`, defect switch (`SIMULATED_DEFECT`, honoured only under `APP_ENV=release-sim`, unit test proves `prod` ignores it), Prometheus scrape of both versions with a `version` label, `scripts/release_gate.py`, `docs/release-safety.md`.
Do: Run a bad candidate 3 times (expect `rollback`) and a good candidate 3 times (expect `promote`); evidence in `evidence/<date>/release/`; incident-style report `docs/incident-reports/bad-release-canary.md` from generated output.
Verify: `python scripts/release_gate.py --self-test` (decision logic unit tests against recorded fixtures) and `make release-sim-bad` followed by `jq .decision evidence/*/release/run-*/decision.json`

### H-002 Prove the pipeline fails on a failing test (HUMAN)
Human creates a branch with one intentionally failing test, pushes it, records the red workflow run URL in `docs/ci-evidence.md`, then deletes the branch. Then add the CI jobs as required status checks in the `main` branch protection. Builder: stop here and ask the human.

### T-099 Phase 6 gate
Needs: T-092, H-002 · Read: §16.2
Do: Migrations repeatable and tested; release decisions backed by signals; rollback documented and exercised. Update README status table. Open the phase pull request (`AGENTS.md` §3a) and STOP until the human merges it and tags `phase-6`.
Verify: `make verify`

---

# PHASE 7 — Portfolio packaging
Branch: `phase-7-packaging`

### T-100 README and generated results
Needs: T-099 · Read: §16.1
Make: README per §16.1 with generated block markers; architecture diagram; limitations list; `make report` fills the results table.
Verify: `make report && python scripts/check_claims.py && git diff --exit-code`

### T-101 Case study
Needs: T-100 · Read: §1, §11, §12
Make: `docs/case-study.md` (≤ 2 pages: problem, approach, three incidents with links, lessons, what you would change). Numbers only by link to generated reports.
Verify: `python scripts/check_claims.py`

### T-102 One-command demo
Needs: T-100 · Read: §1
Make: `make demo`: `up-obs`, migrate, seed, 60 s baseline load, run drill `records-latency`, print where to look (Grafana URL, report path). `docs/demo-script.md` with a timed narration for a 5-minute recording following the 9 steps of the original story: normal flows → dashboards/SLOs → record fault → appointments still work → stop workers → restore → regression + alert + timeline → restore backup → results and limitations.
Verify: `make demo` exits 0 within 10 minutes on the human's machine

### H-003 Screenshots and recording (HUMAN)
Human captures dashboard and UI screenshots into `docs/img/` and records the demo video; adds links to README.

### T-103 Resume bullet generator
Needs: T-100 · Read: §16.3
Make: `scripts/resume_bullets.py` (`make resume-bullets`): fills the template only from `evidence/` JSON; prints `NOT YET MEASURED` for missing values.
Verify: `make resume-bullets`

### T-104 Evidence site (GitHub Pages)
Needs: T-100 · Read: §17, §12
Make: `scripts/build_site.py` (builds `site/` from the README generated block, `docs/incident-reports/*.md`, `docs/architecture.md`, `docs/case-study.md` using the `markdown` Python package, plain HTML + one CSS file, Mermaid loaded from a pinned jsdelivr version), `.github/workflows/pages.yml` (build on push to `main`, deploy with the official Pages actions; look up current action versions, do not guess). `site/` is generated, not committed.
Do: Numbers on the site come only from generated files. Include a banner "Local simulation results, not production outcomes". Add the site link at the top of the README.
Verify: `python scripts/build_site.py && test -f site/index.html && grep -c 'mermaid' site/index.html && python scripts/check_claims.py`

### T-105 Multi-arch images and publish workflow
Needs: T-100 · Read: §17, §14.2
Make: `observability/prometheus/Dockerfile`, `observability/alertmanager/Dockerfile`, `observability/grafana/Dockerfile` (pinned upstream image + `COPY` of config, rules, provisioning and generated dashboards), `observability/alert-sink/Dockerfile`, `.github/workflows/publish-images.yml` (trigger: tag `v*`; steps: buildx with QEMU, build the 6 images for `linux/amd64,linux/arm64`, Trivy scan fail on CRITICAL (ignore unfixed), push to GHCR using `GITHUB_TOKEN` with `packages: write` permission only, tags = version only; every Dockerfile sets the label `org.opencontainers.image.source=https://github.com/ShubhamShirsekar/mission-critical` so GitHub links each package to the repo), `make images` (local single-arch build, tags `ghcr.io/shubhamshirsekar/<name>:local`).
Verify: `make images && docker run --rm ghcr.io/shubhamshirsekar/mc-backend:local python -c "import apps.api.main" && docker run --rm --entrypoint promtool ghcr.io/shubhamshirsekar/mc-prometheus:local check config /etc/prometheus/prometheus.yml`
Note: the publish workflow can only be proven by a real tag push. Write `PUBLISH NOT YET RUN` in PROGRESS.md until the human reports a successful run.

### T-106 Self-contained demo bundle
Needs: T-105 · Read: §17
Make: `compose.demo.yaml` exactly per the §17 rules, `scripts/test_demo_bundle.sh` (copies ONLY `compose.demo.yaml` into a fresh `mktemp -d`, runs `MC_TAG=local docker compose -f compose.demo.yaml up -d --wait`, checks `curl -fs localhost:8080`, dev-login, list slots, book + cancel, `curl -fs localhost:9090/-/ready`, Grafana health, then `down -v`), `docs/quickstart.md`.
Do: The test must also assert no `build:` key and no `./` bind mount exists in `compose.demo.yaml`, and that every published port string starts with `127.0.0.1:`.
Verify: `bash scripts/test_demo_bundle.sh | tail -20`
**Negative check:** add a `./local-file` bind mount to the compose file and confirm the test fails.

### T-107 Dev container for Codespaces
Needs: T-100 · Read: §17
Make: `.devcontainer/devcontainer.json` (Docker-in-Docker feature, ports 8080, 3000, 9090, 16686 forwarded, post-create `make install`), README badge "Open in GitHub Codespaces" linking to the repo.
Verify: `python -c "import json; d=json.load(open('.devcontainer/devcontainer.json')); print(sorted(d))"` and `grep -c Codespaces README.md`
Note: real behaviour is proven only by H-005.

### H-005 Prove the portable paths (HUMAN)
Human: (1) on the `phase-7-packaging` branch (before its PR is merged) tag its latest commit and push the tag: `git checkout phase-7-packaging && git pull && git tag -a v1.0.0-rc1 -m "Release candidate 1" && git push origin v1.0.0-rc1`, then confirm the publish workflow run for that tag is green; (2) in GitHub → Packages, set each `mc-*` package to **Public** and link it to the repo; (3) enable Pages (Source: GitHub Actions) and open the site; (4) on a machine or fresh VM with only Docker, run `docker logout ghcr.io`, then the two quick-start commands from the README but with the release-candidate tag: `MC_TAG=v1.0.0-rc1 docker compose -f compose.demo.yaml up -d --wait`, and confirm the UI and Grafana load (the default tag `v1.0.0` does not exist until T-109); also try on an Apple Silicon Mac if available; (5) open a Codespace and run `make up && make seed && make smoke`. Record results in `docs/portability-evidence.md`. Builder: stop here and ask.

### T-109 Final audit
Needs: T-102, T-103, T-104, T-106, T-107, H-003, H-005 · Read: §16.2, §17
Do: Walk the Definition of Done line by line (add one line for each tier of §17 pointing at `docs/portability-evidence.md`); for each line write the command or file that proves it into `docs/final-audit.md`. Run a clean-clone test: clone the repo to `/tmp/mc-clean`, follow README Quick start only, run `make smoke`. Then run `scripts/test_demo_bundle.sh` once more. After the human has merged and pushed the tag `v1.0.0`, ask the human to confirm the publish workflow is green and to run the two README quick-start commands with the default tag; record it in `docs/portability-evidence.md`. Fix documentation gaps you find. Open the final pull request (`AGENTS.md` §3a). The human merges it and creates the tag `v1.0.0` on `main`.
Verify: `make verify`

### H-004 Human review
Human reviews README, case study and one incident report as a hiring manager would; optionally asks a stronger model to review each phase diff.
