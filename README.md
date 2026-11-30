# FinPulse

Локальный full-stack MVP для чтения российских финансовых новостей и объяснения возможных рыночных последствий. FinPulse — учебный продуктовый и инженерный кейс; это не инвестиционная рекомендация и не production-сервис.

## Пользовательская задача

Новости часто требуют времени и специальных знаний, чтобы отделить сообщённые факты от интерпретации. FinPulse объединяет публичные новости, котировки и AI-пояснения в одном интерфейсе и показывает ограничения исходных данных.

## Возможности

- Публичная RSS-лента новостей российских финансовых рынков с фильтрами и источниками.
- Краткое резюме, факты, возможное значение для рынка и риски; при сбое или неполном JSON от GigaChat используется rules-based fallback.
- Котировки выбранных бумаг через MOEX ISS с явно обозначенным fallback при недоступности источника.
- Локальный AI-чат на Ollama с историей пользователя и настройками его инвестиционного профиля.
- Регистрация, профиль, JWT-аутентификация и RBAC.
- Ограниченная продуктовая telemetry и dashboard с разрешением `product_analytics:read`.
- Добровольный research-сценарий с отдельным псевдонимным browser ID и стабильным вариантом задания. Это пилотная инфраструктура: фактических результатов исследования пока нет.

## AI и данные

GigaChat может анализировать публичные новости; включение зависит от конфигурации. Ollama обслуживает чат локально. Внешние AI-вызовы из браузера не выполняются. Структурная проверка JSON и fallback не подтверждают фактическую точность модели; AI Evaluation пока описана как методика, но не проводилась. Не отправляйте в чат пароли, токены, банковские реквизиты или содержимое личных финансовых операций.

Research telemetry начинается только после явного согласия. Исследовательские записи имеют 90-дневный продуктовый срок актуальности; физическая очистка выполняется ежедневным циклом при работающем backend и запускается после восстановления. После потери browser-local research ID и кода удаления прежние псевдонимные записи нельзя надёжно сопоставить с участником; fingerprinting не используется. Срок хранения не является заявлением о правовом требовании.

## Архитектура и технологии

```text
React + TypeScript → Nginx / FastAPI → application use cases → SQLAlchemy / PostgreSQL
                                              ├─ RSS + MOEX ISS
                                              ├─ GigaChat (news, optional)
                                              └─ Ollama (chat, local)
```

| Область | Технологии |
|---|---|
| Frontend | React, TypeScript, Vite, Tailwind, Vitest, Playwright |
| Backend | Python, FastAPI, Pydantic, SQLAlchemy, pytest |
| AI | GigaChat API для новостей, Ollama для чата, rules-based fallback |
| Данные и инфраструктура | PostgreSQL, RSS, MOEX ISS, Docker Compose, Nginx, GitHub Actions |

Код backend разделён на presentation, application/domain и infrastructure. PostgreSQL-схема сейчас создаётся через SQLAlchemy `create_all`; versioned migrations нет.

## Запуск

Нужны Docker Desktop и Docker Compose. Пример окружения содержит placeholders:

```bash
cp .env.example .env
# Задайте локальные POSTGRES_PASSWORD и SECRET_KEY в .env
docker compose up -d --build
```

Откройте `http://localhost:3000`; Swagger доступен на `http://localhost:3000/api/docs`. Первый запуск может ждать загрузку локальной модели Ollama. Для GigaChat задайте ключ только в локальном `.env`; без него публичная лента использует rules fallback.

## Проверки

```bash
docker compose exec -T backend flake8 app tests
docker compose exec -T backend pytest
docker compose config --quiet
cd frontend && npm ci && npm run check && npm run build
```

Playwright E2E используют mock API-контракты и проверяют UI-потоки, не реальную backend persistence. PostgreSQL integration suite требует отдельную тестовую БД. GitHub Actions описан в [CI workflow](.github/workflows/ci.yml); README не утверждает, что конкретный запуск CI прошёл.

## Продуктовый кейс и материалы

- [Product case study](docs/portfolio/product-case-study.md)
- [Product discovery и гипотезы](docs/product/)
- [Requirements](docs/requirements.md) · [Acceptance criteria](docs/acceptance-criteria.md) · [Traceability](docs/traceability-matrix.md)
- [Architecture](docs/architecture.md) · [API](docs/api.md) · [Data model](docs/data-model.md)
- [Test cases](docs/test-cases.md) · [CI/CD](docs/ci-cd.md)
- [AI evaluation plan — not executed](analytics/ai_evaluation/README.md)
- [Synthetic A/B learning data — not participant results](analytics/experiments/ai_summary_impact/README.md)
- [Demo scenario](docs/portfolio/demo-scenario.md) · [Interview guide](docs/portfolio/interview-guide.md)

## Ограничения MVP

- AI-тексты требуют независимой проверки по источникам; citations и автоматическая оценка factuality не реализованы.
- Список котировок ограничен выбранными тикерами; свежесть и торговый статус требуют продуктовых правил.
- Удаление отдельного AI feedback доступно владельцу; self-service удаления аккаунта нет.
- JWT access и refresh хранятся в browser `localStorage`; refresh token хранится в базе.
- Лимитирование запросов к внешним моделям ограничено процессом backend; это не распределённая защита.
- Нет versioned database migrations, production deployment, мониторинга и доказанной AI Evaluation.
