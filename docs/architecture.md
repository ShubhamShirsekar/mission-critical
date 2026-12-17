# Architecture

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