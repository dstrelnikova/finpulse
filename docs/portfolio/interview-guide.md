# Interview guide

## HR level

FinPulse is an AI-assisted financial-news reader. I designed it to help users get to verified facts and the source faster, then added measurement and a cautious experiment plan rather than claiming AI value without evidence.

## Product level

The primary hypothesis is that structured summaries reduce time to correct comprehension without reducing accuracy. The North Star is weekly users completing a meaningful analysis scenario. A/B assignment is stable per pseudonymous participant; accuracy is a guardrail, so faster completion alone cannot win.

## Engineering level

FastAPI validates an event allowlist and minimal scalar properties, stores idempotent event IDs and exposes only RBAC-protected aggregates. Allocation is deterministic SHA-256 50/50 with a unique experiment/subject constraint. The calculator uses fixed-horizon normal approximations; low counts require a different test. AI output is not accepted merely for being non-empty: factual grounding, schema, uncertainty and latency need an offline evaluation set plus manual review.

## Honest limitations

There are no completed interviews, live experiment results, real AI evaluation runs or revenue. Production needs migrations, retention controls, consent/legal review, monitoring and larger validated samples.
