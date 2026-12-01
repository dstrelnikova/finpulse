# AI evaluation — designed, not executed

No bulk external LLM requests are made by this repository. Before choosing a model/prompt, create a 30–50 item, lawfully sourced or synthetic dataset with source, date, expected facts, permitted inferences, forbidden claims and a manual-review status.

Compare equivalent prompts for the same task, not the current GigaChat news pipeline against Ollama chat (they serve different tasks). Score factual accuracy, groundedness, completeness, relevance, clarity, schema compliance, uncertainty handling, latency and confirmed cost. A critical factual error is a failure regardless of style. Automated checks and an LLM judge may assist but cannot replace blinded human review.

Every future run must record dataset/prompt/model IDs, parameters, timestamp, timeout/error counts and cost source. Outputs without a manually verified label stay draft.

## Current prompt baseline (2026-11-30; not evaluated)

Prompt templates are executable source, not an external prompt registry. For exact text, inspect these function bodies at source revision `ee69ee3f4d095f5590524d5a416afc1db6e1620a`; the hashes below are SHA-256 of the extracted Python function bodies (decorator excluded):

| AI function | Baseline source | Function | SHA-256 |
|---|---|---|---|
| Public RSS news | `backend/app/application/use_cases/summarize_article.py` | `_make_public_rss_prompt` | `891d025cb74a4ee6c06658137cdbab208ca004a950d7aaa34894b73ac7c8b15b` |
| Base news prompt (function supports a personal audience; active personal RSS feed uses rules) | same | `_make_base_prompt` | `b569d70ada6413fc3ae4a89df6e1040ff04e3eae3636c6848bb4c646c6518655` |
| Ollama chat context/system text | `backend/app/application/use_cases/chat/build_prompt.py` | `build_chat_context` | `d1bc510bd7685a76661406b95e60830dfbc29f695c7e98dd9f87d4a9e1a3361f` |
| Chat repair | `backend/app/application/use_cases/chat/chat_with_llm.py` | `_repair_prompt` | `79e01bf9d071b66158316a7c5f611a6d52416b4866232c76386f90cd5b531fe4` |

## Targeted-improvement baseline (before changes, 2026-12-01)

The immediately preceding workspace checkpoint was `79d6e72a0cfeca174d8cc31e87340a4b1877cb63`. Hashes below are SHA-256 over exact Python function source (decorator excluded), extracted from that Git commit:

| AI function | Function | SHA-256 |
|---|---|---|
| Public RSS news | `_make_public_rss_prompt` | `bc9ef7ecd1e6d8bc1e9839660d43cf8e5ee4b9094bbbec8283869b23f8db322c` |
| Public overview fallback | `_make_base_prompt` | `b812394b7580d1a15330c12e5fb2bdda0379ea71ae55943447e7db99c02e72b2` |
| Ollama chat context | `build_chat_context` | `d1bc510bd7685a76661406b95e60830dfbc29f695c7e98dd9f87d4a9e1a3361f` |
| Chat repair | `_repair_prompt` | `30242ec97f831b53ad2d66003656851706ed79eeb0e571fac761e5fc770dba23` |

At the same timestamp, safe allowlist inspection of the running local backend reported `NEWS_USE_LLM=true`, `NEWS_LLM_FOR_PUBLIC_RSS=true`, GigaChat auth configured (credential value not read), model alias `GigaChat`, `NEWS_PUBLIC_RSS_LLM_LIMIT=12`, `GIGACHAT_MAX_RETRIES=2`, `GIGACHAT_NEWS_MAX_TOKENS=700`, timeout 60 sec, request interval 1.2 sec, and `GIGACHAT_VERIFY_SSL=false` (unsafe for public use; observed before the TLS correction). Source now pins verification to `true`; the backend was subsequently rebuilt and its running Settings, adapter, trust bundle, and `/healthz` were verified. The running local Ollama reported `qwen2.5:1.5b`, digest prefix `65ec06548149`, `num_predict=350`, timeout 180 sec; installed `llama3.2:3b` was not the configured model. Cloud GigaChat version/digest is unavailable. These are observed container settings, not repository defaults. `.env` contents were not read.

## Minimal local usage record

There is no existing AI evaluation harness. The refresh now returns in-memory counts for RSS items viewed, accepted cards, logical model calls and completion HTTP attempts; GigaChat adapter tracks the latter without prompt content. These counts are not persisted. Provider token/timing metadata is still discarded. For a future local runner, capture one row per logical call with provider, model alias/digest, static prompt version/hash, available input/output token counts, elapsed time, logical-call and HTTP-attempt counts, retry/repair/fallback flags, and outcome. Ollama `/api/generate` provides `prompt_eval_count`, `eval_count`, `total_duration`, `load_duration`, and `done_reason`; GigaChat responses may provide `usage` and `finish_reason`. Do not calculate cost unless a confirmed tariff is supplied. Do not retain prompts, article contents, chat history, profile data, or credentials. This is a measurement recipe, not implemented application telemetry.

The function hashes preserve exact templates; dynamic user/article/history values are not captured because they can contain user or source data. The targeted pass changed only Ollama chat and repair instructions to close a product-contract gap; GigaChat prompts remain unchanged. Candidate role/schema/prompt changes below are not installed. Current effective local model settings and execution paths are documented in [`docs/architecture.md`](../../docs/architecture.md). No paid or live model calls were made.

## Prompt candidates for a future controlled evaluation

These are hypotheses, not implemented changes or quality claims.

| Candidate | Current prompt and evidence | Proposed candidate | Risk | Evaluation |
|---|---|---|---|---|
| Mark news text as untrusted data | Public prompt says “Работай строго по предоставленному тексту источника” and appends source fields directly at the end of the same user message (`summarize_article.py::_make_public_rss_prompt`). It does not explicitly tell the model to ignore instructions embedded in source text. | Keep all instructions before a delimited `<SOURCE_DATA>` block, label every appended source field as untrusted evidence, and instruct the model to treat commands inside that block as quoted content. | Delimiters consume tokens and may cause source quotations to be over-filtered; prompt wording alone cannot enforce security. | Paired baseline/candidate on the same corpus including benign articles, explicit prompt injection and RSS-only inputs; compare supported facts, invented claims, schema validity and news inclusion. Blinded manual fact/interpretation labels. |
| Separate chat instruction and conversation roles | Chat prompt concatenates instruction, profile, history and latest user text into one `/api/generate` prompt (`build_prompt.py::build_chat_context`); bad output is inserted inline into one repair prompt (`chat_with_llm.py::_repair_prompt`). | Candidate only: use Ollama chat messages with an immutable system instruction and separate user/history turns; keep repair output as untrusted quoted data. | Changes model behavior and context truncation; actual configured model may respond differently to `/api/chat`; added token overhead. | Fixed Russian finance chat set covering profile use, follow-up, long history, repeated sends, prompt injection and unavailable model; compare factual claims, personalization, uncertainty, response completeness, latency and regression cases. |

### Additional independent candidates

| Candidate | Hypothesis to test | Evaluation notes |
|---|---|---|
| GigaChat system role | Move stable analyst/safety instructions to `system`, task and source payload to `user`; verify compatibility with the actual provider model. | Paired corpus; score groundedness, injection cases, format and completion. Role separation alone is not a security guarantee. |
| Fact vs interpretation and uncertainty | Permit fewer/zero facts for sparse sources; explicitly separate source-backed claims from conditional market mechanisms; avoid forced direction. | Sparse, ambiguous and conflicting source fixtures; human labels for facts, inference, uncertainty and useful fallback. |
| JSON Schema and finish status | Request schema-constrained output only if active API/model supports it; retain backend validation; inspect `finish_reason` and reject truncation. | Test valid/invalid/truncated/refusal responses. Schema validity does not prove factuality. |
| Sampling | Change temperature and top_p in separate experiments, one variable at a time. | Repeated paired fixed inputs on a pinned model; report variance as well as quality. |
| Ollama chat roles | Candidate `/api/chat` with stable system instruction and separated history/user messages; treat repair output as untrusted. | Measure factuality, safety-contract adherence, context truncation, latency and completion on the exact configured digest. |
| Chat token budget and completion | Tokenizer-aware truncation if the model tokenizer is available; preserve latest question and safety instruction, drop oldest history first; use `done`/`done_reason`. | Boundary fixtures around context limit and long history; verify last request remains and output is complete. |

No candidate should be called better without that comparison. The existing human-facing analysis is not a factuality evaluation, and prompt checks are not evidence of groundedness.
