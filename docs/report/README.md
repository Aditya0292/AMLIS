# AMLIS engineering and evaluation report

## System scope

[REPO] AMLIS is a local decision-support system. The data plane preserves point-in-time observations. Quant models and research paths produce estimates and evidence. The router selects a bounded research mode. Assurance can abstain, flag or recommend a smaller paper proposal. Deterministic risk and compliance gates decide whether the exact order can fill. The execution gateway blocks LIVE and commits paper fills with their audit records.

## Reproduce the local evidence

1. Install the project with its development extra and run `./check.ps1` on Windows or the equivalent `make check` on Linux. The suite includes a separate leakage run and an overall coverage gate.
2. Run `amlis demo`. The command exercises the offline SPY desk, the persistent kill switch and the LIVE veto. It prints the ledger location and expected head.
3. Pass that path and head to `amlis health`. Add the model port and manifest hash to check a running local advisory.
4. Run the benchmark commands listed in each evidence report. Keep datasets, checkpoints and audit records in ignored local storage.

## Results and evidence

| Area | Source |
|---|---|
| Quant forecasts, calibration and baseline replay | [Tier 1 card](../model_cards/tier1-quant.md) |
| Research comparison and cost accounting | [Research harness](../../services/llm_research/README.md) |
| Volatility and shock detection figures | [Tier 3 findings](../benchmarks/tier3-findings.md) |
| Bounded routing and negative H7 result | [Tier 4 benchmark](../benchmarks/tier4-h7.md) |
| Paper approval and execution semantics | [Paper desk ADR](../adr/0006-paper-execution.md) |
| Assurance and opportunity-cost evidence | [Tier 6 benchmark](../benchmarks/tier6-h10.md) |
| Seeded GPU training, controls and loopback latency | [Tier 7 benchmark](../benchmarks/tier7-h9.md) |
| Health, audit and drift commands | [Operations guide](../guides/local-operations.md) |
| Hypothesis verdicts | [H1–H5](h1-h5.md) and [H6–H10](h6-h10.md) |
| Model and decision provenance | [Model inventory](../model_cards/README.md) and [ADR index](../adr/README.md) |

## Release disposition

[REPO] The local checkout demonstrates synthetic paper execution and advisor training, serving and evaluation. Real-point-in-time vendor data, an independently labelled benchmark, a matched LLM comparator, hosted CI and independent release sign-off are outstanding. The original hypothesis freeze and departmental report template are unavailable in the local materials. This report uses the repository's Markdown format and links its figures and underlying evidence.
