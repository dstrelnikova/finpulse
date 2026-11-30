# Dashboard diagnostic profile

Measured locally on 2026-11-30 in the backend Docker container against a separate PostgreSQL 16 test container. Every run creates and removes its own schema. Synthetic subjects each emit feed, analysis and source-click events. No production data or LLM calls are involved.

Three overview calls per size, with Python `tracemalloc` enabled. Values below are median elapsed seconds and maximum traced Python allocations in MiB (not total process RSS). These are diagnostic measurements, not API latency targets or p95 estimates. Runs shared the local Docker host; some overlap occurred between the baseline and projected-column profiles, so timing differences require confirmation in an isolated benchmark.

| Events | Baseline seconds | Projected columns seconds | Baseline MiB | Projected columns MiB |
|---|---:|---:|---:|---:|
| 3,000 | 0.112 | 0.186 | 5.08 | 1.78 |
| 30,000 | 1.067 | 1.850 | 49.09 | 15.20 |
| 99,999 | 4.181 | 6.221 | 164.48 | 51.60 |

The change selects only name, timestamp and subject/session identifiers, avoiding unused properties JSON and full ORM instances. It reduces traced peak memory by about 69% at the largest fixture, but this profile does not show a speed improvement. The implementation still loads all events in the period and aggregates in Python; SQL aggregation/streaming remains the next scaling task. Do not claim the dashboard is load-tested for concurrent production traffic.

Reproduce using `FINPULSE_TEST_DATABASE_URL` pointing only to an isolated test database and `FINPULSE_RUN_PROFILE=1`, then run from `backend/`:

```bash
pytest tests/integration/test_analytics_postgres.py -k synthetic_profile -s
```

The profile asserts expected active users, activated users and all funnel stages for every sample. Normal test runs skip these three opt-in profile cases.
