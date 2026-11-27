# Product hypotheses and experiment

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
