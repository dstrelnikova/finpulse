# Архитектура FinPulse

Документ фиксирует **AS-IS** по исходному коду. Требования и известные расхождения: [requirements.md](requirements.md).

## Общий контур

```mermaid
flowchart LR
    U[Пользователь] -->|HTTPS / HTTP| FE[React SPA]
    FE -->|JSON REST, Bearer JWT| NG[Nginx]
    NG -->|/api без префикса| API[FastAPI]
    API --> UC[Application use cases]
    UC --> REPO[SQL repositories]
    REPO --> DB[(PostgreSQL)]
    UC --> RSS[RSS и web-страницы]
    UC --> MOEX[MOEX ISS]
    UC --> GIGA[GigaChat API]
    UC --> OLLAMA[Ollama]
    TAURI[Tauri shell] --> FE
```

Основной стиль — клиент-серверная архитектура: браузер отвечает за представление и пользовательское состояние, FastAPI централизует валидацию, права и бизнес-правила, PostgreSQL обеспечивает постоянное хранение. Это не микросервисная система: backend развёртывается одним приложением, хотя код разделён на presentation/application/domain/infrastructure.

## Компоненты и ответственность

| Компонент | AS-IS ответственность |
|---|---|
| React / TypeScript | Маршрутизация, формы, отображение новостей/котировок/чата, хранение JWT в `localStorage`, refresh/retry через Axios, UI-guards по permissions |
| Nginx | Раздача собранной SPA, fallback на `index.html`, reverse proxy `/api/*` к backend |
| FastAPI presentation | REST-маршруты, Pydantic-валидация, dependency injection, HTTP-коды, CORS и middleware |
| Application use cases | Получение/анализ лент, построение chat prompt, правила качества LLM-ответа, auth workflows |
| Infrastructure | SQLAlchemy repositories, JWT/RBAC, RSS/scraping, MOEX, GigaChat, Ollama |
| PostgreSQL | Пользователи и профиль, refresh tokens, RBAC, чаты, news/cache payload |
| Scheduler | Фоновое периодическое обновление публичной ленты в процессе backend |
| Docker Compose | `frontend`, `backend`, `db`, `ollama`, одноразовый `ollama-init`; volumes `pgdata`, `ollama` |

Tauri оборачивает тот же frontend и не создаёт отдельный backend-контур.

## Где выполняется логика и работа с данными

- Входные ограничения задают Pydantic schemas и FastAPI `Query`.
- Авторизация и RBAC выполняются dependencies до обработчика.
- Оркестрация RSS, кэша, LLM/fallback и персонализации находится в application use cases.
- SQL сосредоточен в repositories; ORM-модели находятся в infrastructure.
- Новостной анализ хранится как сериализованный JSON в `payload_json`; отдельной нормализованной таблицы фактов/рисков нет.
- GigaChat используется backend для новостей, Ollama — для чата. Браузер не обращается к ним напрямую.

## Основные потоки данных

### Публичная лента

Backend сначала читает `news`. При пустой витрине синхронно получает RSS, при непустой — возвращает сохранённое и запускает обновление в фоне. Текст может дополняться scraper; GigaChat включается конфигурацией, а при ошибке применяется rules-based анализ. URL новости уникален в БД.

### Персональная лента

Профиль пользователя определяет контекст и категории. `GetNewsFeed` использует RSS, `news_cache`, GigaChat/rules и сохраняет публичные результаты в `news`.

### Чат

`POST /chat/send` сохраняет user message, затем repository загружает до 12 последних записей по `user_id` и default chat; builder использует не более 8 history messages, до 500 символов на историю, 900 символов последнего вопроса и до 700 символов предыдущего ответа для anti-repeat. Указанные character limits не равны token budget. Prompt включает профиль рынка, горизонта, опыта, риска, до 8 тикеров и секторов. `chat_id` клиента не переключает сессию: используется default chat.

## AI-контекст, промпты и фактические гарантии

### GigaChat — новости

```text
RSS item / scraped article → category + audience/profile → prompt builder → GigaChat chat completions
→ JSON parse + required-shape validation → field normalization → public news filtering/cache → API/UI
                                             ↘ invalid / exception → rules-based fallback
```

- Персональная лента новостей фактически собирается из RSS и rules-based анализа в `_personal_blocks_from_rss`; обычно она не вызывает GigaChat. `_make_base_prompt` используется в public overview fallback, когда RSS не дал принятых карточек (профиль для public audience не добавляется).
- Публичный RSS промпт: [`_make_public_rss_prompt`](../backend/app/application/use_cases/summarize_article.py) (источник, категория, headline, RSS summary и до 8,000 символов текста; при отсутствии полного текста промпт требует low confidence).
- Провайдер получает один `role=user` message, не отдельный system message. Config: model `GIGACHAT_MODEL` (default `GigaChat`), `temperature=0.05` для news, `top_p=0.85`, `max_tokens=GIGACHAT_NEWS_MAX_TOKENS` (default 700), `stream=false`, timeout 60 сек. Sync path retries HTTP 429 up to configured retries; async transport in this class does not retry 429. During the 2026-12-01 diagnostic, Compose resolved `GIGACHAT_VERIFY_SSL=false` while the shell variable was unset (the local `.env` was not inspected). Source and Compose now pin verification to `true`, and the rebuilt local backend reports `true` from both Settings and adapter; `/healthz` returns 200 and both official CA certificates are present in its trust store.
- One public refresh shares `NEWS_PUBLIC_RSS_LLM_LIMIT` logical calls across up to 40 RSS items and, only if none is accepted, the overview fallback (at most two sources). Therefore maximum chat-completion attempts are `limit × (1 + GIGACHAT_MAX_RETRIES)`; with observed local values, at most 36. OAuth token requests are separate auth traffic, not news-analysis calls. RSS acceptance and filtering do not replenish the budget. Non-LLM rules fallback remains available.
- JSON mode/schema не запрашивается у провайдера. Backend проверяет JSON parsing и обязательные типы/поля. Это не проверяет, что факты присутствуют в источнике, рыночная интерпретация обоснована, либо quality-классификация правильна. Public-feed filtering использует отдельные эвристики и поля `quality`.

### Ollama — чат

```text
user message persisted → preflight guard / deterministic allowlist (default CHAT_SAFE_MODE=true)
→ limited safe response, or explicit limitation (no Ollama call)
→ when safe mode is deliberately disabled: user-owned history + profile → Ollama /api/generate
→ heuristic checks → one repair attempt → fallback for rejected answer / 503 for transport failure
→ assistant history → UI
```

- Точный template: [`build_chat_context`](../backend/app/application/use_cases/chat/build_prompt.py); repair template и checks: [`ChatWithLLM`](../backend/app/application/use_cases/chat/chat_with_llm.py). История отделена по account и default chat репозиторием; plain text labels не являются role boundaries для модели.
- Live local container на 2026-12-01: `qwen2.5:1.5b`, Ollama digest `65ec06548149`, `num_predict=350`, timeout 180 сек; code uses `/api/generate`, `temperature=0.1`, `top_p=0.75`, `repeat_penalty=1.12`, `num_ctx=3072`. Character limits не подсчитывают токены и не гарантируют, что prompt + completion укладываются в контекст конкретной модели. Приложение пока отбрасывает Ollama token/timing поля и GigaChat usage/finish metadata.
- Проверка ответа модельного пути основана на пустом тексте, запрещённых маркерах, CJK/латинице, повторяющихся пунктах, нескольких regex-противоречиях и признаках обрезки. Нет structured schema, citations, источников фактов или semantic grounding. Успешное прохождение heuristics не подтверждает финансовую точность или персональную пригодность.
- Safe mode распознаёт лишь ограниченный набор формулировок для отказа от персональных торговых/гарантированных прогнозных запросов, prompt disclosure и отдельных встроенных команд. Это не общая защита от prompt injection. Расчёт срабатывает на распознанном формате положительных чисел и одинаковых единиц; он не проверяет достоверность входа и не объясняет причины изменения.
- При `CHAT_SAFE_MODE=true` (default) до Ollama доходят только user messages, совпавшие с узким deterministic allowlist; остальные получают ограниченный ответ без вызова модели. `false` явно включает прежний model/repair path. Это fail-closed product mode, а не доказательство корректности всех ответов.
- Full-pipeline smoke ранее вернул серьёзные ошибки про номинал облигации и дивиденды; поэтому default generation выключена. В текущем release regression pass никаких платных GigaChat запросов и новых Ollama generation calls не выполнялось.

### Baseline

Текущие prompt builders находятся в исходном коде. Baseline непосредственно перед targeted improvements — source revision `79d6e72a0cfeca174d8cc31e87340a4b1877cb63`; prompt-function hashes и candidates записаны в [`AI evaluation`](../analytics/ai_evaluation/README.md). Более ранний baseline `ee69ee3` сохранён там же. Hash фиксирует template code, но не воспроизводит ответ без входов, модели/provider state. Качество Ollama проверялось предварительно на синтетических сценариях, с неудовлетворительными результатами; GigaChat quality evaluation не выполнялась.

`GetPublicNewsFeed.refresh()` возвращает in-memory `PublicRefreshStats` с количеством просмотренных RSS элементов, принятых карточек, logical model calls и completion HTTP attempts; GigaChat adapter хранит счётчик attempts без prompt-содержимого. Эти счётчики не сохраняются и не являются product telemetry. Для локальной будущей оценки достаточно добавить в evaluation runner один sanitized row per logical call: provider, exact model alias/digest, static prompt version/hash, доступные provider input/output token usage, elapsed milliseconds, logical call count, HTTP attempt count, retry/repair/fallback booleans and outcome. Ollama `/api/generate` exposes `prompt_eval_count`, `eval_count`, `total_duration` and `done_reason`; GigaChat may expose `usage` and `finish_reason`. Эти response fields приложение сейчас не сохраняет; существующего AI evaluation harness нет. Стоимость не рассчитывать без подтверждённого тарифа/источника. Не сохранять prompt или историю диалога.

### Котировки

Backend запрашивает MOEX ISS для фиксированной выборки тикеров IMOEX. При сетевой/форматной ошибке возвращает тот же response model с `fallback=true`.

## Sequence Diagram — холодный старт публичной ленты

```mermaid
sequenceDiagram
    actor User as Пользователь
    participant FE as React
    participant API as FastAPI
    participant DB as PostgreSQL
    participant RSS as RSS источники
    participant AI as GigaChat

    User->>FE: Открывает публичные новости
    FE->>API: GET /public/news?limit=20
    API->>DB: SELECT public news
    DB-->>API: Пустой список
    API->>RSS: Получить последние материалы
    alt RSS-источник доступен
        RSS-->>API: Метаданные и анонсы
        opt NEWS_USE_LLM и ключ заданы
            API->>AI: OAuth и chat completion
            alt GigaChat вернул валидный JSON
                AI-->>API: Анализ новости
            else Ошибка, rate limit или неверный ответ
                AI-->>API: Ошибка
                API->>API: Rules-based fallback
            end
        end
        API->>DB: INSERT или UPDATE по URL
        DB-->>API: Сохранено
        API-->>FE: 200 JSON NewsBlockOut[]
        FE-->>User: Карточки новостей
    else Все источники недоступны
        RSS-->>API: Пустой список
        API-->>FE: 200 []
        FE-->>User: Состояние без данных
    end
```

## Docker-контур и эксплуатационные ограничения

Development override публикует frontend на `3000` и backend на `8000`; production override публикует только Nginx на `80`. Backend ждёт health PostgreSQL и Ollama, а также завершение загрузки модели `ollama-init`. Схема БД создаётся при startup через `create_all`; версионированных миграций нет — это [GAP-01](requirements.md#11-ограничения-и-gap).

GigaChat requests всегда проверяют TLS-сертификаты. Backend image устанавливает официальные Russian Trusted Root и Sub CA в системное хранилище доверия; их источник — [официальная инструкция Sber по сертификатам](https://developers.sber.ru/docs/ru/gigachat/certificates), откуда certificate files доступны с `https://gu-st.ru/content/lending/russian_trusted_root_ca_pem.crt`. В Compose `GIGACHAT_VERIFY_SSL` закреплён как `true`, а приложение отклоняет отключённую проверку. Не отключайте проверку сертификатов для обхода TLS-ошибок.

## Связанные документы

[API](api.md) · [Модель данных](data-model.md) · [CI/CD](ci-cd.md)
