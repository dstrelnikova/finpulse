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

События ограничены allowlist-именами и короткими scalar properties. Бэкенд отклоняет пароль, токен, email, текст чата, комментарии и крупные payload. Для аналитики используются user ID на сервере либо anonymous/session ID; публичный UI видит только агрегаты, доступ — `product_analytics:read`. Политика срока хранения и механизм удаления данных должны быть утверждены до внешнего пилота.

AI-feedback хранится отдельно от telemetry и доступен только авторизованному пользователю: `useful` и `factual_error`. Свободный комментарий намеренно не добавлен до утверждения цели обработки, retention и механизма удаления.
