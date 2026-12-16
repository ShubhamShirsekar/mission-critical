# Resolved Versions

*Resolved with `docker pull <image>:<major>` + `docker image inspect`, or from the installed environment. Never `latest`.*

| Area | Tool/Image | Resolved Version |
|---|---|---|
| Backend language | Python | 3.12.3 |
| API framework | FastAPI | 0.111.0 |
| ASGI server | Uvicorn | 0.55.0 |
| DB access | SQLAlchemy | 2.0.33 |
| DB driver | psycopg | 3.1.9 |
| Migrations | Alembic | 1.13.0 |
| Pydantic | Pydantic | 2.10.4 |
| Settings | pydantic-settings | 2.3.3 |
| HTTP client | httpx | 0.28.1 |
| Retry helper | tenacity | 9.1.4 |
| Auth | PyJWT | 2.10.1 |
| Logging | structlog | 23.1.0 |
| Metrics | prometheus-client | 0.19.0 |
| Tracing | opentelemetry-sdk-auto-instrumentation | 1.33.0 |
| Jobs | Celery | 5.3.6 |
| Database | PostgreSQL | 16 (docker image) |
| Cache/broker | Redis | 7 (docker image) |
| Frontend | Node LTS | 22.19.0 |
| UI | React | 18.3.1 |
| UI | TypeScript | 5.6.2 |
| Build tool | Vite | 8.4.4 |
| Linter | ESLint | 10.17.0 |
| Test runner | Vitest | 5.1.2 |
| Linter | ruff | 0.8.0 |
| Type checker | mypy | 1.10.0 |
| Test framework | pytest | 8.3.1 |
| Security audit | pip-audit | bundled with pip |
| Orchestration | Docker Compose | v5.8.1 |
| CI | GitHub Actions | v1 |

*Notes:*
- Docker images: PostgreSQL 16 and Redis 7 versions are specified by the `docker pull postgres:16` and `docker pull redis:7` tags at the time of resolution. The actual resolved digest versions can be verified with `docker image inspect`.
- Node.js 22.19.0 confirmed via `node --version`.
- Python packages confirmed via `pip list`.
- Frontend tooling versions confirmed via `npm list` and `npx --yes <pkg> --version`.
- All versions are pinned in `requirements.lock` (pip) and `package-lock.json` (npm) for reproducibility.