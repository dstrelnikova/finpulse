# Тестовые сценарии и фактический прогон

Дата прогона: **2026-08-24**. Среда: macOS + Docker Desktop. Backend, frontend и Compose-сценарии реально выполнены. PASS ставится только автоматизированной, статической или явно указанной live-проверке.

## TC-01 — Получение публичной ленты (positive, integration)

**Related requirement:** FR-01
**Related acceptance criterion:** AC-01
**Preconditions:** TestClient с fake public feed.
**Steps:** 1. Вызвать `/public/news?limit=10`. 2. Проверить status и schema.
**Expected result:** HTTP 200; массив не длиннее limit.
**Actual result:** PASS в полном backend suite; реализован `test_public_news_endpoints`.
**Status:** PASS

## TC-02 — Новость отсутствует (negative, integration)

**Related requirement:** FR-02
**Related acceptance criterion:** AC-02
**Preconditions:** ID 404 отсутствует.
**Steps:** 1. GET `/public/news/404`.
**Expected result:** HTTP 404.
**Actual result:** PASS в полном backend suite; покрыт `test_public_news_endpoints`.
**Status:** PASS

## TC-03 — Верхняя граница MOEX limit (boundary, integration)

**Related requirement:** FR-03
**Related acceptance criterion:** AC-03
**Preconditions:** Fake MOEX service.
**Steps:** 1. GET с `limit=999`. 2. Проверить фактический limit и число items.
**Expected result:** HTTP 200; limit зажат до 20.
**Actual result:** PASS в полном backend suite; покрыт `test_public_moex_limit_is_clamped`.
**Status:** PASS

## TC-04 — MOEX недоступен (negative, unit)

**Related requirement:** FR-03, NFR-03
**Related acceptance criterion:** AC-03
**Preconditions:** HTTP-клиент MOEX выбрасывает ошибку.
**Steps:** 1. Запросить котировки. 2. Проверить fallback contract.
**Expected result:** `fallback=true`, тикеры есть, цены null.
**Actual result:** PASS в полном backend suite; сценарий реализован в `test_moex_service.py`.
**Status:** PASS

## TC-05 — Регистрация, вход, `/me`, logout (positive, integration)

**Related requirement:** FR-04, FR-05, FR-06, FR-07
**Related acceptance criterion:** AC-04, AC-06, AC-07
**Preconditions:** Свободный email, fake repository.
**Steps:** 1. Register. 2. Login. 3. GET `/me`. 4. Выполнить refresh и повторить старый token. 5. Logout.
**Expected result:** Успешные основные ответы; старый token после rotation и сохранённый token после logout отклоняются.
**Actual result:** PASS в полном backend suite; после добавления уникального `jti` rotation/replay покрыты отдельным integration test.
**Status:** PASS

## TC-06 — Дублирующий email (negative, integration)

**Related requirement:** FR-04, NFR-04
**Related acceptance criterion:** AC-05
**Preconditions:** Email уже зарегистрирован.
**Steps:** 1. Повторить регистрацию.
**Expected result:** HTTP 400; второй пользователь не создан.
**Actual result:** PASS в полном backend suite; покрыт `test_register_duplicate_email_returns_400`.
**Status:** PASS

## TC-07 — Граница длины chat message (boundary, API)

**Related requirement:** FR-09, NFR-02
**Related acceptance criterion:** AC-10, AC-11
**Preconditions:** Валидный JWT/permission.
**Steps:** 1. Отправить `""`. 2. Отправить 4000 символов. 3. Отправить 4001 символ.
**Expected result:** 422, успешная передача 4000 символов при доступном обработчике, 422.
**Actual result:** PASS: integration tests отклонили 0/4001 символ и приняли 4000 символов; live API также вернул 422 для пустого и 4001-символьного ввода.
**Status:** PASS

## TC-08 — Недоступный Ollama (negative, integration)

**Related requirement:** FR-09
**Related acceptance criterion:** AC-11
**Preconditions:** Ollama URL недоступен.
**Steps:** 1. POST `/chat/send`.
**Expected result:** HTTP 503 `CHAT_MODEL_UNAVAILABLE`.
**Actual result:** PASS в integration test с dependency override: HTTP 503 и `CHAT_MODEL_UNAVAILABLE`.
**Status:** PASS

## TC-09 — Нормализация тикеров (positive/boundary, API)

**Related requirement:** FR-08
**Related acceptance criterion:** AC-08
**Preconditions:** Валидный JWT и permission.
**Steps:** 1. PATCH с `sber`, ` SBER `. 2. GET profile.
**Expected result:** В БД и ответе один `SBER`.
**Actual result:** PASS в live Compose: `sber` и ` SBER ` сохранены как единственный `SBER`.
**Status:** PASS

## TC-10 — Неизвестный сектор (negative, API)

**Related requirement:** FR-08, NFR-02
**Related acceptance criterion:** AC-09
**Preconditions:** Сохранён исходный профиль.
**Steps:** 1. PATCH с неизвестным сектором. 2. Повторно прочитать профиль.
**Expected result:** HTTP 422; данные не изменены.
**Actual result:** PASS в live Compose: неизвестный сектор отклонён HTTP 422 до обновления профиля.
**Status:** PASS

## TC-11 — Запрет admin endpoint (negative, integration)

**Related requirement:** FR-12
**Related acceptance criterion:** AC-12
**Preconditions:** JWT обычного пользователя.
**Steps:** 1. GET `/admin/users`.
**Expected result:** HTTP 403.
**Actual result:** PASS в полном backend suite; покрыт `test_admin_users_list_forbidden_without_permission`.
**Status:** PASS

## TC-12 — Неизвестная роль (negative, integration)

**Related requirement:** FR-13
**Related acceptance criterion:** AC-12
**Preconditions:** JWT администратора.
**Steps:** 1. PUT roles с `superadmin`.
**Expected result:** HTTP 400; роли не заменены.
**Actual result:** PASS в полном backend suite; integration test проверяет HTTP 400 и неизменность исходных ролей.
**Status:** PASS

## TC-13 — Docker Compose configuration (integration/static)

**Related requirement:** NFR-06
**Related acceptance criterion:** —
**Preconditions:** Docker CLI.
**Steps:** 1. `docker compose config --quiet`. 2. Повторить с production override.
**Expected result:** Обе конфигурации валидны.
**Actual result:** Обе команды завершились с exit code 0; dev-контур собран и четыре сервиса вышли в healthy.
**Status:** PASS

## TC-14 — CI workflow contract (static)

**Related requirement:** NFR-05
**Related acceptance criterion:** —
**Preconditions:** `.github/workflows/ci.yml` существует.
**Steps:** 1. Проверить triggers. 2. Проверить backend/frontend/e2e jobs. 3. Убедиться, что secrets не захардкожены. 4. Проверить lint и dependency audit commands.
**Expected result:** push/PR запускают backend lint/tests/audit, frontend typecheck/tests/build и Playwright e2e; production secrets отсутствуют.
**Actual result:** YAML валиден; локально выполнены backend lint/tests, frontend typecheck/tests/build, `npm audit` и Playwright e2e в изолированном Chromium container. Реальный GitHub Actions run ещё не выполнялся.
**Status:** PASS

## TC-15 — Персональная лента без GigaChat (integration/unit)

**Related requirement:** FR-14, NFR-03
**Related acceptance criterion:** AC-13
**Preconditions:** Пользователь с профилем; GigaChat отключён; RSS fake содержит материал.
**Steps:** 1. Получить персональную ленту. 2. Проверить rules payload и отсутствие ошибки внешнего AI.
**Expected result:** Возвращён валидный news block, анализ построен rules engine и может быть сохранён в cache/news.
**Actual result:** PASS в полном backend suite; соответствующие ветви покрываются `test_personal_news_rss.py` и unit tests аналитики.
**Status:** PASS

## TC-16 — Сохранение обмена и чтение истории (integration)

**Related requirement:** FR-10, FR-11
**Related acceptance criterion:** AC-10
**Preconditions:** Валидный JWT/permissions; доступные chat repositories и успешный ответ модели.
**Steps:** 1. Отправить корректное сообщение. 2. Вызвать `GET /chat/history`. 3. Проверить принадлежность и порядок user/FinPulse сообщений.
**Expected result:** В default chat текущего пользователя сохранены вопрос и ответ; история не содержит сообщений другого пользователя.
**Actual result:** PASS: integration test отправляет сообщение через `ChatWithLLM`, читает историю и отдельно подтверждает пустую историю другого пользователя.
**Status:** PASS

## TC-17 — Telemetry property allowlist (negative, integration)

**Related requirement:** FR-16, NFR-02
**Preconditions:** Валидный event payload с допустимым именем и временем.
**Steps:** Отправить `POST /analytics/events` с неразрешённым ключом `auth_token` в `properties`.
**Expected result:** HTTP 422 до вызова repository; значение не сохраняется.
**Actual result:** PASS: `test_analytics_event_rejects_unallowlisted_or_sensitive_properties` выполнен 2026-11-30 в backend container.
**Status:** PASS

## TC-18 — Consent, withdrawal and 90-day research retention (integration, PostgreSQL)

**Related requirement:** FR-18, FR-19
**Preconditions:** Изолированная PostgreSQL schema; pseudonymous participant и deletion token, выданный только после явного consent.
**Steps:** 1. Начать research без consent. 2. Дать consent, создать session и research event. 3. Попытаться withdrawal с неверным token. 4. Withdraw с верным token. 5. Отправить late event. 6. Проверить повторный consent. 7. Выполнить concurrent event/withdrawal. 8. Добавить записи старше 90 дней и выполнить retention purge.
**Expected result:** Без consent и после withdrawal research requests не сохраняются; неверный token не удаляет данные; верный token удаляет только данные своего участника и оставляет `withdrawn` gate; новое участие требует нового явного consent; withdrawal сериализуется с конкурентной записью; cleanup удаляет записи на/после 90-дневной границы, не удаляет основные `users` данные. Физическая очистка ежедневная, обычно в следующие 24 часа при работающем приложении, и запускается при startup после простоя.
**Actual result:** PASS: PostgreSQL tests `test_withdrawal_requires_secret_deletes_research_rows_and_blocks_late_events`, `test_explicit_reconsent_is_required_before_a_new_research_session`, `test_withdrawal_wins_against_a_concurrent_research_event` и `test_retention_purge_removes_only_expired_research_data` выполнены 2026-11-30 against temporary schemas.
**Status:** PASS

## TC-19 — Запрет удаления research-данных другого участника (negative, PostgreSQL)

**Related requirement:** FR-16, FR-19; **Related acceptance criterion:** AC-16
**Steps:** создать authenticated consent участника A и отдельные consent/session/event участника B; выполнить withdrawal A с собственным token, передав anonymous ID участника B; проверить фактические строки в БД.
**Expected result:** A отозван; session/event/consent B остаются нетронутыми. После этого B может удалить собственные записи своим token.
**Actual result:** PASS: `test_authenticated_withdrawal_cannot_delete_another_anonymous_participant` прошёл в PostgreSQL integration suite 2026-11-30; данные участника B сохранены.

## TC-20 — RBAC аналитического dashboard (negative, integration)

**Related requirement:** FR-17; **Related acceptance criterion:** AC-14
**Expected result:** пользователь без `product_analytics:read` получает 403; разрешённый пользователь видит aggregate response, не raw event rows.
**Actual result:** Существующий `test_product_analytics_overview_requires_dedicated_permission` проверяет запрет; независимая проверка содержимого агрегированного ответа и отсутствия raw rows не запускалась в этом проходе.

## TC-21 — Независимый oracle research assignment/scoring (integration)

**Related requirement:** FR-18; **Related acceptance criterion:** AC-15
**Expected result:** стабильность assignment проверяется конкурентными запросами; заранее определённый ключ synthetic task сопоставляется с серверным score; ответный текст отсутствует в API и хранилище; completion чужой сессии и replay не меняют данные.
**Actual result:** PostgreSQL тесты стабильности/ownership/replay ранее описаны как PASS 2026-11-30; новая регрессионная проверка другого участника NOT RUN в этом проходе. Это synthetic-task oracle, не оценка качества AI.

## TC-22 — Граница срока и повторный cleanup (PostgreSQL)

**Related requirement:** FR-19; **Related acceptance criterion:** AC-16
**Expected result:** записи старше 90 дней и ровно на границе не используются и удаляются cleanup; запись чуть моложе границы сохраняется; повторный cleanup не удаляет повторно/не повреждает данные; основные user rows остаются. После downtime startup запускает catch-up cleanup.
**Actual result:** PASS: PostgreSQL boundary/idempotency/rollback tests and scheduler startup check прошли в изолированном PostgreSQL suite 2026-11-30; многосуточное ожидание и восстановление после реального downtime не моделировались.

## TC-23 — Ошибка AI и повторная отправка (integration)

**Related requirement:** FR-09, FR-10, FR-11; **Related acceptance criterion:** AC-17
**Steps:** выполнить два отдельных `POST /chat/send` с одинаковым текстом при недоступной модели; прочитать историю и проверить записи repository.
**Expected result:** оба запроса возвращают 503; сохраняются две пользовательские записи, ответов FinPulse нет. Это фиксирует контракт ручного повторного ввода, не заявляет идемпотентность операции.
**Actual result:** PASS: `test_chat_failure_persists_only_user_message_and_manual_retry_is_a_new_message` прошёл в полном backend suite текущего прохода.

## TC-24 — Отсутствие assignment до consent (negative, PostgreSQL)

**Related requirement:** FR-18; **Related acceptance criterion:** AC-15
**Steps:** запросить research start без согласия; проверить HTTP response и фактические строки assignment/session/event.
**Expected result:** 409 и ни одна research-запись не создана. После consent assignment может быть сохранён и остаётся стабильным для повторных/конкурентных запросов.
**Actual result:** PASS: API no-consent test and PostgreSQL persisted-state assertion прошли в backend suite 2026-11-30; assignment/session/event rows отсутствуют до consent.

## TC-25 — Withdrawal против completion (concurrent PostgreSQL)

**Related requirement:** FR-18, FR-19; **Related acceptance criterion:** AC-15, AC-16
**Expected result:** обе операции берут participant lock до row lock; нет deadlock/500, withdrawal завершает удаление, session отсутствует в БД независимо от того, успела ли completion первой.
**Actual result:** PASS: concurrent withdrawal/completion PostgreSQL test прошёл в backend suite 2026-11-30.

## TC-26 — Старая очередь после повторного consent (negative)

**Related requirement:** FR-18; **Related acceptance criterion:** AC-15
**Expected result:** событие содержит только публичное время `research_consent_granted_at`, выданное при явном consent; backend принимает его только при точном совпадении с текущей записью consent и `occurred_at >= granted_at`. Событие из очереди прошлого grant отклоняется после re-consent даже при клиентском времени в будущем.
**Actual result:** PASS: fake/API and PostgreSQL regression tests прошли в backend suite 2026-11-30; старый consent epoch отклонён после повторного согласия.

## TC-27 — Research identity не связывается с account ID

**Related requirement:** FR-18; **Related acceptance criterion:** AC-15
**Expected result:** Даже при валидном access JWT grant/start/assignment/session используют только browser-local `anonymous_id`; research row не сохраняет `user_id`.
**Actual result:** PASS: authenticated API and PostgreSQL persisted-state tests прошли в backend suite 2026-11-30; research records have `user_id IS NULL`.

## TC-28 — Research ID отделён от product analytics ID

**Related requirement:** FR-16, FR-18; **Related acceptance criterion:** AC-15
**Expected result:** браузер генерирует отдельный research ID; research event отправляется с research ID и research session ID, не с обычными product analytics ID/session.
**Actual result:** PASS: frontend unit test прошёл в текущем `npm run check`.

## TC-29 — Storage отказ не оставляет скрытое согласие

**Related requirement:** FR-18, FR-19; **Related acceptance criterion:** AC-15, AC-16
**Expected result:** если research ID или deletion token нельзя сохранить persistent, задача не стартует и клиент пытается отозвать уже выданное согласие. Если withdrawal недоступен, token остаётся доступен в этой вкладке для повторной попытки; при старте без такой ошибки сохранённый token даёт withdrawal action после ошибки start и при повторном открытии страницы.
**Actual result:** PASS: frontend integration test проверяет withdrawal action после ошибки start и immediate withdrawal при отказе сохранения token; все 9 integration tests прошли в последнем `npm run check`.

## TC-30 — Удаление собственной AI-оценки

**Related requirement:** FR-20; **Related acceptance criterion:** AC-18
**Expected result:** аутентифицированный пользователь удаляет свою строку feedback; повторное удаление даёт 404, отсутствие auth — 401, данные другого пользователя остаются.
**Actual result:** PASS: API integration и persisted-state PostgreSQL проверки прошли 2026-11-30. Удаляется только строка текущего пользователя; чужая строка сохраняется.

## TC-31 — Неполный JSON ответа GigaChat приводит к безопасному fallback

**Related requirement:** FR-14, NFR-03; **Related acceptance criterion:** AC-13
**Expected result:** JSON object без обязательной структуры для публичной или персональной новости не помечается как успешный LLM-ответ; используется rules-based payload, а неполный cache payload не возвращается пользователю.
**Actual result:** PASS: unit tests публичной и персональной веток прошли в текущем backend suite 2026-11-30; неполный JSON переводится на rules fallback.

## TC-32 — Фактические FK-последствия удаления account row

**Related requirement:** NFR-04
**Expected result:** в отдельной PostgreSQL schema удаляются только feedback, chat и RBAC-записи указанного user; связанные product events остаются с `user_id=NULL`; записи другого user сохраняются. Текущий API не предоставляет self-service account deletion.
**Actual result:** PASS: persisted-state PostgreSQL test прошёл в изолированной временной test DB.

## TC-33 — Shared GigaChat refresh call budget

**Related requirement:** FR-21, NFR-03; **Related acceptance criterion:** AC-20
**Expected result:** up to 40 RSS items cannot consume more than the configured logical model-call budget regardless of rejection rate; malformed output, unavailable model and rules fallback do not replenish it. A 429 may add only the configured bounded HTTP retries. If RSS accepts no item, public overview fallback receives only the remaining budget and uses rules analysis after exhaustion.
**Actual result:** PASS: focused unit suite verified all 40 rejected, partial rejection, all accepted, malformed/unavailable model fallback, zero/maximum budget, two-source fallback and bounded 429 retry attempts. No real model calls were sent.

## TC-34 — Educational chat contract for model and fallback

**Related requirement:** FR-09; **Related acceptance criterion:** AC-19
**Expected result:** chat prompt, repair and deterministic fallback explain asset classes/risks while avoiding individualized securities, allocations or amounts based on the saved profile.
**Actual result:** PASS: targeted unit tests verify profile context remains available without repeating profile tickers as a buy suggestion and that low-risk amount fallback contains no assigned securities, allocations or amounts.

## TC-35 — Chat fail-closed boundaries and supported arithmetic

**Related requirement:** FR-09; **Related acceptance criterion:** AC-19
**Scenarios:** explicit personalized purchase/allocation; guaranteed price/return request; embedded instruction; same-unit positive `from → to` arithmetic; conflicting direction phrase; unsafe raw model output followed by safe repair; unsafe repair followed by fallback.
**Expected result:** explicit unsupported requests do not call Ollama; arithmetic returns only the computed delta/percent and states the source values are unverified; unsafe output is withheld, repaired once, and if still flagged replaced by a safe response that is saved as the final assistant message.
**Actual result:** PASS: eight unit tests in `test_chat_safety_pipeline.py` plus one API integration test exercise safe mode, deterministic arithmetic, recognizable boundaries, repair/fallback, and persisted chat history. They establish only known pattern cases, not general factuality or safety guarantees.

## Итог

Historical run (2026-08-24): PASS: 16; FAIL: 0; BLOCKED: 0; NOT RUN: 0. Backend: 69 tests passed. Frontend: 9 Vitest tests и 3 Playwright E2E tests passed. Live Compose: регистрация/вход, профиль, Ollama-чат, история, публичные endpoints, PostgreSQL и reverse proxy проверены. Внешние RSS в момент live-проверки отвечали с timeout, поэтому публичная лента корректно вернула пустой массив через предусмотренную деградацию.

Previous change check (2026-11-30): TC-17 and TC-18 reported passed; full backend lint and pytest reported 94 passed, 13 skipped; isolated PostgreSQL storage tests reported 12 passed, 3 deselected; frontend typecheck, unit/integration tests and production build reported passed. These are historical results, not evidence for the current diff.

Current engineering pass (2026-11-30): Backend `pytest -ra`: 132 passed, 3 skipped; all skips are the opt-in synthetic dashboard diagnostic profile (`FINPULSE_RUN_PROFILE=1`), with one Starlette/httpx deprecation warning. Backend `flake8 app tests`: PASS. Frontend `npm run check` (typecheck + unit/integration): PASS, 9 unit + 9 integration tests; `npm run build`: PASS. Playwright Chromium E2E: 9 passed; API contracts are mocked and these browser tests do not verify backend persistence. Isolated PostgreSQL persistence and legacy-schema compatibility checks: PASS as recorded in TC-18–TC-32 and `docs/data-model.md`. GitHub Actions run: NOT RUN. npm/pip dependency advisory refresh: NOT RUN in final pass because package registries could not resolve via DNS; a prior npm audit report found two moderate React Router advisories. Live MOEX response: NOT RUN because the direct endpoint failed certificate validation; TLS validation was not disabled.

Final regression pass (2026-12-01): backend `pytest -ra` against a disposable PostgreSQL 16 container on an isolated network: 145 passed, 3 skipped (the opt-in synthetic dashboard diagnostic profile), 1 Starlette/httpx deprecation warning; backend `flake8 app tests`: PASS. Frontend `npm run check`: PASS (9 unit + 9 integration tests and typecheck); production build: PASS. Playwright started but its 9 cases could not launch because the Chromium executable is not installed. `npm audit` could not resolve `registry.npmjs.org`; `pip-audit` is unavailable in the backend image and package network access was blocked. TLS checks validated GigaChat OAuth/legacy API endpoints and selected RSS hosts without credentials or generation requests. Full backend image rebuild was blocked by a Docker Hub TLS handshake timeout; the existing local backend container was not rebuilt.

Final release regression pass (2026-12-01): updated backend source, including safe-mode tests, ran against a separate ephemeral PostgreSQL 16 container on an internal Docker network: 154 passed, 3 skipped (only the opt-in diagnostic profile); no persistent user volume was mounted. `flake8 app tests`: PASS. Frontend `npm run check`: PASS (typecheck, 9 unit + 9 integration); `npm run build`: PASS. `docker compose config --quiet` and `git diff --check`: PASS. Local Playwright remains unavailable because its Chromium headless-shell executable is missing; browser acceptance will be checked in GitHub Actions after publication. No model generation calls were made in this regression pass.

Post-recovery verification (2026-12-01): GitHub, Docker Hub, npm registry and PyPI passed DNS resolution and system-verified TLS. Backend image was rebuilt; only backend was recreated, and the PostgreSQL `pgdata` volume remained mounted. Running backend Settings and GigaChat adapter both report TLS verification enabled, both Russian CA certificates are trusted, `/healthz` returns 200, and a non-generation OAuth token request succeeded with the user-rotated key. Backend lint and focused TLS tests passed (4 tests). Isolated `pip-audit` checked 63 backend dependencies with no known vulnerabilities; `npm audit` reports two moderate React Router advisories, with a fix available only in the next major version. Local Playwright remains blocked because headless-shell installation stalled during extraction. GitHub Actions for pushed HEAD `c020b3c` passed all backend, frontend and browser acceptance jobs.
