# AI evaluation — designed, not executed

No bulk external LLM requests are made by this repository. Before choosing a model/prompt, create a 30–50 item, lawfully sourced or synthetic dataset with source, date, expected facts, permitted inferences, forbidden claims and a manual-review status.

Compare equivalent prompts for the same task, not the current GigaChat news pipeline against Ollama chat (they serve different tasks). Score factual accuracy, groundedness, completeness, relevance, clarity, schema compliance, uncertainty handling, latency and confirmed cost. A critical factual error is a failure regardless of style. Automated checks and an LLM judge may assist but cannot replace blinded human review.

Every future run must record dataset/prompt/model IDs, parameters, timestamp, timeout/error counts and cost source. Outputs without a manually verified label stay draft.

## Current prompt baseline (2026-11-30; not evaluated)

Prompt templates are executable source, not an external prompt registry. For exact text, inspect these function bodies at source revision `ee69ee3f4d095f5590524d5a416afc1db6e1620a`; the hashes below are SHA-256 of the extracted Python function bodies (decorator excluded):

| AI function | Baseline source | Function | SHA-256 |
|---|---|---|---|
| Public RSS news | `backend/app/application/use_cases/summarize_article.py` | `_make_public_rss_prompt` | `891d025cb74a4ee6c06658137cdbab208ca004a950d7aaa34894b73ac7c8b15b` |
| Personalized news | same | `_make_base_prompt` | `b569d70ada6413fc3ae4a89df6e1040ff04e3eae3636c6848bb4c646c6518655` |
| Ollama chat context/system text | `backend/app/application/use_cases/chat/build_prompt.py` | `build_chat_context` | `d1bc510bd7685a76661406b95e60830dfbc29f695c7e98dd9f87d4a9e1a3361f` |
| Chat repair | `backend/app/application/use_cases/chat/chat_with_llm.py` | `_repair_prompt` | `79e01bf9d071b66158316a7c5f611a6d52416b4866232c76386f90cd5b531fe4` |

The function hashes preserve exact templates; dynamic user/article/history values are not captured because they can contain user or source data. Current prompts were not edited in this engineering pass. Current model parameters and execution paths are documented in [`docs/architecture.md`](../../docs/architecture.md). No paid or live model calls were made.

## Prompt candidates for a future controlled evaluation

These are hypotheses, not implemented changes or quality claims.

| Candidate | Current prompt and evidence | Proposed candidate | Risk | Evaluation |
|---|---|---|---|---|
| Mark news text as untrusted data | Public prompt says “Работай строго по предоставленному тексту источника” and appends source fields directly at the end of the same user message (`summarize_article.py::_make_public_rss_prompt`). It does not explicitly tell the model to ignore instructions embedded in source text. | Keep all instructions before a delimited `<SOURCE_DATA>` block, label every appended source field as untrusted evidence, and instruct the model to treat commands inside that block as quoted content. | Delimiters consume tokens and may cause source quotations to be over-filtered; prompt wording alone cannot enforce security. | Paired baseline/candidate on the same corpus including benign articles, explicit prompt injection and RSS-only inputs; compare supported facts, invented claims, schema validity and news inclusion. Blinded manual fact/interpretation labels. |
| Separate chat instruction and conversation roles | Chat prompt concatenates instruction, profile, history and latest user text into one `/api/generate` prompt (`build_prompt.py::build_chat_context`); bad output is inserted inline into one repair prompt (`chat_with_llm.py::_repair_prompt`). | Candidate only: use Ollama chat messages with an immutable system instruction and separate user/history turns; keep repair output as untrusted quoted data. | Changes model behavior and context truncation; actual configured model may respond differently to `/api/chat`; added token overhead. | Fixed Russian finance chat set covering profile use, follow-up, long history, repeated sends, prompt injection and unavailable model; compare factual claims, personalization, uncertainty, response completeness, latency and regression cases. |

No candidate should be called better without that comparison. The existing human-facing analysis is not a factuality evaluation, and prompt checks are not evidence of groundedness.
