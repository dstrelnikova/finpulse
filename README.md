# FinPulse

Локальный full-stack MVP для чтения российских финансовых новостей и объяснения возможных рыночных последствий. FinPulse — учебный продуктовый и инженерный кейс; это не инвестиционная рекомендация и не production-сервис.

## Пользовательская задача

Новости часто требуют времени и специальных знаний, чтобы отделить сообщённые факты от интерпретации. FinPulse объединяет публичные новости, котировки и AI-пояснения в одном интерфейсе и показывает ограничения исходных данных.

## Возможности

- Публичная RSS-лента новостей российских финансовых рынков с фильтрами и источниками.
- Краткое резюме, факты, возможное значение для рынка и риски; при сбое или неполном JSON от GigaChat используется rules-based fallback.
- Котировки выбранных бумаг через MOEX ISS с явно обозначенным fallback при недоступности источника.
- Ограниченный безопасный чат: фиксированные определения базовых финансовых понятий и расчёты по введённым числам; генерация Ollama по умолчанию отключена.
- Регистрация, профиль, JWT-аутентификация и RBAC.
- Ограниченная продуктовая telemetry и dashboard с разрешением `product_analytics:read`.
- Добровольный research-сценарий с отдельным псевдонимным browser ID и стабильным вариантом задания. Это пилотная инфраструктура: фактических результатов исследования пока нет.

## AI и данные

GigaChat-интеграция для публичных новостей сохранена; качество генерации не оценено, платные запросы не выполнялись. Ollama-интеграция сохранена, но обнаруженные ответы содержали серьёзные фактические ошибки и проходили текущие проверки. Поэтому `CHAT_SAFE_MODE=true` включён по умолчанию: Ollama не вызывается, доступны только ограниченные детерминированные ответы и расчёты. Отключение safe mode не рекомендуется для демонстрации или публичного использования без отдельной оценки. Предварительная single-run Ollama Evaluation не является human-validated benchmark. Подробности: [AI Evaluation report](analytics/ai_evaluation/README.md). Не отправляйте в чат пароли, токены, банковские реквизиты или содержимое личных финансовых операций.

Research telemetry начинается только после явного согласия. Исследовательские записи имеют 90-дневный продуктовый срок актуальности; физическая очистка выполняется ежедневным циклом при работающем backend и запускается после восстановления. После потери browser-local research ID и кода удаления прежние псевдонимные записи нельзя надёжно сопоставить с участником; fingerprinting не используется. Срок хранения не является заявлением о правовом требовании.

## Product analytics and experiment status

The dashboard reports event-derived funnel proxies and event-level chat outcomes; it does not establish comprehension, retention, or causal impact. No real participant metrics are claimed. A consent-gated A/B experiment using the existing synthetic bond-coupon task is designed but not conducted. See the [metrics dictionary](docs/product/product-metrics.md) and [research plan](docs/product/research-plan.md).

## Архитектура и технологии

```text
React + TypeScript → Nginx / FastAPI → application use cases → SQLAlchemy / PostgreSQL
                                              ├─ RSS + MOEX ISS
                                              ├─ GigaChat (news, optional)
                                              └─ Ollama (integration retained; chat generation off by default)
```

| Область | Технологии |
|---|---|
| Frontend | React, TypeScript, Vite, Tailwind, Vitest, Playwright |
| Backend | Python, FastAPI, Pydantic, SQLAlchemy, pytest |
| AI | GigaChat API для новостей; Ollama integration; default chat safe mode; rules-based news fallback |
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

### Быстрая демонстрация

```bash
docker compose ps
curl -fsS http://localhost:8000/healthz
curl -I http://localhost:3000/
docker compose exec ollama ollama list
```

Покажите публичную ленту, детали и котировки MOEX, затем зарегистрируйте локальный тестовый аккаунт с фиктивными предпочтениями и откройте профиль. В чате покажите только доступное базовое определение или простой расчёт: каждый ответ обозначен как safe-mode ответ без генерации модели. При наличии permission можно показать analytics dashboard. Research flow — только добровольно на помеченном учебном задании. Не используйте личные финансовые данные. Модель `qwen2.5:1.5b` установлена локально, но при safe mode не вызывается. При недоступности GigaChat назовите rules fallback именно fallback, не живой AI-анализ; не запускайте публичный AI-news refresh без согласованного бюджета.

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
- [AI evaluation report — preliminary, partially blocked](analytics/ai_evaluation/README.md)
- [Synthetic A/B learning data — not participant results](analytics/experiments/ai_summary_impact/README.md)
- [Demo scenario](docs/portfolio/demo-scenario.md) · [Interview guide](docs/portfolio/interview-guide.md)

## Ограничения MVP

- AI-тексты требуют независимой проверки по источникам; citations и автоматическая оценка factuality не реализованы.
- Список котировок ограничен выбранными тикерами; свежесть и торговый статус требуют продуктовых правил.
- Удаление отдельного AI feedback доступно владельцу; self-service удаления аккаунта нет.
- JWT access и refresh хранятся в browser `localStorage`; refresh token хранится в базе.
- Лимитирование запросов к внешним моделям ограничено процессом backend; это не распределённая защита.
- Свободная генерация финансового чата отключена по умолчанию после выявленных фактических ошибок. Safe mode не проверяет новости, компании или конкретные бумаги и не должен описываться как AI-анализ.
- Нет versioned database migrations, production deployment, мониторинга и доказанной AI Evaluation.
