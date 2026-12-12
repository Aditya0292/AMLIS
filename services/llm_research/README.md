# Research agents

[REPO] Tier 2 covers the LangGraph analysts, debate, model providers and reflection.

## Service boundary

[REPO] Use `libs.contracts` for shared types. Compose calls to separate services in `apps/`.

## Original task map

- T2.1 (Aditya): LangGraph skeleton, multi-provider LLM abstraction, per-call cost tracking
- T2.2 (Aditya): Analysts: technical and fundamental
- T2.3 (Vedant): Analysts: news, economic calendar, event/shock, cross-asset
- T2.4 (Rushikesh): Analysts: sentiment and company news (using the prompt template)
- T2.5 (Vedant): Debate tier: bull, bear, base-case researchers and facilitator
- T2.6 (Aditya): Layered memory (short/mid/long) and reflection step
- T2.8 (Rushikesh): Prompt library and LLM call logging

## Local replay

[REPO] Install the `research` extra and run:

```powershell
amlis report research --arm all --audit artifacts/research.db
```

[REPO] Select `single`, `vote`, or `debate` to run one arm. The benchmark uses the synthetic SPY holdout defined by ADR-0004 and the Tier 1 long/cash ledger. The configured prices meter mock token counts in simulated micro-USD. The run budget applies separately to each arm.

[REPO] The runtime records each authorization, provider attempt, evidence read, validated report and simulated position to the local SQLite audit chain. Call records use a prompt hash. Persist the printed head separately to verify the complete chain later. Use `--disable-research` to exercise the deterministic kill switch.

[REPO] Independent mock replays against fresh ledgers produce the same head with matching inputs and runtime settings. A call ID derives from the replay scope, a per-scope sequence and the prompt hash. Elapsed time is available as INFO telemetry through the `apps.cli.research` logger. [Research audit payload design](../../docs/adr/0010-research-audit-determinism.md)

[REPO] Research context includes only settled outcomes. Tool traces use allowlisted evidence IDs, and calendar and shock inputs use distinct channels. External news, calendar and sentiment feeds are empty in this fixture. The fixture's fundamental proxy is derived from its observable synthetic price data. LangGraph executes a bounded graph with remote tracing disabled.

[REPO] The cache is bounded and process-local. The provider interface supports different named model versions. This benchmark uses synthetic providers and synthetic prices. The free hosted adapter passed separate synthetic smoke calls and pinned response replay. Integrated hosted inference and approved real-data benchmarking remain pending.

## LangGraph handler context

[REPO] The [graph compiler](graph.py) defines named sequential nodes and accumulates typed reports. Cross-service composition is in the [integrated replay handler](../../apps/cli/replay_ensemble.py) and [offline benchmark](../../apps/cli/research.py). The integrated route runs technical, fundamental, calendar, shock, bull, bear, base and facilitator. Its fundamental and calendar evidence channels are empty, and its shock fixture is not interpreted by the mock. The bench and replay construct different debate inputs. The shared [debate conversion](debate.py) retains stance but drops rationale and original citations.

[REPO] The terminal run uses mock capture and deterministic offline replay. Provider schema checks, evidence cutoffs, response hashes and metering are shared. The separate hosted smoke uses the [free-only adapter](free_hosted.py). The compiler explicitly disables LangSmith tracing. The terminal and SQLite audit ledger provide local evidence for the demo.

[PROPOSED] First align role inputs and preserve bounded rationale, citations and availability through the facilitator and assurance. Verify missing evidence, disagreement, time cutoffs and deterministic replay. Then wire one full opt-in synthetic hosted run on zero-billed eligible accounts before expanding the conference. Add trader synthesis, risk perspectives, versioned knowledge, restartable memory and bounded scheduling in that order. Use local observability by default and enable hosted tracing only after verifying zero-cost eligibility and synthetic-only data handling. The [Antigravity handoff](../../ANTIGRAVITY_HANDOFF.md) carries the whole application context, including the terminal, backend, database and release acceptance checks.

## Verification result

[REPO] Synthetic SPY decisions are out of sample from 2025-01-17 at 21:00 UTC. Execution runs from 2025-01-20 through 2025-05-19 at the same UTC time. The fee is 5 basis points per side, with zero slippage, dividends or cash yield.

| Arm | Net return | Max drawdown | Exposure | Simulated micro-USD |
|---|---:|---:|---:|---:|
| Buy-and-hold | 0.62% | 9.73% | 100.00% | 0 |
| Single provider | 4.04% | 5.99% | 56.47% | 3,995 |
| Majority vote | 3.75% | 5.99% | 50.59% | 10,965 |
| Structured debate | 4.04% | 5.99% | 56.47% | 62,719 |

[REPO] The audit verification matched 1,360 mock provider attempts to terminal records and found 255 position records for the three research arms. The benchmark evaluates workflow and simulated economics on a fixture.
