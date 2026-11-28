# Tier 4 offline routing evaluation

[REPO] **H7 was not supported.** All five CUDA fitted-Q seeds produced the same held-out decisions. The development overfit diagnostic was 0.60 against a rejection threshold of 0.20. Every comparison interval included zero. The audit verdict listed no eligible learned policy versions.

[REPO] This used synthetic SPY seed 41 under ADR-0005. The out-of-sample decision window ran from 2026-06-02 through 2026-11-12 at 21:00 UTC. Final maturity was 2026-11-16 at 21:00 UTC. The ledger charged 5 bps per side, with zero slippage, dividends and cash yield. The composite reward also charged simulated research cost against a USD 10,000 notional.

| Policy | Mean composite reward | Net return | Simulated micro-USD |
|---|---:|---:|---:|
| Static quant only | -0.0017309 | +20.28% | 0 |
| Static quant plus one mock provider | -0.0022503 | +8.51% | 5,546 |
| Static full mock debate | -0.0022504 | +8.51% | 87,072 |
| Fitted Q, seeds 11–15 | -0.0034100 | +3.46% | 4,935 |

[REPO] The mean, worst and best fitted-Q seeds all scored -0.0034100 to the displayed precision. Paired 95% moving-block intervals for learned minus static score were [-0.0052710, +0.0017170] versus quant only, [-0.0028838, +0.0001209] versus one mock provider and [-0.0028837, +0.0001209] versus full debate.

[REPO] Run `amlis report routing --device cuda` to reproduce. The command prints the local artifact directory before replay. Use `--registry PATH` for a durable local filesystem with SQLite journal support. The verified snapshot is under the ignored `artifacts/routing-verified/` directory. The holdout SHA-256 is `93c0e236e78e6e36a6fc1973ac218f3d28ea1bcc9a4bfe745085374aea50ba66`. The audit head is `568c143550d4f294f56ce04cbd587c4caa6d92bf6eeb7c9cfb8856105d6b91c1`.

[REPO] The run used the frozen counterfactuals, fixed thresholds and simulated per-arm costs. A controller's output contains only its research mode and policy hash. Independent approval of ADR-0005 and a real-feed evaluation remain pending.
