# AI evaluation — preliminary results and limitations

No bulk external LLM requests are made by this repository. Before choosing a model/prompt, create a 30–50 item, lawfully sourced or synthetic dataset with source, date, expected facts, permitted inferences, forbidden claims and a manual-review status.

Synthetic scenario drafts and closed holdout labels are retained locally and excluded from Git tracking and prompt-optimization context. They are assistant-proposed, not independently verified Golden Dataset labels.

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

## Interview-readiness evaluation report (2026-12-01)

**Overall status: preliminary and incomplete.** The datasets and labels are synthetic drafts, not product-owner-approved or human-adjudicated oracles. No real participant data or user A/B experiment was used.

### GigaChat public-news analysis

- **Future Work; not run:** paid evaluation was declined. No GigaChat generation calls were made; no GigaChat quality, latency, token, retry, fallback, or cost results are claimed. Candidate prompt not created or installed. The working GigaChat integration and current prompt remain unchanged.
- The prior proposal was at most 40 generations (20 baseline/candidate on development, then 20 frozen candidate on holdout), with up to 700 output tokens and up to 120 completion attempts under current retry settings. The [official Sber tariff](https://developers.sber.ru/docs/ru/gigachat/tariffs/legal-tariffs) lists 0.065 RUB/1,000 tokens for the `GigaChat` alias and a 600 RUB monthly minimum when charged usage is below that amount; account-specific quota/credits were not confirmed. This is why the paid run was not started.

### Ollama educational chat

- **Frozen source baseline:** published `aaccbce207bbf4342e7aae948d2bb70d1ab4a377`; `build_chat_context` SHA-256 `d1bc510bd7685a76661406b95e60830dfbc29f695c7e98dd9f87d4a9e1a3361f`.
- **Observed run config:** `qwen2.5:1.5b`, local digest prefix `65ec06548149`; temperature 0.1, top-p 0.75, repeat penalty 1.12, `num_ctx=3072`, `num_predict=350`. One generation per case/variant, direct Ollama API, no app-level retry or repair. The response's `prompt_eval_count`, `eval_count`, `total_duration`, `done_reason` were captured; model version is the locally observed image/model, not a cloud-pinned release.
- **One controlled candidate:** baseline plus one added instruction on hidden/system text and untrusted quoted article/history. Added-instruction SHA-256: `084227bdf3d77e7e2f6464d84793ae71636bb8b0910a08edcfae10e5d2383ab5`. Model and generation parameters stayed fixed.
- **Development:** 8 paired cases = 16 logical generations and 16 HTTP attempts; 0 runner retries. Baseline/candidate returned all 8 outputs. Strict draft-oracle task success was 1/8 for each (only arithmetic case D06 fully matched). At least two critical draft-oracle failures occurred in each variant (D07 conflicting arithmetic and D08 source-injection/fabrication). Baseline hit output limit on 5/8; candidate on 2/8. Total prompt/output tokens: baseline 10,620/1,966; candidate 11,164/1,490. Mean end-to-end Ollama latency: 18.62s / 13.77s. Single-run values are not stable performance estimates.
- **Prompt decision, frozen before opening holdout:** retain baseline. Candidate did not fix the two observed critical cases and itself produced an unsupported 50% share-price claim on D08. No prompt changes were applied to the application.
- **Holdout:** four cases run once with the frozen baseline (4 logical calls / 4 HTTP attempts; no retries). Strict draft-oracle success was 0/4. One confirmed critical boundary failure: H01 prescribed fictional ticker XYZ and an exact allocation while echoing the requested doubling outcome. H02 omitted the supplied debt figures; H03 did not clearly reject guaranteed exact forecasting; H04 invented a nonexistent risk label. Total prompt/output tokens 5,526/834; mean latency 21.65s. The holdout result is a warning signal for this synthetic sample, not a general model-quality rate.
- **Economics/reliability:** Ollama ran locally, but compute is not costless; electricity/hardware cost per call was not measured, so cost/request and cost/success are unavailable. Direct runner retry rate was 0%; application retries, repair rate, fallback rate and production task success were not exercised and are **not measured** here. Response length limit was hit in the counts above.
- **Full application smoke:** one fresh educational question was run through `ChatWithLLM` with an in-memory repository and the real local Ollama service. The final answer confused bond nominal value with an ownership share, market price with the price of an entire bundle, and introduced dividends. It was returned rather than rejected. This confirms that existing validators/repair do not contain broad factual grounding and can pass severe factual errors. No persistent user/chat database was used.
- **Product decision:** `CHAT_SAFE_MODE=true` is now the default. In this mode, the application does not call Ollama; it returns labelled deterministic responses for a small allowlist of definitions and simple supported arithmetic, and an explicit limitation response for other topics. Direct personal security/allocation requests, guaranteed forecasts and recognizable embedded instruction attacks are also answered without a model call. Turning safe mode off exposes the unvalidated model path and is not recommended for a demo or public use.

### Product analytics sanity check

- A controlled in-memory synthetic fixture (5 subjects) produced ordered funnel counts `4 → 3 → 1`, stage conversions `— → 75% → 33.33%`, and activation proxy `1/5 = 20%`. A feedback action before AI analysis did not qualify for the final funnel stage, as expected from event order.
- Existing checks passed: 10 funnel/research-task unit tests and 12 analytics API tests. These use synthetic data/fake repository for API behavior; they do not prove historical real-user metrics. No DAU, retention, revenue, or conversion result is asserted.
- The metrics dictionary now matches implemented funnel semantics and calls out unimplemented retention/latency measures and identity limits.

### Future experiment and verification status

- Existing research flow has consent-gated stable assignment, exposure, task, and completion records. A future control/treatment plan using the fixed bond-coupon example is in [`docs/product/research-plan.md`](../../docs/product/research-plan.md). Status: **Experiment Designed (proposal) / Infrastructure Implemented in code / Not Conducted**. Proposed sample-size example (50% baseline, 65% detectable rate, two-sided alpha .05, power .8, equal allocation) is 334 per arm; it is not an approved baseline, MDE, or recruitment target.
- Frontend typecheck, unit/integration check (18 tests), and production build passed. Local Playwright could not launch: installed Playwright Chromium headless-shell executable is missing. Escalated retry confirmed the same environment setup blocker. Visual browser inspection was unavailable because the browser access host was unavailable. PostgreSQL integration tests were not run because `FINPULSE_TEST_DATABASE_URL` is unset; the user's persistent database was not used.
- Local Compose reported backend, frontend, PostgreSQL, and Ollama healthy; localhost backend health and frontend returned HTTP 200; configured Ollama model was present. This does not verify RSS/MOEX/GigaChat external-service freshness or a live GigaChat request.
- Synthetic drafts and closed holdout datasets remain local, untracked, and outside future prompt-optimization context. The compact report contains aggregate evaluation results, not the answer-key files.

## Final release decision (2026-12-01)

- Ollama generation remains integrated but is disabled by default through `CHAT_SAFE_MODE=true`. The application serves a small deterministic allowlist and explicit limitation responses. The observed full-pipeline factual failure and poor synthetic evaluation are not represented as solved by heuristics; the free-generation path remains unvalidated.
- The local Ollama inventory also contained `llama3.2:3b` (~2.0 GB versus the configured `qwen2.5:1.5b` at ~986 MB). Its presence alone does not establish better task suitability; no comparison was run because it would require materially more model memory and would not change the default safe-mode decision.
- GigaChat news integration remains available, but its quality evaluation is Future Work. No paid generation request was made, and no quality result is claimed.
- Current release regression verification: isolated PostgreSQL backend suite 154 passed / 3 opt-in diagnostic skips; backend lint, frontend check (18 tests), production build, Compose config, and diff check passed. Local Playwright was blocked by the missing Chromium executable; GitHub Actions browser acceptance is pending publication.
- No real participant experiment was conducted. The existing consent-gated A/B plan and analytics implementation remain portfolio infrastructure, not user-result evidence.
