# AMLIS engineering and evaluation report

## System scope

[REPO] AMLIS is a local decision-support system. The data plane preserves point-in-time observations. Quant models and research paths produce estimates and evidence. The router selects a bounded research mode. Assurance can abstain, flag or recommend a smaller paper proposal. Deterministic risk and compliance gates decide whether the exact order can fill. The execution gateway blocks LIVE and commits paper fills with their audit records.

## Reproduce the local evidence

1. Install the project with its development extra and run `./check.ps1` on Windows or the equivalent `make check` on Linux. The suite includes a separate leakage run and an overall coverage gate.
2. Run `amlis demo`. The command exercises the offline SPY desk, the persistent kill switch and the LIVE veto. It prints the ledger location and expected head.
3. Pass that path and head to `amlis health`. Add the model port and manifest hash to check a running local advisory.
4. Run the benchmark commands listed in each evidence report. Keep datasets, checkpoints and audit records in ignored local storage.

## Results and evidence

### Integrated synthetic replay

[REPO] Run `amlis replay --run-id synthetic-spy-replay-v1 --output artifacts/pipeline-replay` with a fresh output directory. The command uses a small synthetic tree fixture and the existing point-in-time feature, static router, metering, assurance and paper paths. The synthetic window contains two SPY decisions on January 5–6, 2026 UTC. This is a wiring check with a 5 bps simulated paper fee per side and simulated model charges. It has no market out-of-sample boundary.

[REPO] The synthetic provider retries once and supplies a valid response on the first decision. The second synthetic decision abstains after both attempts fail. The ledger records the routing and quant receipt, attempts and simulated cost by decision, assurance, bound approvals and paper outcome. No hosted inference runs. The default command captures the fixture and replays it, checks both ledger heads, and leaves the tape, verified paper database and hash evidence under the ignored output directory. Use `--tape` with `--tape-sha256` and the original run ID to replay only.

[REPO] The integration tests block socket connections and exercise I1, I4, I5 and I11 with an outage, exceptions in both gates and a failed ledger write after the fill insert. The ledger failure rolls back the paper fill. The hosted service checks remain separate synthetic calls. The CI workflow runs the test suite with no provider secrets or hosted smoke commands in its configuration.

[REPO] Two Windows runs and an Ubuntu WSL replay using the pinned synthetic tape produced audit head `3612f7200e3167e126e3044ea454d110fee15d083749b20887e96ddb597d5747`. The pinned tape SHA-256 was `1dacc012cc6f4c53285bd0f55e9cb776f147d7438dd063c4a3e644cc0e241b0f`. The Windows and WSL evidence manifests are identical. WSL was on the same physical computer.

### Trained-ensemble synthetic replay and sample evaluation

[REPO] On December 10, 2026, `amlis report quant --device cuda --registry artifacts/sample-eval-2026-12-10/registry` trained and evaluated the SPY synthetic bundle. The benchmark prints the model and synthetic snapshot digests. Pass both to replay to use the same input bytes on Windows and WSL.

```powershell
amlis replay --run-id trained-synthetic-spy-v2 --output artifacts/trained-replay --quant-registry artifacts/sample-eval-2026-12-10/registry --quant-sha256 ad5d311bfa9e4120b1b51106f12a7b324077b746765e47dff0dccbcd15e92863 --snapshot-sha256 3540cf57c12bd40369aea39fb929556bf1769a573a36a55e31d6fdf81771dc18
```

[REPO] The replay uses detector outputs fitted before the synthetic decision window, the pinned trained ensemble and the static full-debate route. Each synthetic decision runs four analyst roles and the bull, bear, base and facilitator stages through recorded fixture transport. Both synthetic decisions abstained in assurance. The original synthetic fixture provides a paper-fill and injected-failure regression. Windows and WSL produced identical evidence manifests and ledger head `c44d78f241d6c0aeeb7f68c260841a620792011e67fcd524d243d5f2f461b162`.

[REPO] The synthetic quant and research benchmarks use the January 17, 2025 UTC decision boundary, executions January 20–May 19, 2025 UTC, and 5 bps per side with zero slippage, dividends and cash yield. Across 85 synthetic held-out decisions, the stack had Brier loss 0.2598, stayed fully long and matched buy-and-hold at 0.62% net. The synthetic mock single, vote and debate arms returned 4.04%, 3.75% and 4.04% net. The earlier detector and assurance findings reproduced separately under their documented synthetic windows. [Detector report](../benchmarks/tier3-findings.md) · [Assurance report](../benchmarks/tier6-h10.md)

[UNKNOWN] Massive referred to the published terms for individual plans. A fresh key is required before issuing the read-only SPY request. Private historical ingestion and the real-data study remain open. Keep training on the generated fixture pending express permission for licensed data. [Market Data Terms](https://massive.com/legal/market-data-terms-of-service)

[REPO] The private sample command requests unadjusted daily SPY bars and saves the source response and a SHA-256 receipt under ignored `artifacts/`. It checks the response identity, count, date range and OHLCV structure. The receipt records collection time. Keep the snapshot private and treat historical publication and revision times as unverified.

```powershell
amlis report market-sample --start 2026-12-01 --end 2026-12-09 --output artifacts/massive-spy-preflight
```

### Hosted CI

[REPO] GitHub Actions passed for commit `1eac4d1` on both hosted runners. The active ruleset requires the Windows and Linux jobs and a squash pull request on `main` and `develop`. It requires zero approving reviews for solo merges. The remote `develop` ref was absent when verified. [Windows job](https://github.com/Aditya0292/AMLIS/actions/runs/47640034569/job/146052080962) · [Linux job](https://github.com/Aditya0292/AMLIS/actions/runs/47640034569/job/146052080619) · [Ruleset](https://github.com/Aditya0292/AMLIS/rules/28864910)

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

[REPO] This checkout demonstrates synthetic paper execution and advisor training, serving and evaluation. Real point-in-time vendor data, an independently labelled benchmark, a matched LLM comparator and independent release sign-off are outstanding. The supplied v0.4 draft gives the hypothesis definitions. The frozen test protocol and departmental report template remain unverified. [Architecture completion plan](../architecture-completion.md)
