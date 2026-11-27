# FinPulse product case study

## Context and decision

FinPulse began as a working engineering MVP: public RSS news, structured analysis with LLM/rules fallback, MOEX quotes, authentication and chat. The product gap was measurement: no honest way to tell whether a structured AI card improves understanding. The delivered increment adds privacy-minimised events, an admin-only aggregate overview, deterministic experiment assignment, sample-size planning and an offline synthetic learning case.

## What evidence exists

No user interviews, revenue, production experiment result or model comparison result is claimed. The A/B pilot path and AI-evaluation approach are implemented as measurement infrastructure, but validation with real participants has not been completed. The synthetic case is explicitly simulated.

## Quality and limits

Events reject secrets, emails and message content; the dashboard is protected by RBAC. The DB currently uses `create_all`, so a production rollout requires versioned migrations, an approved retention/deletion policy, consent review and monitored server-side AI latency. See `docs/product/` for the metric framework and roadmap.
