# AMLIS v0.4 completion plan

[SPEC] The supplied v0.4 draft defines the target decision workflow, research roster and H1–H10.
[REPO] The terminal release candidate has a single synthetic SPY command, `amlis run`, which trains and
evaluates the ensemble and runs the connected research debate through assurance and the paper desk. See the
[installation and run commands](../README.md#quickstart).

## Terminal release sequence

1. [REPO] Install the wheel and run the synthetic pipeline on Windows or WSL. The terminal displays
   the paper mode, decision timestamp, quant probability, route, agent handoffs, research attempts,
   simulated cost, paper disposition and audit head. The evidence bundle contains the model and tape hashes.
2. [PROPOSED] Finish the research conference by sequencing the remaining synthesis and stress perspectives,
   wiring versioned knowledge and point-in-time memory, and adding bounded analyst parallelism with stable
   output ordering. Verify restart, timeout and quota exhaustion before enabling these roles in the default path.
3. [PROPOSED] Qualify the private SPY feed, corporate actions, point-in-time macros and the locked evaluation
   window. Run the defined comparator study and retain separate results for synthetic and historical samples.
4. [PROPOSED] Install the same release candidate in fresh Windows and Linux environments, verify the pinned
   replay and paper safeguards, and publish the wheel, checksum and release evidence after the applicable checks.

[REPO] For reproducibility, keep the model and snapshot digests, response tape digest and run ID fixed
and use `amlis replay`. A fresh training run can produce a different model hash across numerical environments.

## Remaining work in build order

| Milestone | Implementation | Acceptance evidence |
|---|---|---|
| 1. Reconcile the baseline | Compare the upstream foundation changes and expanded T2.10–T2.13 backlog with the local implementation. Maintain one task map against the v0.4 requirement and identify the release candidate commit. Start with the approved SPY scope. | A reviewable comparison lists conflicts, retained behavior and tests. Every specification item links to a task or an explicitly deferred scope decision. |
| 2. Replay market inputs and schedule events | Build a versioned replay bundle with bars, macro vintages, features and evidence references. Put feed integrity at ingest. Prefetch work ahead of known events using the calendar snapshot. Preserve the scheduled-versus-shock distinction. Validate a licensed SPY feed, then add each approved asset class with its calendar, units, source and limit controls. | Historical revisions and unpublished values cannot change earlier decisions. Calendar tests cover rescheduling, simultaneous events and the release boundary. Re-running the bundle yields the same decisions. |
| 3. Complete research and advisory roles | Run independent analysts in bounded parallel batches. Reserve free API quota before fan-out and return reports in stable role order. Finish the trader synthesis, risky/neutral/safe perspectives and evidence-linked stress challenge. Feed versioned OKF evidence and durable point-in-time reflection into the prompts. Keep the mock path for CI. Qualify free hosted API adapters and pin model IDs, serving endpoints and retry limits. | A reference decision emits typed reports and citations for each applicable role. Timeout, exhaustion and failed grounding produce a bounded fallback. Replay and restart preserve as-of memory and audit links. Provider diversity and persona diversity can be varied independently. |
| 4. Wire the decision pipeline | Compose feed integrity, features, regime, quant, research and routing in the application layer. Connect the four local System 1 heads in advisory shadow mode, with timeout and version checks. Verify evidence, stress the thesis, blend with optional contemporaneous market consensus, and carry an explicit abstention or proposal across deterministic risk and compliance. Record model, input, route and rationale receipts before paper execution. Append later outcomes separately. | A single replay command tests scheduled and unscheduled events, a filled proposal, abstention, veto, restart and a provider outage. Decisions replay from their receipts. Sidecar outages and model outputs cannot bypass risk or compliance. Static routing remains the default until the H7 acceptance gate passes. |
| 5. Qualify models and claims | Freeze the H1–H10 protocols, cutoffs, API quota and zero-fee accounting, comparators and thresholds before opening holdouts. Collect reviewed labels from the system's own logged decisions. Retrain and compare each System 1 head against task baselines and a matched LLM on latency, accuracy, cost and downstream decision quality. Test out-of-distribution, incomplete evidence and adverse regimes. | Every reported result names the decision window, out-of-sample boundary, costs, code and artifact IDs. H7 requires a held-out win and overfit check. H9 requires a fair matched comparison and system-level outcomes. H10 counts missed opportunities. Failed or inconclusive results stay visible in the report. |
| 6. Qualify the release | Exercise service readiness, drift, costs, durable audit recovery, operational timeouts and kill-switch behavior on the same candidate. Check API usage against the free-tier quotas and verify zero billed spend. Run hosted CI, review required protected paths and validate fresh installations before a tier release. Update the README and reports to match the published revision. | Independent review, CI and fresh-install evidence all refer to the release commit. A packaged paper demo reproduces the documented behavior. LIVE remains blocked. |

## Decisions and delivery boundaries

- [REPO] Keep the existing paper safeguards and independent release review. Work is local until publishing is authorized.
- [PROPOSED] Deliver a fully integrated offline SPY replay first. Qualify real SPY data and a hosted model comparison before expanding to FX, bonds, metals and crypto.
- [UNKNOWN] Real feed permissions, acceptance thresholds, and the final release integration target still require confirmation. The offline build can continue with frozen local fixtures.
- [SPEC] The roadmap calls for LLM-written rationale text. [REPO] The paper ledger currently uses controlled reason codes. [PROPOSED] Retain the deterministic rationale as the authoritative record and test any model-written explanation as separately attributable advisory text.

## Phase 0.2 free hosted model pool

Use hosted research inference on free-tier accounts, with a **$0 API spend cap**. Market-data permissions and fees are separate.

See the [draft study protocol](free-hosted-study-protocol.md) for dated provider sources, quota estimates, matched-arm rules and data-handling tiers.

- [PROPOSED] GroqCloud Free with `openai/gpt-oss-120b`. [Rate limits](https://console.groq.com/docs/rate-limits) · [Billing](https://console.groq.com/docs/billing-faqs) · [Data handling](https://console.groq.com/docs/your-data)
- [REPO] Groq Free with `qwen/qwen3.8-27b` is the exploratory replacement for Cloudflare. It uses the same Groq account as the primary model. [Model](https://console.groq.com/docs/model/qwen/qwen3.8-27b) · [Rate limits](https://console.groq.com/docs/rate-limits)
- [PROPOSED] OpenRouter Free with `nvidia/nemotron-3-ultra-550b-a55b:free`. Free variants share a 50-request daily cap on an unfunded account. [Model](https://openrouter.ai/nvidia/nemotron-3-ultra-550b-a55b:free) · [Free quota](https://openrouter.ai/collections/free-models/) · [Privacy](https://openrouter.ai/privacy)

[PROPOSED] Use free-only accounts or projects with billing disabled and allowlist exact zero-priced model IDs and serving endpoints. Disable paid and model fallback. Suspend the affected arm on quota exhaustion, endpoint changes or ambiguous pricing. Count retries against quota. Start with synthetic prompts. Require permission under both the market-data license and the serving provider's terms before transmitting real or derived inputs.

[PROPOSED] Before freeze, verify account access, published training and knowledge cutoffs, model identity and provider retention. Recalculate validation and holdout eligibility. Run a synthetic smoke to record calls, tokens, latency and billed spend. Save permitted responses and replay offline with the same run ID and ledger head. For H2, verify distinct serving providers at equal call count. For H4 and H9, report dollar cost and mark percentage fee reductions as undefined at a zero baseline. Freeze any substitute metric separately before evaluation.

[UNKNOWN] Account-level access, exact quotas, cutoff eligibility and hosted replay evidence remain unverified.

## Evidence already available

[REPO] See the [engineering report](report/README.md), [H1–H5 definitions and evidence gaps](report/h1-h5.md), [H6–H10 verdicts](report/h6-h10.md) and [System 1 training evidence](benchmarks/tier7-h9.md).

### Scheduled-event prefetch preview

[REPO] The CLI can preview the known upcoming schedules for a research mode. Pass a CSV with the existing calendar schema, an explicit as-of timestamp and a positive lead window.

```powershell
amlis paper route --coordination full_debate --calendar-csv data/calendar.csv `
  --as-of 2026-01-05T12:00:00Z --lead-minutes 30
```

[REPO] The preview uses the latest visible vintage per event and returns events strictly after the cutoff and up to the lead boundary. It emits only schedule metadata. Executing the resulting prefetch jobs belongs to the integrated replay.
