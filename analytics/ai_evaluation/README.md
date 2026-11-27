# AI evaluation — designed, not executed

No bulk external LLM requests are made by this repository. Before choosing a model/prompt, create a 30–50 item, lawfully sourced or synthetic dataset with source, date, expected facts, permitted inferences, forbidden claims and a manual-review status.

Compare equivalent prompts for the same task, not the current GigaChat news pipeline against Ollama chat (they serve different tasks). Score factual accuracy, groundedness, completeness, relevance, clarity, schema compliance, uncertainty handling, latency and confirmed cost. A critical factual error is a failure regardless of style. Automated checks and an LLM judge may assist but cannot replace blinded human review.

Every future run must record dataset/prompt/model IDs, parameters, timestamp, timeout/error counts and cost source. Outputs without a manually verified label stay draft.
