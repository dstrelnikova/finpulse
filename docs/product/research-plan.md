# Research plan

Набрать 5–10 потенциальных пользователей из основного сегмента. Не обещать доходность и не собирать лишние персональные данные.

Открытые вопросы: «Как вы сейчас отслеживаете новости?», «Расскажите о последнем сложном разборе», «Как проверяете достоверность?», «В каких условиях доверяете AI?». Не спрашивать «нужен ли вам FinPulse?» как наводящий вопрос.

Usability tasks: найти новость; назвать факты; найти затронутый сегмент; отделить предположение; открыть источник; задать вопрос в чате; оценить ясность. В записи: успех, время, ошибки, цитаты только с согласием. Пилот не даёт статистически достоверных выводов.

## Proposed future A/B experiment — not conducted

**Status:** Experiment Designed (proposal); existing consent-gated assignment, exposure, task, and dashboard code is implemented; no participant experiment has been conducted. Synthetic backend checks include an isolated PostgreSQL integration run; local browser E2E could not start because the Playwright Chromium executable is unavailable. Neither result is participant evidence.

- **Problem / question:** Can a short worked AI explanation help a participant correctly apply a simple bond-coupon example compared with the same material without the explanation?
- **Hypothesis:** Treatment increases the proportion of started sessions with a correct coupon answer. This is a hypothesis, not a result.
- **Control:** Show the synthetic source material and question only.
- **Treatment:** Show the same material and question plus the fixed worked explanation already used by the task. This tests that educational example, not live model quality.
- **Primary metric:** Correct started sessions / all started sessions in each assigned group; an uncompleted session counts as not correct for this intention-to-treat-style task outcome. Compare treatment minus control in percentage points.
- **Secondary metrics:** Task completion rate; completion time among completed sessions; usefulness rating among responses.
- **Guardrails:** Consent and withdrawal remain fail-closed; do not collect free text or financial personal data; track task errors and withdrawals; make no investment-outcome or live-AI-factuality claim.
- **Randomization unit:** Consented pseudonymous research participant (`subject_key`), with stable server-stored hash-parity assignment intended to be approximately 1:1; exact balance is not guaranteed. Do not stitch to account or product IDs.
- **Exposure:** Existing `experiment_exposed` event when the assigned task is shown; assignment or a page load alone is not exposure. Analyze only consented assignments, and audit exposure delivery before launch.
- **Sample size assumptions:** No observed baseline exists. Illustration only: two-sided alpha 0.05, 80% power, 1:1 allocation, baseline 50%, detectable increase to 65% gives approximately 334 participants per arm (668 total) using the existing two-proportion normal approximation. This is not a target until the product owner approves a meaningful MDE and recruitment feasibility. A 5–10 person usability pilot would be exploratory and underpowered for this effect.
- **Duration:** Not set; determine from the approved sample target and realistic recruitment rate before enrolling anyone. Do not extend or stop based on interim significance.
- **Success rule:** Pre-register one primary comparison; call the result directionally positive only if the two-sided 95% confidence interval for the absolute difference excludes zero and no guardrail is materially worse. Current dashboard does not calculate this inference; use the existing sample-size utility plus a reviewed analysis before any decision.
- **Stop rules:** Stop for consent/withdrawal or data-integrity failure, incorrect assignment/exposure, or a material safety issue. Otherwise stop at the preregistered sample or fixed end date; no significance peeking.
- **Analysis:** Intention-to-treat-style denominator of all started, assigned sessions; report counts, absolute difference, 95% interval, missing/outcome completion and sample-ratio check. Show completion-time results among completers as descriptive because conditioning on completion can bias comparison.
- **Risks and limits:** One simple synthetic calculation may have ceiling effects and low external validity; assignment is pseudonymous; exposure delivery is best-effort; treatment is static, not GigaChat; small samples are for usability, not causal inference.

The numeric sample-size illustration is a planning calculation, not product evidence or an approved threshold. Baseline, MDE, duration and recruitment plan require product-owner approval before an experiment.

## Основа для будущего independent Golden Dataset (не запускать на этом этапе)

Для каждого примера фиксировать дату/URL первоисточника, доступный исходный текст, версию модели/промпта, независимую разметку фактов и reviewer rationale. Примеры отбирать до запуска модели; reviewer фиксирует эталон до просмотра ответа модели. Недоступный источник помечать, не восстанавливать его содержание догадкой.

| Dimension | Проверяемое определение | Корректное поведение | Некорректное поведение |
|---|---|---|---|
| News selection | Включение/исключение по релевантности российскому финансовому рынку, дате, достаточности исходного материала, информативности и техническому шуму. Дубликаты исключать только если это отдельно утверждено. | Свежая публикация ЦБ с решением по ставке проходит; служебное сообщение биржи без фактов о рынке не проходит. | Старая новость подана как новая; короткий RSS-анонс принят за достаточный источник; техническое состояние торгов представлено как рыночное событие. |
| Factual correctness | Каждое factual утверждение сверяется с публикацией; отдельно сверяются числа, даты и названия; не допускаются неподтверждённые события. | «Ставка снижена до 16%» только если первоисточник говорит именно 16%. | 16% заменены на 16.5%, перепутана дата либо добавлено отсутствующее решение. |
| Market impact interpretation | Факт отделён от гипотезы о влиянии; rationale следует из фактов и обозначает неопределённость; нет категоричного прогноза или персональной рекомендации. | «Может снизить стоимость заимствований; реакция зависит от ожиданий и следующих решений». | «Акции обязательно вырастут» или выдумана причинная связь, которой нет в источнике. |

Поля будущей записи: `case_id`, источник/time, тема, inclusion label + rationale, атомарные fact spans, числа/date entities, supported/unsupported claims, interpretation label + uncertainty rationale, reviewer и adjudication. Численные пороги качества не утверждены; этот план не означает запуск AI Evaluation.
