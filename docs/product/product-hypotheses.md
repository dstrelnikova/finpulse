# Product hypotheses and experiment

## Current implementation: FINPULSE-EXP-002

The active UI now uses immutable synthetic task `research-bond-v1`, not live news. Both variants receive the same bond-coupon problem; treatment additionally receives a prewritten, deterministic worked explanation. This is a format/usability prototype, not an evaluation of generated LLM answers or a validated experiment.

The existing `news_slug` database/API field carries the task-version ID for compatibility with existing schema. Start returns material, question, shuffled session-specific option IDs and optional explanation. Completion scores the option against that version; answer text is not persisted. Old news-based sessions are rejected as unsupported versions, rather than rescored against the new task.

Sessions expire after one hour; duplicate completion is rejected under a row lock. The UI prevents concurrent submissions. Repeat participation is restricted per experiment/task/subject as described below. Timing starts on the server at session creation and includes transfer/render/rating time, so it is not yet pure reading/comprehension latency. Exposure is best-effort client telemetry scheduled after content commit; this does not prove human attention.

Participation policy: a repeated start resumes the same active session for the same experiment/task and subject. Completed or expired participation cannot restart (HTTP 409). PostgreSQL advisory transaction locks serialize parallel starts without changing the existing schema. The dashboard includes only EXP-002 research sessions; legacy records remain stored but excluded. Anonymous ID reset or switching to a signed-in identity can still bypass participant deduplication; this is not an anti-fraud guarantee.

The sections below describe the historical EXP-001 design, not the active task.

`FINPULSE-EXP-001 — AI Summary Impact` — отдельный исследовательский сценарий, не изменение основного опыта. Оба варианта видят одинаковый базовый материал и источник; treatment дополнительно видит структурированный AI-разбор.

- H0: среднее время корректного выполнения задания в treatment не меньше контроля.
- H1: среднее время treatment меньше контроля при отсутствии неприемлемого падения точности.
- Primary: completion time для заранее заданного задания.
- Secondary: correct answer, usefulness, completion.
- Guardrails: точность, ошибки фактов, технические ошибки, скорость.

Назначение 50/50 детерминировано SHA-256 от пользователя либо anonymous ID и сохраняется в БД. Экспозицию необходимо регистрировать только после фактического показа варианта. До набора заранее рассчитанной выборки нельзя объявлять победителя.

## Implemented pilot path

`/research/ai-summary` asks for participation, assigns a stable variant, shows the same base material in both variants and adds structured AI analysis only in B. The server derives elapsed time from the stored start and completion timestamps and derives correctness from a fixed answer-option ID without receiving or storing answer text; it stores only correctness and a 1–5 usefulness rating. The admin dashboard labels these records as pilot data.

## Sample size

Для непрерывной метрики: `n/group = 2 * (z(1-alpha/2)+z(power))² * sigma² / MDE²`. Для доли используется двухвыборочное нормальное приближение; при малых ожидаемых частотах нужен Fisher exact test. Alpha, power, baseline, sigma и practically useful MDE задаются до запуска, а не подбираются под результат.
