# Free hosted research study draft

[PROPOSED] This draft applies to the hosted research arms. It needs account qualification and guide review before protocol freeze.

## Provider manifest

Public sources retrieved on 2026-12-06. [UNKNOWN] Account quotas, serving revisions and actual invoicing require verification with free-only credentials.

| Candidate API model | Published free limits | Knowledge and training cutoffs | Data handling sources |
| --- | --- | --- | --- |
| Groq `openai/gpt-oss-120b` | 30 requests/min, 1,000/day, 8,000 tokens/min, 200,000/day. [Quota and model ID](https://console.groq.com/docs/rate-limits) | Knowledge 2024-06-01. Separate final training-data cutoff [UNKNOWN]. [OpenAI model documentation](https://developers.openai.com/api/docs/models/gpt-oss-120b) · [Model card](https://cdn.openai.com/pdf/419b6906-9da6-406c-a19d-1bb078ac7637/oai_gpt-oss_model_card.pdf) | Verify account retention controls and permitted prompt classes. [Policies](https://console.groq.com/docs/policies) · [Retention](https://console.groq.com/docs/your-data) · [Billing](https://console.groq.com/docs/billing-faqs) |
| Gemini `gemini-3.1-flash-lite` | Free standard text usage. Exact active requests and token quotas [UNKNOWN]. Daily request limits reset at midnight Pacific. [Model](https://aistudio.google.com/docs/models/gemini-3.1-flash-lite) · [Pricing](https://aistudio.google.com/docs/pricing#gemini-3.1-flash-lite) · [Quota](https://aistudio.google.com/docs/rate-limits) | Knowledge and final training-data cutoffs [UNKNOWN]. [Model documentation](https://aistudio.google.com/docs/models/gemini-3.1-flash-lite) | Unpaid content may be used to improve Google products. [Unpaid terms](https://aistudio.google.com/docs/terms#unpaid-services) |
| OpenRouter `nvidia/nemotron-3-ultra-550b-a55b:free` | Shared unfunded limits of 20 requests/min and 50/day, including failed attempts. Endpoint token quotas [UNKNOWN]. [Model ID](https://openrouter.ai/nvidia/nemotron-3-ultra-550b-a55b:free) · [Quota](https://openrouter.ai/collections/free-models/) | Pretraining September 2025 and post-training May 2026. Separate knowledge cutoff [UNKNOWN]. [NVIDIA model card](https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Ultra-550B-A55B-NVFP4) | Prompts pass to the serving provider. Record the exact endpoint and its applicable retention and training policies. [OpenRouter terms](https://openrouter.ai/terms) · [Privacy](https://openrouter.ai/privacy) |

[PROPOSED] Take the latest of every verified knowledge and training cutoff and add 30 calendar days. Use month-end for month-only cutoffs. Validate and select the comparator on eligible dates before the locked final test. Even before resolving unknowns, Nemotron's May 2026 post-training cutoff moves the earliest pool date to June 30, 2026, so the previous validation window ending February 2026 is ineligible. A substitute model or new windows require a documented protocol revision.

## Quota and comparison rules

[REPO] The mock SPY benchmark generated 85 single, 255 vote and 1,020 debate attempts over 85 synthetic decisions per arm. That is 1, 3 and 12 attempts per decision, respectively. OOS boundary was 2025-01-17 UTC, with synthetic executions from 2025-01-20 to 2025-05-19 UTC, 5 bps per side, and zero slippage, dividends and cash yield. These are fixture counts.

[PROPOSED] Planning example for 100 eligible decisions with all traffic on one free endpoint uses 100, 300 and 1,200 attempts respectively, excluding extra retry load. That adds up to a request-only floor of 32 OpenRouter quota days or 2 Groq quota days. On Groq, 200,000 tokens/day can raise the floor. For each endpoint, compute the maximum of the ceiling of attempts divided by usable daily requests and the ceiling of tokens divided by usable daily tokens for each enforced token budget. Schedule within minute limits as well. Use account quotas and the smoke measurements, including retries, before freezing the schedule.

[PROPOSED] Run single and vote on all preselected eligible decisions. Run debate on a reproducible subset of 25 of 100 planned decisions, selected without outcomes and pinned before the first real call. That scenario needs 700 attempts and at least 14 OpenRouter quota days if all calls use that endpoint. Compare debate with single and vote using the same subset. Freeze a fixed common data-only prompt budget and output limit after synthetic testing, and record the exact values and handling of reasoning tokens. Reject over-budget prompts before calling any arm for that decision.

[PROPOSED] Finish every scheduled arm for a decision before starting another. Reserve sufficient quota for the whole decision, counting worst-case retries. Stop all scheduled arms together when a quota, endpoint or billing check fails. Record incomplete decisions, and keep the primary comparison to the completed matched set. Freeze the order, subset, stopping rules and minimum sample size before the first real-data call.

## Data, replay and results

- [PROPOSED] Tier 1 synthetic inputs are eligible for all qualified free providers.
- [PROPOSED] Tier 2 public derived summaries require permission under the source licence and the serving provider's terms.
- [PROPOSED] Tier 3 licensed material and anything derived from the holdout stay in the controlled offline environment pending written permission. Any offline evaluation must use a separately approved model and protocol. Hosted arms without permission may remain unevaluated on the locked holdout.
- [PROPOSED] Confirm billing is disabled for each key. Capture one schema-valid synthetic response per exact endpoint, preserve approved response tapes outside Git, and replay with the same explicit run ID and ledger head. Record the endpoint, observed limits and billing evidence. Treat missing account invoice evidence as unverified spend.
- [PROPOSED] Report actual billed dollars for H4 and H9. Use request count and metered tokens per matched decision as efficiency proxies. Report latency as indicative with measurement times and timezone, separating queue time and retries where measurable.
