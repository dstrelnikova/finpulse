# Repository audit and implementation plan — 24 November 2026

## Verified AS-IS

- FastAPI/SQLAlchemy/PostgreSQL backend with JWT refresh flow, roles/permissions, profile, chat history, public RSS news and MOEX adapter.
- GigaChat public-news integration with rules-based fallback; Ollama chat integration with timeout/concurrency settings.
- React/Vite/Tailwind frontend, public news detail, MOEX, profile, chat and admin user management.
- Docker Compose and CI definitions; backend unit/integration tests and frontend Vitest/Playwright scenarios exist.

## Partial / absent before this increment

- `create_all` rather than versioned migrations; local MVP rather than production deployment.
- No product event model, metrics pipeline, product dashboard, experiment assignment, research data or AI-evaluation runner.
- No completed discovery research, real traffic, revenue metrics, retention cohorts or experimental result.

## Risks and reuse

Reused FastAPI routers, SQLAlchemy metadata startup, existing RBAC and `RequirePermission`. Key risks are JWT in localStorage, lack of retention/deletion controls before a pilot, possible anonymous-ID reset, client event loss and raw SQLAlchemy schema evolution. No external model calls or production data changes were made.

## Sequenced plan

1. **Done:** product documentation; event schema; protected aggregate dashboard; deterministic assignment; offline synthetic case.
2. **Next:** add versioned migrations; conduct interviews/usability sessions and a consented external pilot.
3. **Then:** validate sample size and run a fixed-horizon experiment; implement manually reviewed AI evaluation; add server-side latency/error instrumentation.
4. **Later:** cohorts, notifications, monetisation hypotheses and production observability only after evidence supports them.

## Explicit non-goals

No payment system, data warehouse, full experiment builder, fake production metrics or mass paid LLM evaluation. These would add complexity without validating the core value hypothesis.
