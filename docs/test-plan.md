# Test Plan

## Testing Layers and Markers

The project uses five pytest markers to categorize tests:

| Marker | Description | When to use |
|---|---|---|
| `unit` | Unit tests (no external deps) | Test individual functions/modules without PostgreSQL/Redis |
| `integration` | Integration tests (PostgreSQL/Redis) | Test against real service containers |
| `reliability` | Full stack reliability tests | Test end-to-end stacks with all components |
| `reliability_ci` | Subset of reliability tests safe for CI | Superunit tests that don't require full drills |
| `recovery` | Disaster recovery and restore tests | Backup/restore and DR drill tests |

## Make Targets

| Make Target | Corresponding Markers | Description |
|---|---|---|
| `make test-unit` | `unit` | Run unit tests only |
| `make test-integration` | `integration` | Run integration tests with PostgreSQL/Redis |
| `make test-reliability` | `reliability` | Run full reliability tests (not yet implemented) |
| `make test` | `unit` + `integration` | Run unit + integration tests |
| `make verify` | All | lint + typecheck + unit + integration + migrate-check + promtool + web checks |

## Testing Strategy

### Unit Tests (no external deps)
- Test individual functions/modules in isolation
- Mock external dependencies
- Run fast (no database calls)
- Include negative checks for error conditions

### Integration Tests (PostgreSQL/Redis)
- Use real PostgreSQL and Redis service containers
- Test against `mc_test` database (never `mc`)
- Migrated once per session
- Include integration tests for: DB layer, API basics, appointments, prescriptions, records, metrics, tracing

### Reliability Tests (full stack)
- Run against full Compose stack (api, records, worker, dispatcher, postgres, redis)
- Include fault injection drills (scenarios S1-S7)
- Measure time-to-detect and time-to-recover
- Run 3 times; report median/min/max

### Recovery Tests
- Backup and restore drills
- Disaster recovery drills (DR drill)
- Verify integrity after restore

## Markers Definition

Defined in `pyproject.toml`:
```toml
[tool.pytest]
markers = [
    "unit: Unit tests (no external deps)",
    "integration: Integration tests (PostgreSQL/Redis)",
    "reliability: Full stack reliability tests",
    "reliability_ci: Subset of reliability tests safe for CI",
    "recovery: Disaster recovery and restore tests",
]
```