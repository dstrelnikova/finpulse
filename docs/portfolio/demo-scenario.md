# 5–7 minute demo scenario

1. **Problem (0:00–0:45):** explain the unvalidated information-overload hypothesis and the primary segment.
2. **News flow (0:45–2:00):** open the public feed, select a story, show facts/risk/segments and open its source. State that the analysis is informational, not advice.
3. **Measurement (2:00–3:15):** as admin, open Product Analytics; select a period, explain the ordered funnel and why empty/low data is not a result.
4. **Experiment (3:15–4:15):** describe FINPULSE-EXP-002, fixed participant assignment and the planned accuracy guardrail. It is designed but not conducted; do not claim a winner.
5. **Statistics (4:15–5:00):** explain the sample-size calculation and distinguish practical from statistical significance. The assumptions are illustrative, not approved recruitment targets.
6. **AI evaluation (5:00–6:15):** report the preliminary synthetic Ollama result honestly: both prompt variants performed poorly, and one full-pipeline smoke returned a serious factual error. Show the default limited safe chat and its explicit boundary. GigaChat news generation quality remains unevaluated; no paid calls were made.
7. **Limitations and close (6:15–7:00):** explain that there are no validated participant or model-quality results, no production deployment, and no claim that safe-mode heuristics prove factuality.

## Demo preparation

- Start locally using the root README instructions; inspect `docker compose ps` and `/healthz` before the walkthrough.
- In chat, demonstrate a basic bond definition or arithmetic example. The response is deterministic and does not call Ollama while `CHAT_SAFE_MODE=true`.
- Do not trigger public AI-news refresh as a demo action; GigaChat evaluation is Future Work and paid generation was not approved.
- Use only synthetic accounts and data. The research flow is voluntary and must not be presented as completed user research.
