# Free hosted research study draft

[PROPOSED] This draft applies to the hosted research arms. It needs account qualification and guide review before protocol freeze.

## Provider manifest

Public sources retrieved on 2026-12-06. [UNKNOWN] Account quotas, serving revisions and actual invoicing require verification with free-only credentials.

| Candidate API model | Published free limits | Knowledge and training cutoffs | Data handling sources |
| --- | --- | --- | --- |
| Groq `openai/gpt-oss-120b` | 30 requests/min, 1,000/day, 8,000 tokens/min, 200,000/day. [Quota and model ID](https://console.groq.com/docs/rate-limits) | Knowledge 2024-06-01. Separate final training-data cutoff [UNKNOWN]. [OpenAI model documentation](https://developers.openai.com/api/docs/models/gpt-oss-120b) · [Model card](https://cdn.openai.com/pdf/419b6906-9da6-406c-a19d-1bb078ac7637/oai_gpt-oss_model_card.pdf) | Verify account retention controls and permitted prompt classes. [Policies](https://console.groq.com/docs/policies) · [Retention](https://console.groq.com/docs/your-data) · [Billing](https://console.groq.com/docs/billing-faqs) |
| Gemini `gemini-3.1-flash-lite` | Free standard text usage. Exact active requests and token quotas [UNKNOWN]. Daily request limits reset at midnight Pacific. [Model](https://aistudio.google.com/docs/models/gemini-3.1-flash-lite) · [Pricing](https://aistudio.google.com/docs/pricing#gemini-3.1-flash-lite) · [Quota](https://aistudio.google.com/docs/rate-limits) | Knowledge and final training-data cutoffs [UNKNOWN]. [Model documentation](https://aistudio.google.com/docs/models/gemini-3.1-flash-lite) | Unpaid content may be used to improve Google products. [Unpaid terms](https://aistudio.google.com/docs/terms#unpaid-services) |
| OpenRouter `nvidia/nemotron-3-ultra-550b-a55b:free` | Shared unfunded limits of 20 requests/min and 50/day, including failed attempts. Endpoint token quotas [UNKNOWN]. [Model ID](https://openrouter.ai/nvidia/nemotron-3-ultra-550b-a55b:free) · [Quota](https://openrouter.ai/collections/free-models/) | Pretraining September 2025 and post-training May 2026. Separate knowledge cutoff [UNKNOWN]. [NVIDIA model card](https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Ultra-550B-A55B-NVFP4) | Prompts pass to the serving provider. Record the exact endpoint and its applicable retention and training policies. [OpenRouter terms](https://openrouter.ai/terms) · [Privacy](https://openrouter.ai/privacy) |

## Study window and preregistration

[PROPOSED] Choose option (a) for the draft. Keep Nemotron for synthetic hosted qualification and exclude it from the primary matched arms. The primary hosted candidates are Groq GPT-OSS 120B and Gemini 3.1 Flash-Lite. Each study arm must use only qualified endpoints and a fixed model allocation. If both hosted models cannot qualify, downgrade the corresponding comparison to exploratory or unevaluated. Any alternate design needs review before observing real outcomes.

- OpenAI confirms June 1, 2024 as the GPT-OSS 120B knowledge cutoff. The model card does not establish a separate final post-training data date. [Official model page](https://developers.openai.com/api/docs/models/gpt-oss-120b) · [Model card](https://deploymentsafety.openai.com/gpt-oss/preparedness-framework)
- DeepMind's Gemini 3.1 Flash-Lite card refers to the Gemini 3 Pro training description without giving a date for the Flash-Lite checkpoint. Google's January 2025 guidance in the linked Cloud guide is for Gemini 3 Flash. An exact Flash-Lite cutoff is [UNKNOWN] for study eligibility. [DeepMind card](https://deepmind.google/models/model-cards/gemini-3-1-flash-lite/) · [Cloud guide](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/start/get-started-with-gemini-3)
- Meta lists December 2023 for both knowledge and pretraining of Llama 3.2 3B Instruct. Final post-training date [UNKNOWN]. Track this only as a possible separately approved offline control, with a pinned local artifact and applicable license. [Meta model card](https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct)
- NVIDIA lists September 2025 pretraining and May 2026 post-training for Nemotron 3 Ultra. Using month-end plus 30 days gives June 30, 2026 as a lower bound. From that date through December 4 there were 111 scheduled NYSE sessions, before label availability, data eligibility and matched completion checks. [NVIDIA model card](https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Ultra-550B-A55B-NVFP4) · [NYSE calendar](https://www.nyse.com/trade/hours-calendars)

[PROPOSED] The final start is the latest of the included models' verified knowledge and training cutoffs plus 30 calendar days. Use month-end for month-only cutoffs. An unknown material cutoff leaves the corresponding window unresolved. Use the full eligible locked historical window for the test with no LLM validation split and no tuning against it. Report subsequent paper-forward results separately. The previous validation dates are retired from this draft.

[PROPOSED] Predeclare Groq GPT-OSS 120B as the fixed single-LLM comparator based on the published model capabilities and quota. Its ranking on AMLIS is unmeasured. Run synthetic fixtures for schema and quota qualification. Before any real-data call, freeze the exact prompt bundle, model-to-role mapping, randomness settings, token budgets, prediction timestamp and forecast-to-score mapping in the reviewed protocol. The draft starts from the role instructions in [research.yaml](../libs/config/defaults/research.yaml), Git blob `a29d6d72d97609e344f87cfa9f6e86a8c061bfe5`, with the shared instruction “Use only the evidence available at the decision timestamp. Cite supplied evidence IDs. Return the requested structured report. If evidence is insufficient, take a neutral stance.” Confirm the hosted adapters apply the approved prompt bundle before it is frozen.

## Quota and comparison rules

[REPO] The mock SPY benchmark generated 85 single, 255 vote and 1,020 debate attempts over 85 synthetic decisions per arm. That is 1, 3 and 12 attempts per decision, respectively. OOS boundary was 2025-01-17 UTC, with synthetic executions from 2025-01-20 to 2025-05-19 UTC, 5 bps per side, and zero slippage, dividends and cash yield. These are fixture counts.

[PROPOSED] Planning example for 100 eligible decisions with all traffic on one free endpoint uses 100, 300 and 1,200 attempts respectively, excluding extra retry load. That adds up to a request-only floor of 32 OpenRouter quota days or 2 Groq quota days. On Groq, 200,000 tokens/day can raise the floor. For each endpoint, compute the maximum of the ceiling of attempts divided by usable daily requests and the ceiling of tokens divided by usable daily tokens for each enforced token budget. Schedule within minute limits as well. Use account quotas and the smoke measurements, including retries, before freezing the schedule.

[PROPOSED] Run single and vote on all preselected eligible decisions. Run debate on a reproducible subset of 25 of 100 planned decisions, selected without outcomes and pinned before the first real call. That scenario needs 700 attempts and at least 14 OpenRouter quota days if all calls use that endpoint. Compare debate with single and vote using the same subset. Freeze a fixed common data-only prompt budget and output limit after synthetic testing, and record the exact values and handling of reasoning tokens. Reject over-budget prompts before calling any arm for that decision.

[PROPOSED] Finish every scheduled arm for a decision before starting another. Reserve sufficient quota for the whole decision, counting worst-case retries. Stop all scheduled arms together when a quota, endpoint or billing check fails. Record incomplete decisions, and keep the primary comparison to the completed matched set. Freeze the order, subset, stopping rules and minimum sample size before the first real-data call.

## Expected precision

[PROPOSED] Treat the study as a small matched evaluation and report paired effect sizes and 95% moving-block bootstrap intervals. Preserve inconclusive results. The planning scenarios below assume a paired daily Brier-loss difference with standard deviation 0.10, 80% power, a two-sided 5% test, and a normal approximation. The serial-dependence scenario uses an AR(1) lag-one correlation of 0.30. Approximate detectable effect is `(1.96 + 0.8416) × 0.10 / sqrt(n_eff)`, where `n_eff = n` for independence and `n_eff ≈ n × (1 − 0.30) / (1 + 0.30)` otherwise.

| Completed paired decisions | Detectable Brier difference, independence | Detectable Brier difference, serial dependence |
| --- | ---: | ---: |
| 25 | 0.056 | 0.076 |
| 50 | 0.040 | 0.054 |
| 100 | 0.028 | 0.038 |

These are conditional planning illustrations. No real window has been scored. The figures apply to forecast loss before trading costs, and do not establish power for returns, drawdown, non-inferiority, or rare-event hypotheses.

## Data, replay and results

- [PROPOSED] Tier 1 synthetic inputs are eligible for all qualified free providers.
- [PROPOSED] Tier 2 public derived summaries require permission under the source licence and the serving provider's terms.
- [PROPOSED] Tier 3 licensed material and anything derived from the holdout stay in the controlled offline environment pending written permission. Any offline evaluation must use a separately approved model and protocol. Hosted arms without permission may remain unevaluated on the locked holdout.
- [PROPOSED] Confirm billing is disabled for each key. Capture one schema-valid synthetic response per exact endpoint, preserve approved response tapes outside Git, and replay with the same explicit run ID and ledger head. Record the endpoint, observed limits and billing evidence. Treat missing account invoice evidence as unverified spend.
- [REPO] The adapter tests exercise missing per-response cost. Groq and Gemini can accept an absent field after billing-disabled confirmation and exact model allowlisting. OpenRouter rejects an absent field and halts. Mock transport verifies these paths. Hosted evidence is [UNKNOWN].
- [PROPOSED] Report actual billed dollars for H4 and H9. Use request count and metered tokens per matched decision as efficiency proxies. Report latency as indicative with measurement times and timezone, separating queue time and retries where measurable.
