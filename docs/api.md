# REST API FinPulse

Backend публикует OpenAPI 3 через FastAPI. При прямом development-доступе Swagger UI расположен на `http://localhost:8000/docs`, OpenAPI JSON — `/openapi.json`; через Nginx — `http://localhost:3000/api/docs` и `/api/openapi.json`. Префикс `/api` удаляется proxy и не является частью backend route.

Формат по умолчанию — JSON. Защищённые методы принимают `Authorization: Bearer <access_token>`. Ошибки FastAPI имеют вид `{"detail": ...}`; ошибки валидации — HTTP 422 со списком нарушений.

## Карта endpoint'ов AS-IS

| Method | URL | Доступ | Назначение |
|---|---|---|---|
| GET | `/`, `/healthz`, `/readyz` | Public | Метаданные и health/readiness |
| POST | `/auth/register` | Public | Регистрация |
| POST | `/auth/login`, `/auth/refresh` | Public | Выдача/обновление JWT |
| POST | `/auth/logout` | JWT | Отзыв сохранённого refresh token |
| GET | `/me` | JWT | ID, email, роли и permissions |
| GET/PATCH | `/profile` | JWT + permission | Чтение/частичное изменение профиля |
| GET | `/meta/options` | Public | Справочники профиля |
| GET | `/public/news` | Public | Публичная лента |
| GET | `/public/news/{news_id}` | Public | Новость по ID |
| GET | `/public/news/slug/{slug}` | Public | Новость по slug |
| GET | `/public/moex/imoex/quotes` | Public | Выборка котировок |
| GET | `/news/feed`, `/news/{news_id}` | JWT + `news:list` | Персональная лента/элемент |
| POST | `/chat/send` | JWT + `chat:use` | Чат в ограниченном safe mode; Ollama generation отключена по умолчанию |
| GET/DELETE | `/chat/history` | JWT + permission | История/очистка default chat |
| GET | `/chat` | JWT + `chat:use` | Default chat session |
| GET | `/admin/users` | JWT + `admin_users:list` | Фильтры и пагинация пользователей |
| PUT | `/admin/users/{user_id}/roles` | JWT + `admin_users:assign_role` | Замена ролей |
| POST | `/analytics/events` | Public/JWT optional | Минимизированное продуктовое событие, 202 |
| GET | `/admin/product-analytics/overview` | JWT + `product_analytics:read` | Агрегированные метрики и funnel |
| POST | `/admin/product-analytics/sample-size` | JWT + `product_analytics:read` | Плановый размер выборки |
| POST | `/research/ai-summary/start` | Public/JWT optional | Старт отдельного research scenario |
| POST | `/research/ai-summary/{session_id}/complete` | Public | Сохранение структурированного результата задания |
| PUT | `/ai-feedback` | JWT + `news:read` | Структурированная оценка AI-разбора |
| DELETE | `/ai-feedback/{news_slug}` | JWT + `news:read` | Удаление собственной структурированной оценки |

`/robots.txt` и `/sitemap.xml` возвращают text/XML и исключены из OpenAPI.

## Ключевые контракты

### Регистрация — `POST /auth/register`

Body:

```json
{"name":"Darya","email":"darya@example.com","password":"123456"}
```

`name`: 2–50 символов; email валиден; password минимум 6 символов. Успех AS-IS: HTTP 200 и `UserOut` без password. Дублирующий email: 400. Невалидный body: 422. Rate limit: 429.

### Вход/refresh — `POST /auth/login`, `POST /auth/refresh`

Login body содержит email и password; ответ 200:

```json
{"access_token":"...","refresh_token":"...","token_type":"bearer"}
```

Неверные credentials — 401. Refresh принимает `{"refresh_token":"..."}`, проверяет наличие в БД, expiry, подпись и `type=refresh`, ротирует пару; ошибка — 401.

### Публичные новости — `GET /public/news`

Query: `limit` default 50, эффективный диапазон 1–100. Значение вне диапазона AS-IS не даёт 422, а приводится к ближайшей границе. Ответ 200 — массив:

```json
[{"id":1,"slug":"...","title":"...","source":"...","url":"https://...","summary":"...","bullets":["..."],"conclusion":"...","risks":["..."],"indicator":{"impact":"neutral","confidence":"medium","rationale":["..."]},"asof":"2026-08-24"}]
```

Холодный старт может быть медленным из-за внешних источников. Пустой результат — HTTP 200 `[]`. Принудительное обновление не выставлено в публичный API: его запускает внутренний scheduler. `GET /public/news/{int}` и `/slug/{str}` возвращают `NewsBlockOut` либо 404.

### Котировки — `GET /public/moex/imoex/quotes`

Query `limit` default 12, вручную ограничивается 1–20. Ответ 200 содержит `index`, `source`, UTC `fetched_at`, `fallback`, `items`. Недоступность MOEX — не HTTP-ошибка: `fallback=true`, тикеры сохранены, цены `null`.

#### Независимый oracle и границы полей (проверено 2026-11-30)

Приложение запрашивает `/iss/engines/stock/markets/shares/boards/TQBR/securities.json` для рынка shares, доски TQBR; это выборка текущих marketdata, не историческая доходность. Официальный [MOEX ALGOPACK market-data reference](https://moexalgo.github.io/docs/description/realtime/) разделяет `PREVPRICE` в `securities` (предыдущая цена) и `LAST`, `CHANGE`, `LASTTOPREVPRICE`, `UPDATETIME`, `TRADINGSTATUS` в `marketdata`; текущий запрос забирает первые два и последний из необходимых `LAST`/`CHANGE`/`UPDATETIME`. Официальная [Equities56 market-data specification](https://ftp.moex.com/pub/ClientsAPI/ASTS/Bridge_Interfaces/MarketData/Equities56_Info_English.htm) описывает `LAST` как цену последней сделки, `PREVPRICE` как последнюю цену предыдущего торгового дня, `CHANGE` как разницу `LAST` и цены закрытия. Проверено 2026-11-30. Источники описывают связанные MOEX инструменты/API; фактический live JSON именно запрашиваемого public ISS URL в этом проходе не получен.

`LASTTOPREVPRICE` в официальной таблице описан как изменение последней цены относительно предыдущей, но его единица для share endpoint там не названа явно; приложение его не использует. `change_percent` derives `(LAST − PREVPRICE) / PREVPRICE × 100`, используя `CHANGE` как независимую проверку `LAST − CHANGE == PREVPRICE`; при нулевой базе, missing/non-finite значениях или противоречии процент не выдаётся. Это процентное изменение котировки относительно предыдущего close, не инвестиционная доходность. Synthetic fixtures для роста/падения/нуля, отсутствующих и некорректных/несогласованных значений добавлены в unit tests; фактический live JSON именно этого endpoint не удалось подтвердить при текущей проверке — NOT RUN.

### Профиль — `PATCH /profile`

Все поля optional: `market` допускает только `RU` и фактически игнорируется при update; `investment_horizon`, `experience_level`, `risk_level` — enum; `tickers` проверяются regex, trim/uppercase/deduplicate; `sectors` — справочник, lowercase/deduplicate. Успех 200 `UserOut`; без/неверный JWT — 401; без permission — 403; неверные значения — 422.

### Чат — `POST /chat/send`

```json
{"message":"Что влияет на банковский сектор?","chat_id":null}
```

`message`: 1–4000 символов. `chat_id` optional, но AS-IS игнорируется: используется default chat. Успех 200 `{"answer":"...","chat_id":1}`. При `CHAT_SAFE_MODE=true` (значение по умолчанию) приложение не вызывает Ollama: оно отвечает на небольшой набор базовых определений и простых сравнительных расчётов, отклоняет распознаваемые персональные торговые/гарантированные прогнозные запросы и ограничивает остальные темы. Это не AI-анализ и не гарантия фактической корректности эвристик. При явном отключении safe mode сохраняется путь Ollama с существующими validation, одной попыткой repair и fallback; недоступность модели преобразуется в 503 `CHAT_MODEL_UNAVAILABLE`. Общие ошибки: 401, 403, 422.

При 503 пользовательское сообщение уже сохранено; сообщение ассистента не создаётся. UI показывает ошибку, пользовательская запись остаётся в списке и истории после повторной загрузки. Повторная отправка — отдельная операция и создаёт ещё одну user row; idempotency key и статус failed для сообщения не предусмотрены.

`GET /chat/history?limit=50` принимает 1–200 и возвращает сообщения; `DELETE /chat/history` возвращает `{"ok":true,"deleted":N}`.

### Администрирование

`GET /admin/users`: `q` 1–200, `role` до 64, `sort_by=created_at|email|role`, `sort_dir=asc|desc`, `page>=1`, `page_size=1..100`. Ответ: `items`, `total`, `page`, `page_size`.

`PUT /admin/users/{user_id}/roles` принимает `{"roles":["user"]}` (непустой массив). Успех 200; неизвестный пользователь/роль — 400; недостаток permission — 403.

### Product analytics

Research starts are idempotent for an active experiment/task/subject session. Completed or expired participation returns HTTP 409. Overview research counts and variant aggregates exclude historical EXP-001 sessions and include only EXP-002. Anonymous identity is browser-local and does not guarantee one physical participant.

Current research contract (EXP-002): start accepts `news_slug="research-bond-v1"` as a versioned synthetic task ID and returns `task_id`, `material`, `question`, `options` and `analysis` (treatment only), plus session/variant metadata. Completion accepts one of that session's option IDs; unknown IDs/legacy task versions return 422. Sessions older than one hour cannot complete (`saved=false`). No live-news dependency is required for the current task. Repeated starts resume active participation; completed/expired participation returns 409.

Research consent contract: `POST /research/ai-summary/consent` requires an `anonymous_id` and returns a random deletion token, grant timestamp, and 90-day expiry. The server stores only hashes of the subject and deletion token. Research telemetry must return the grant timestamp as `research_consent_granted_at`; the backend accepts it only if it exactly matches the currently active consent. This consent epoch prevents a queued event from an earlier participation period from becoming valid after a later consent, even if its client event timestamp is in the future. `POST /research/ai-summary/start`, completion and research-specific telemetry return 409 without active consent. `POST /research/ai-summary/withdraw` requires the same pseudonymous ID and deletion token, deletes research sessions, research events and assignment, then leaves a 90-day withdrawn consent state. It does not delete unrelated user data or financial news. If browser storage and the separately retained deletion token are both lost, the participant cannot safely self-identify their former pseudonymous record; the MVP deliberately does not use fingerprinting to recover it.

`POST /analytics/events` accepts an allowlisted event name, client UUID, timestamp from the last seven days (or at most one day in the future), session/anonymous ID and at most 12 short scalar properties. Passwords, tokens, email, chat message/content and comments are rejected. Repeated `event_id` is idempotent and returns `{"accepted":false,"duplicate":true}` with 202.

`GET /admin/product-analytics/overview?days=7` is admin-only through the dedicated permission and returns aggregates only. It is not a cohort/retention claim when there are too few events. `POST /admin/product-analytics/sample-size` accepts a pre-specified continuous (`std_dev`, `absolute_mde`) or binary (`baseline`, `expected`) metric and alpha/power; it is a fixed-horizon planning estimate, not a sequential stopping rule.

`POST /research/ai-summary/start` creates a one-off pilot session with the participant's stable A/B variant. Completion derives elapsed time from server timestamps and correctness from a fixed answer-option ID; it stores only correctness and a 1–5 usefulness rating, never answer text. `PUT /ai-feedback` is available only to an authenticated user with `news:read`, is upserted per user/news item, and stores useful/error booleans only. The same user can delete their own record with `DELETE /ai-feedback/{news_slug}`; ownership is enforced in the repository query, and deleting an absent own row returns 404. Research withdrawal leaves this independent product feedback unchanged.

## Swagger/OpenAPI review

Response models заданы для основных ресурсных endpoint'ов. Метаданные приложения и chat endpoint дополнены. GAP: часть простых dict-ответов (`/me`, logout, set roles, health) не имеет отдельного response model; ручной clamp публичных limit не отражает фактические границы в OpenAPI. Это не мешает текущему поведению, но снижает полноту машинного контракта.
