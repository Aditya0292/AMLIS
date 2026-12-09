# Free hosted research study draft

[PROPOSED] This draft applies to the hosted research arms. It needs account qualification and guide review before protocol freeze.

## Provider manifest

Public sources retrieved on 2026-12-06. [UNKNOWN] Account quotas, serving revisions and actual invoicing require verification with free-only credentials.

| Candidate API model | Published free limits | Knowledge and training cutoffs | Data handling sources |
| --- | --- | --- | --- |
| Groq `openai/gpt-oss-120b` | 30 requests/min, 1,000/day, 8,000 tokens/min, 200,000/day. [Quota and model ID](https://console.groq.com/docs/rate-limits) | Knowledge 2024-06-01. Separate final training-data cutoff [UNKNOWN]. [OpenAI model documentation](https://developers.openai.com/api/docs/models/gpt-oss-120b) · [Model card](https://cdn.openai.com/pdf/419b6906-9da6-406c-a19d-1bb078ac7637/oai_gpt-oss_model_card.pdf) | Verify account retention controls and permitted prompt classes. [Policies](https://console.groq.com/docs/policies) · [Retention](https://console.groq.com/docs/your-data) · [Billing](https://console.groq.com/docs/billing-faqs) |
| Groq `qwen/qwen3.8-27b` | Advertised free limits of 30 requests/min, 1,000/day, 8,000 tokens/min and 200,000/day. Verify the shared account limits before scheduling. [Model](https://console.groq.com/docs/model/qwen/qwen3.8-27b) · [Rate limits](https://console.groq.com/docs/rate-limits) | Knowledge and final training-data cutoffs [UNKNOWN]. The publisher lists Apache 2.0 for the open weights, checked 2026-12-06. [Publisher model card](https://huggingface.co/Qwen/Qwen3.8-27B) | Same Groq account as GPT-OSS 120B. [Retention](https://console.groq.com/docs/your-data) |
| OpenRouter `nvidia/nemotron-3-ultra-550b-a55b:free` | Shared unfunded limits of 20 requests/min and 50/day, including failed attempts. Endpoint token quotas [UNKNOWN]. [Model ID](https://openrouter.ai/nvidia/nemotron-3-ultra-550b-a55b:free) · [Quota](https://openrouter.ai/collections/free-models/) | Pretraining September 2025 and post-training May 2026. Separate knowledge cutoff [UNKNOWN]. [NVIDIA model card](https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Ultra-550B-A55B-NVFP4) | Prompts pass to the serving provider. Record the exact endpoint and its applicable retention and training policies. [OpenRouter terms](https://openrouter.ai/terms) · [Privacy](https://openrouter.ai/privacy) |

## Study window and preregistration

[PROPOSED] The primary hosted pilot uses only Groq GPT-OSS 120B, with a fixed role allocation across single, vote and debate. Groq/Qwen and OpenRouter/Nemotron are exploratory and synthetic-only until they qualify for a separately reviewed study. Provider-diversity claims are outside the primary pilot.

- OpenAI confirms June 1, 2024 as the GPT-OSS 120B knowledge cutoff. The model card does not establish a separate final post-training data date. [Official model page](https://developers.openai.com/api/docs/models/gpt-oss-120b) · [Model card](https://deploymentsafety.openai.com/gpt-oss/preparedness-framework)
- [REPO] Groq/Qwen replaces Cloudflare/GLM in the exploratory pool. One synthetic live response recorded and replayed to the same ledger head. [UNKNOWN] Exact checkpoint cutoffs and AMLIS report quality beyond the smoke. Compare valid report rate, latency and quota use under the same prompts before ranking the model.
- Meta lists December 2023 for both knowledge and pretraining of Llama 3.2 3B Instruct. Final post-training date [UNKNOWN]. Track this only as a possible separately approved offline control, with a pinned local artifact and applicable license. [Meta model card](https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct)
- NVIDIA lists September 2025 pretraining and May 2026 post-training for Nemotron 3 Ultra. Using month-end plus 30 days gives June 30, 2026 as a lower bound. From that date through December 4 there were 111 scheduled NYSE sessions, before label availability, data eligibility and matched completion checks. [NVIDIA model card](https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Ultra-550B-A55B-NVFP4) · [NYSE calendar](https://www.nyse.com/trade/hours-calendars)

[PROPOSED] Proposed pilot window is September 4, 2025 through November 30, 2026, inclusive of label availability. The official August 5, 2025 release of the original GPT-OSS 120B weights is a conservative bound in lieu of a final training-data date. Add 30 calendar days and verify Groq serves the original checkpoint without later training before freezing. If identity cannot be verified, keep the hosted pilot exploratory and reopen the window decision. The date range supplies the all-test sampling frame. Fit or tune nothing on it. Report paper-forward results separately. [OpenAI release, retrieved 2026-12-06](https://openai.com/index/introducing-gpt-oss/)

[PROPOSED] Predeclare Groq GPT-OSS 120B as the fixed single-LLM comparator based on the published model capabilities and quota. Its ranking on AMLIS is unmeasured. Run synthetic fixtures for schema and quota qualification. Before any real-data call, freeze the exact prompt bundle, model-to-role mapping, randomness settings, token budgets, prediction timestamp and forecast-to-score mapping in the reviewed protocol. The draft starts from the role instructions in [research.yaml](../libs/config/defaults/research.yaml), Git blob `a29d6d72d97609e344f87cfa9f6e86a8c061bfe5`, with the shared instruction “Use only the evidence available at the decision timestamp. Cite supplied evidence IDs. Return the requested structured report. If evidence is insufficient, take a neutral stance.” Confirm the hosted adapters apply the approved prompt bundle before it is frozen.

## Quota and comparison rules

[REPO] The mock SPY benchmark generated 85 single, 255 vote and 1,020 debate attempts over 85 synthetic decisions per arm. That is 1, 3 and 12 attempts per decision, respectively. OOS boundary was 2025-01-17 UTC, with synthetic executions from 2025-01-20 to 2025-05-19 UTC, 5 bps per side, and zero slippage, dividends and cash yield. These are fixture counts.

[PROPOSED] Planning example for 100 eligible decisions with all traffic on one free endpoint uses 100, 300 and 1,200 attempts respectively, excluding extra retry load. That adds up to a request-only floor of 32 OpenRouter quota days or 2 Groq quota days. On Groq, 200,000 tokens/day can raise the floor. For each endpoint, compute the maximum of the ceiling of attempts divided by usable daily requests and the ceiling of tokens divided by usable daily tokens for each enforced token budget. Schedule within minute limits as well. Use account quotas and the smoke measurements, including retries, before freezing the schedule.

[PROPOSED] Run single and vote on the 100 preselected decisions. Run debate on the 25 pinned subset dates. That scenario needs 700 attempts and at least 14 OpenRouter quota days if all calls use that endpoint. Compare debate with single and vote using the same subset. Freeze a fixed common data-only prompt budget and output limit after synthetic testing, and record the exact values and handling of reasoning tokens. Reject over-budget prompts before calling any arm for that decision.

[PROPOSED] Finish every scheduled arm for a decision before starting another. Reserve sufficient quota for the whole decision, counting worst-case retries. Stop all scheduled arms together when a quota, endpoint or billing check fails. Record incomplete decisions, and keep the primary comparison to the completed matched set. Freeze the order, subset, stopping rules and minimum sample size before the first real-data call.

## Calendar draw and quant embargo

[REPO] The sampler reads dates only. It draws 100 decisions using seed `2026120601` and 25 debate dates from those decisions using seed `2026120602`. Allow three exchange sessions between decision indices. A forecast at close t is labelled using the t+1 and t+2 closes, and the final two sessions are reserved for labels. The calendar draw counts early-close sessions. [Sampler](benchmarks/pilot_sample.py) · [2025 NYSE calendar](https://www.nyse.com/publicdocs/ICE_NYSE_2025_Yearly_Trading_Calendar.pdf) · [2026 NYSE calendar](https://www.nyse.com/publicdocs/nyse/ICE_NYSE_2026_Yearly_Trading_Calendar.pdf)

[PROPOSED] Provisional calendar-only hashes, produced before any provider call or access to market outcomes. Each file is ASCII with one ISO date per line and LF endings.

| Manifest | Count | SHA-256 |
| --- | ---: | --- |
| NYSE sessions | 312 | `882a3967b96d55c373e4cad202480a85e472b18e5d2ecf93cae00544ba03e934` |
| Single and vote dates | 100 | `d09c1750b87295264b3afe18729af2af6d6ebc68293c91d472c6c33ab38a1ef4` |
| Debate subset | 25 | `a3594906f3efa8b0d0b8cc9cdd1d40312009ded51b5a6a1d12531b8916bebe6b` |

[PROPOSED] Validate these dates against point-in-time input availability before freeze. Log ineligible or incomplete decisions and do not replace them after observing outputs. Train, calibrate and tune the quant model before the test with a two-session embargo. Every training label must be knowable before the first test decision, and feature construction for each test date uses its own as-of cutoff.

## Expected precision

[PROPOSED] Treat the study as an estimation pilot. The primary contrast is vote minus single in mean daily Brier loss on matched decisions. Debate minus vote is descriptive on the pinned subset. Use 95% paired moving-block bootstrap intervals with chronological blocks of five completed sampled decisions. A primary interval overlapping zero is inconclusive. The five-decision block is a planning choice, and the interval is least informative on the small debate subset. Confirm the forecast-to-score mapping and any minimum practical effect with the guide before freeze. The broader H1–H10 agenda remains outside this pilot. The planning scenarios below assume a paired daily Brier-loss difference with standard deviation 0.10, 80% power, a two-sided 5% test, and a normal approximation. The serial-dependence scenario uses an AR(1) lag-one correlation of 0.30. Approximate detectable effect is `(1.96 + 0.8416) × 0.10 / sqrt(n_eff)`, where `n_eff = n` for independence and `n_eff ≈ n × (1 − 0.30) / (1 + 0.30)` otherwise.

| Completed paired decisions | Detectable Brier difference, independence | Detectable Brier difference, serial dependence |
| --- | ---: | ---: |
| 25 | 0.056 | 0.076 |
| 50 | 0.040 | 0.054 |
| 100 | 0.028 | 0.038 |

These are conditional planning illustrations. No real window has been scored. The figures apply to forecast loss before trading costs, and do not establish power for returns, drawdown, non-inferiority, or rare-event hypotheses.

## Data, replay and results

- [PROPOSED] Tier 1 synthetic inputs are eligible for all qualified free providers.
- [PROPOSED] Tier 2 public derived summaries require permission under the source licence and the serving provider's terms.
- [PROPOSED] Tier 3 licensed material and anything derived from the holdout stay in the controlled offline environment pending written permission. As of 2026-12-10, Massive responded that individual plans are relevant and the published terms control. Use the free plan for a small private SPY ingestion check while the hosted pilot stays synthetic. Reserve training, fine-tuning, distillation and publication for data with the applicable permissions. Historical availability and revisions require separate evidence before a real point-in-time study. [Massive Market Data Terms](https://massive.com/legal/market-data-terms-of-service)
- [PROPOSED] Confirm billing is disabled for each key. Capture one schema-valid synthetic response per exact endpoint, preserve approved response tapes outside Git, and replay with the same explicit run ID and ledger head. Record the endpoint, observed limits and billing evidence. Treat missing account invoice evidence as unverified spend. [Synthetic smoke runner](benchmarks/hosted_provider_smoke.py)
- [REPO] Groq can accept an absent per-response cost after free-only account confirmation and exact model allowlisting. OpenRouter rejects an absent cost and halts. Live synthetic replay passed for both pinned Groq models and OpenRouter. The ignored local `.env` pins `GROQ_EXPLORATORY_MODEL=qwen/qwen3.8-27b`, which the smoke runner reads with `groq --exploratory`.
- [PROPOSED] Report actual billed dollars for H4 and H9. Use request count and metered tokens per matched decision as efficiency proxies. Report latency as indicative with measurement times and timezone, separating queue time and retries where measurable.

## Freeze record

[UNKNOWN] Actual hosted eligibility, observed quotas, written licensing outcome, final hashes for eligible dates, the private holdout file hash, exact scoring threshold and guide review remain open. Record each with its evidence. Send the guide the frozen commit SHA and holdout hash once the guide's address and review are available.
