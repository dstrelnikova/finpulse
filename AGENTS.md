# FinPulse — agent guide

## Scope and truthfulness

- FinPulse is a local full-stack MVP for reading and analysing Russian financial-market news. It is not investment advice.
- Do not describe the MVP as production-ready. Do not invent interviews, traffic, revenue, AI-evaluation results, experiment winners, or other product evidence.
- Preserve existing user changes. Inspect `git status` before editing; do not reset, checkout, clean, or delete files unless the user explicitly asks.
- Treat `docs/` as project evidence, but verify implementation claims in code and tests before repeating them.

## Architecture

- Frontend: React, TypeScript, Vite, Tailwind (`frontend/`). Keep presentation, route guards, API clients, and UI state separate.
- Backend: FastAPI and Pydantic transport layer (`presentation`), use cases/domain rules (`application`, `domain`), and SQLAlchemy, auth, RSS, MOEX and LLM adapters (`infrastructure`). Keep SQL in repositories and business rules out of route handlers.
- AI: GigaChat analyses public news; Ollama serves chat. External failures must retain explicit timeout/fallback behaviour; rules-based news analysis is the fallback.
- Infrastructure: Docker Compose, Nginx and GitHub Actions. The PostgreSQL schema uses `create_all`; there are no versioned migrations, so assess compatibility with existing volumes before changing models.

## Security and data handling

- Never read, print, commit, replace, or expose `.env` files or real secrets. Keep examples as placeholders only.
- Do not weaken Pydantic validation, JWT validation, RBAC, ownership checks, or external-service fallbacks.
- Do not place passwords, tokens, emails, chat text, free-form feedback, or other sensitive data in telemetry, logs, fixtures, or docs.
- Product telemetry must use the backend allowlist and bounded scalar properties. The aggregate dashboard requires `product_analytics:read`.
- Research pilot data is structured only: stable assignment, server-derived timing/scoring, and no stored answer text. Do not claim pilot results before real participants exist.
- Do not use destructive Git commands or alter remote GitHub state without explicit user authorisation.

## Testing strategy

Use the smallest layer that proves the change; E2E never replaces unit or integration coverage.

| Layer | What it proves |
|---|---|
| Backend unit | Pure rules, schemas, statistics, LLM/RSS fallback behaviour and boundary cases. |
| Backend integration | API contracts, validation, 401/403/404 paths, RBAC, ownership and repositories/adapters through fakes or mocks. |
| Frontend unit/integration | Components, forms, route guards, loading/error states and API-client behaviour. |
| Playwright E2E | Critical browser flows with mocked API contracts. |

### Required regression coverage

- Auth: register, login, refresh rotation, logout.
- Permissions: user/pro/admin access and denial without the required permission.
- News: public feed/detail, filters and RSS/MOEX/LLM fallback states.
- Chat: success, model unavailable, history persistence and user isolation.
- Analytics: event allowlist, PII rejection, idempotency, timestamp bounds and dashboard RBAC.
- Research: stable A/B assignment, completion ownership, server-side scoring and no answer-text persistence.
- Compose: health/readiness and `docker compose config --quiet`.

Every bug fix needs a regression test. API changes need a happy path, validation failure, and applicable 401, 403 and 404 coverage. Security-sensitive changes need negative tests that assert the protected outcome, not only a status code.

For a significant feature, update `docs/requirements.md`, `docs/test-cases.md`, and `docs/traceability-matrix.md`. Never record a test result, coverage level, or GitHub Actions result that was not actually observed. Report unavailable Playwright browsers or other environment failures separately from product failures.

## Verification commands

Run checks proportionally to affected layers. From the repository root:

```bash
docker compose exec -T backend flake8 app tests
docker compose exec -T backend pytest
docker compose config --quiet
git diff --check
```

For frontend changes:

```bash
cd frontend && npm run check
cd frontend && npm run build
cd frontend && npm run test:e2e
```

Run E2E only when the Playwright browser is available; distinguish missing-browser setup from application failures. CI is defined in `.github/workflows/ci.yml`; only say it passed after checking the specific GitHub Actions run.

## Working workflow

1. Read relevant code, tests, and documents before editing; make minimal, compatible changes.
2. Extend focused tests when changing APIs, RBAC, analytics, fallbacks, routes, or user flows.
3. Update documentation when API contracts, architecture, product status, limitations, or traceability change.
4. Before committing, inspect the staged diff, run `git diff --check`, exclude secrets and generated artefacts (`output/`, `tmp/`, caches), and report what was actually verified.
