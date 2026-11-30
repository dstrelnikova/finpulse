# Metrics framework and dictionary

**North Star Metric — Weekly Users Completing Meaningful News Analysis (WUCMA):** уникальные субъекты за 7 дней, которые последовательно просмотрели карточку новости и AI-анализ, а в исследовательском сценарии завершили задание. Это приближение ценности, не доказательство понимания.

| Metric | Formula / window | Source | Caveat |
|---|---|---|---|
| Activation rate | users completing ordered meaningful scenario / active subjects, period | product events | не заменяет корректное понимание |
| Feed→AI→value | unique ordered subjects who viewed feed, then AI card, then source/feedback/research action | funnel events | требует стабильной идентичности и не является retention |
| DAU/WAU/MAU | distinct pseudonymous subjects in 1/7/30 days | events | anonymous ID может смениться |
| D1/D7/D30 | cohort returned on exact/rolling day | events | показывать только при достаточном периоде/объёме |
| AI success | completed responses / completed + failed | chat events | не измеряет factual quality |
| AI latency | p50/p95 elapsed_ms | future server instrumentation | пока не собирается |

Денежные метрики (ARPU, CAC, LTV, unit economics) **not available**: монетизация и реальные затраты не подключены. Нельзя рассчитывать их из demo-событий.

## Data governance

### Delivery and identity limits

Telemetry is best-effort: failed requests do not block UI actions. `trackOnce` marks delivery only after a successful response and suppresses concurrent calls; a later invocation can retry after failure. There is no durable offline queue or automatic background retry.

For research, the page requires persistent browser storage for the dedicated ID and deletion token before starting. If a grant succeeds but token persistence fails, the client immediately attempts withdrawal and does not start the task; if the withdrawal request also fails, the token remains in memory and the page asks the user to retry before closing it. If browser storage is later cleared, the participant cannot safely identify prior records for deletion. For ordinary product telemetry, storage fallback is page-memory only. Anonymous and authenticated product subjects remain separate; a journey crossing login may split. Research IDs are a distinct namespace and are not stitched to product analytics or account IDs.

События и их properties ограничены серверной allowlist. Разрешены только технические идентификаторы публичной новости, источник ленты, заранее определённые значения фильтров, variant/task metadata исследования и два boolean feedback-поля. Бэкенд отклоняет любые другие ключи, включая пароль, токен, email, текст чата и комментарии. Для обычной продуктовой аналитики сервер использует user ID либо anonymous/session ID; research pilot использует только browser-local anonymous ID, не account ID даже при активной авторизации. Публичный UI видит только агрегаты, доступ — `product_analytics:read`.

Research-specific events не принимаются до явного consent; каждый содержит не секретное серверное `research_consent_granted_at`, которое должно точно совпадать с текущим grant. Это отклоняет очередь старого участия после повторного согласия даже при будущей клиентской отметке события. Research ID отдельный от product analytics ID, не объединяется с account ID; обычные product events не прикрепляются к research session. `session_started` не собирается: его продуктовая необходимость не подтверждена. После 90 дней от server-side времени сбора события/записи становятся недействительными для аналитики и research; для `product_events` это `created_at`, а не client-supplied `occurred_at`. Ежедневный cleanup физически удаляет их при штатной работе обычно в следующие 24 часа. Cleanup запускается сразу при старте backend, поэтому после простоя выполняется при восстановлении приложения; во время простоя приложение не может гарантировать физическое удаление. Одна очистка транзакционная: при частичном DB failure изменения не коммитятся; runner пишет warning и повторяет на следующем ежедневном проходе, поэтому отказ может продлить срок сверх обычных 24 часов. Повторные запуски безопасны. Consent gate сверяет активный статус, expiry и grant timestamp; физическое удаление истёкшего consent не открывает сбор. Это продуктовая политика пилота, не юридическое заключение.

### Event privacy contract

| Event group | Events | Source and allowed data | Consent | Retention / withdrawal |
|---|---|---|---|---|
| Account flow | `registration_started`, `registration_completed`, `login_completed` | Currently emitted by Register/Login; no properties | Not research consent; direct credentials are not sent | `product_events`, 90-day validity; research withdrawal does not delete |
| News/market browsing | Currently emitted: `news_feed_viewed`, `news_detail_viewed`, `ai_analysis_viewed`, `source_link_clicked`, `filter_applied`. Allowlisted only: `news_card_clicked`, `ai_analysis_expanded`, `quote_viewed`, `search_performed` | Frontend; public news slug, fixed source/filter values only | Product telemetry; no research consent | `product_events`, 90-day validity; research withdrawal does not delete |
| Chat | Currently emitted: `chat_message_sent`, `chat_response_completed`, `chat_response_failed`. Allowlisted only: `chat_started` | Frontend; no message, prompt, answer, or chat ID properties | Product telemetry; no research consent | `product_events`, 90-day validity; research withdrawal does not delete |
| Product feedback event | `feedback_submitted` | Frontend NewsCard; only `useful`/`factual_error` booleans | Product telemetry; distinct from research rating | Event follows product-event retention; withdrawal does not delete |
| Research | `experiment_exposed`, `research_task_started`, `research_task_completed` | Research page; separate research ID, research session ID and fixed experiment/task/variant values | Active backend consent required before persistence | Deleted on withdrawal; otherwise 90-day validity then cleanup |

All groups share the narrow backend event allowlist, bounded scalar schema and `product_events` table. Allowlisted-but-not-emitted events are schema capacity, not observed collection. Event delivery is best-effort. The separate `/ai-feedback` record stores one structured user/news rating; it has no link to research session/assignment, is not deleted by research withdrawal, expires from analytics after 90 days, and is removed by user-account cascade. A dedicated user-initiated deletion path for an individual `/ai-feedback` row is not currently implemented; product decision is required if users must delete it without deleting their account.

`/ai-feedback` хранит отдельную структурированную запись (только `useful` и `factual_error`) по пользователю и новости. В отличие от telemetry event `feedback_submitted`, эта запись не привязана к research participation; пользователь может удалить только собственную запись через `DELETE /ai-feedback/{news_slug}`, а FK cascade также удаляет её при удалении аккаунта. Свободный комментарий отсутствует.
