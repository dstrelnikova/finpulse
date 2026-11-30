# Модель данных

Источник истины: `backend/app/infrastructure/database/models.py` и startup seed. Схема предназначена для PostgreSQL: используются `ARRAY`, timezone timestamps и PostgreSQL-ориентированные запросы.

## ER-диаграмма AS-IS

```mermaid
erDiagram
    USERS ||--o{ CHAT_SESSIONS : owns
    USERS ||--o{ CHAT_MESSAGES : writes
    CHAT_SESSIONS ||--o{ CHAT_MESSAGES : contains
    USERS ||--o{ USER_ROLES : assigned
    ROLES ||--o{ USER_ROLES : includes
    ROLES ||--o{ ROLE_PERMISSIONS : grants
    PERMISSIONS ||--o{ ROLE_PERMISSIONS : included

    USERS {
        int id PK
        string email UK
        string password_hash
        string market
        string_array tickers
        string_array sectors
    }
    CHAT_SESSIONS {
        int id PK
        int owner_id FK
        string title
        boolean is_default
    }
    CHAT_MESSAGES {
        int id PK
        int user_id FK
        int chat_id FK
        string role
        text content
    }
    ROLES {
        int id PK
        string name UK
    }
    PERMISSIONS {
        int id PK
        string key UK
    }
    USER_ROLES {
        int user_id PK,FK
        int role_id PK,FK
    }
    ROLE_PERMISSIONS {
        int role_id PK,FK
        int permission_id PK,FK
    }
    USERS ||--o{ PRODUCT_EVENTS : identifies
    USERS ||--o{ AI_FEEDBACK : submits
    USERS ||--o{ RESEARCH_SESSIONS : participates
    PRODUCT_EVENTS {
        int id PK
        string event_id UK
        string name
        timestamp occurred_at
        int user_id FK
        string anonymous_id
    }
    EXPERIMENT_ASSIGNMENTS {
        int id PK
        string experiment_id
        string subject_key
        string variant
    }
    AI_FEEDBACK {
        int id PK
        int user_id FK
        string news_slug
        boolean useful
        boolean factual_error
    }
    RESEARCH_SESSIONS {
        string id PK
        string experiment_id
        string variant
        int user_id FK
        string anonymous_id
    }
    NEWS {
        int id PK
        text url UK
        string slug
        text payload_json
        boolean is_public
    }
    NEWS_CACHE {
        int id PK
        date cache_date
        string category
        string url
        text payload_json
    }
```

`news` и `news_cache` не имеют FK к пользователю: это общая витрина и дневной кэш. Между ними также нет физической связи.

## Сущности и поля

Обозначения: **NN** — `NOT NULL`, **NULL** — допускает `NULL`, **SD** — server default.

### `users`

| Поле | Тип | Ограничения | Назначение |
|---|---|---|---|
| `id` | integer | PK | Идентификатор |
| `name` | varchar | NN | Имя |
| `email` | varchar | NN, UNIQUE, index | Логин |
| `password_hash` | varchar | NN | Хеш пароля |
| `market` | varchar | NN, SD `RU` | Рынок профиля |
| `investment_horizon` | varchar | NULL | `short/mid/long`, контролируется API |
| `experience_level` | varchar | NULL | `beginner/intermediate/pro` |
| `risk_level` | varchar | NULL | `low/medium/high` |
| `tickers` | varchar[] | NN, SD `{}` | Интересующие тикеры |
| `sectors` | varchar[] | NN, SD `{}` | Интересующие секторы |
| `refresh_token` | varchar | NULL | Текущий refresh JWT AS-IS |
| `refresh_token_expires_at` | timestamp | NULL | Срок refresh JWT |
| `created_at` | timestamptz | NN, SD now | Дата создания |

### `chat_sessions`

`id` integer PK; `owner_id` integer NN FK → `users.id` `ON DELETE CASCADE`, index; `title` varchar(120) NN; `topic` varchar(120) NULL; `is_default` boolean NN SD false; `created_at`, `updated_at` timestamptz NN SD now. Уникальное ограничение «один default на пользователя» в БД отсутствует.

### `chat_messages`

`id` integer PK; `user_id` integer NN FK → `users.id` cascade; `chat_id` integer NN FK → `chat_sessions.id` cascade, index; `role` varchar(20) NN с CHECK `user` или `FinPulse`; `content` text NN; `timestamp` timestamptz NN SD now.

### `news`

`id` integer PK; `title` varchar(512) NN; `slug` varchar(512) NN, index; `source` varchar(256) NN; `url` text NN UNIQUE; `asof` date NULL; `market`, `category` varchar(64) NULL; `payload_json` text NN; `is_public` boolean NN SD true; `created_at`, `updated_at` timestamptz NN. Индекс `(is_public, created_at)`; slug не уникален.

### `news_cache`

`id` integer PK; `cache_date` date NN; `market`, `category`, `url`, `source`, `title` varchar NN; `payload_json` text NN; timestamps NN. UNIQUE `(cache_date, category, url)`.

### RBAC

- `roles`: `id` PK, `name` NN UNIQUE; seed: `user`, `pro`, `admin`.
- `permissions`: `id` PK, `key` NN UNIQUE.
- `user_roles`: составной PK и UNIQUE `(user_id, role_id)`, оба FK с cascade.
- `role_permissions`: составной PK и UNIQUE `(role_id, permission_id)`, оба FK с cascade.

### Product analytics and research

- `product_events`: allowlisted telemetry; `event_id` UNIQUE, `name`, client event timestamp, optional authenticated `user_id` or pseudonymous `anonymous_id`, `session_id`, bounded scalar properties JSON, source and schema version. Это не хранилище текстов чата или свободных комментариев.
- `experiment_assignments`: стабильное назначение варианта на пару `(experiment_id, subject_key)`; subject key — SHA-256 от user или anonymous ID, исходный идентификатор не хранится.
- `ai_feedback`: одна структурированная оценка на `(user_id, news_slug)` с полями `useful` и `factual_error`; нет свободного текста.
- `research_sessions`: метаданные consented pilot: вариант, synthetic task, отдельный browser-local research ID, server timestamps, duration, correctness и rating. Для текущего пилота `user_id` остаётся null даже для авторизованных пользователей; research ID не совпадает с обычным product analytics ID. Текст выбранного ответа не сохраняется.
- `research_consents`: SHA-256 subject key, статус `active|withdrawn`, hash deletion token и expiry. Исходный pseudonymous ID и deletion token в этой таблице не хранятся. Запись живёт не более 90 дней и служит server-side gate для research flow; `withdrawn` предотвращает повторный сбор для прежнего ID до expiry.

Локальный persistent volume, прочитанный предыдущим read-only inventory, содержит таблицы текущих ORM-моделей, включая `research_consents`, с соответствующими колонками/ключевыми constraints; также содержит legacy `files` и дополнительную `users.subscription_tier`. Startup SQL добавляет `subscription_tier` через `ADD COLUMN IF NOT EXISTS`, но ORM-модель его не описывает. `create_all` безопасно пропускает уже существующие таблицы/индексы и создаёт отсутствующую research table, но не меняет существующие колонки и constraints. Поэтому совместимость подтверждена только для осмотренного локального volume/current state; при иной старой схеме приложение не гарантирует upgrade. Автоматический DDL при startup делает изменение повторяемым для создания новых таблиц, но это не версионированная migration/recovery strategy. Перед изменением схемы существующего volume нужны backup, restore check и изолированная проверка DDL; в рамках текущего этапа volume не менялся.

2026-11-30 compatibility check (isolated PostgreSQL, no copied user rows): recreated the 13-table committed pre-consent schema from revision `ee69ee3f4d095f5590524d5a416afc1db6e1620a`, then ran current `create_all` and startup RBAC SQL. Existing columns, indexes, unique/check constraints and foreign keys were unchanged; `research_consents` was the only newly created ORM table, and startup SQL added the expected `users.subscription_tier`. All current metadata columns were present afterward. This reproduces that committed baseline only; it does not prove compatibility with arbitrary older or manually altered volumes and is not a substitute for versioned migrations.

Deletion lifecycle: deleting a user row cascades structured `ai_feedback`, chat and RBAC rows; product events and research sessions use `SET NULL` for `user_id`, while `anonymous_id` can remain. Isolated PostgreSQL test TC-32 verified feedback/chat/RBAC deletion and product-event `SET NULL` without changing another user's rows. The current browser research flow stores research sessions with `user_id=NULL`; those pseudonymous rows are not tied to account deletion. `experiment_assignments` and hashed consent rows are not FK-linked and remain until retention expiry. There is no self-service delete-account/data endpoint in the current API. This is a product decision before an external pilot, not a claim that deleting an account erases all associated telemetry.

## Целостность и жизненный цикл

SQLAlchemy repositories открывают короткие сессии на операцию. Chat и RBAC-зависимости удаляются каскадно. Допустимые значения профиля проверяются Pydantic, но не закреплены DB CHECK-ограничениями. Payload анализа хранится JSON-строкой, поэтому его структура контролируется приложением, не PostgreSQL JSON schema.

## GAP

- `seed_rbac.ensure_user_subscription_column()` добавляет физическую колонку `users.subscription_tier`, но ORM `UserModel` её не описывает и приложение не использует.
- Alembic/migrations отсутствуют; `create_all` не управляет эволюцией существующих колонок.
- Нет DB-ограничения на единственную default chat session владельца.
- Refresh token хранится в открытом виде; компрометация БД позволяет использовать его до истечения/отзыва.
- В проверенном persistent Docker volume осталась таблица `files` (9 полей, включая `owner_id`, `chat_id`, `object_key`), которой нет в текущих ORM-моделях и API. Это след прежней версии схемы, а не функция текущего MVP.

Связанные документы: [архитектура](architecture.md), [API](api.md), [требования](requirements.md).
