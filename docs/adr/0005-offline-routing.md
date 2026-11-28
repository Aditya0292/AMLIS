# ADR-0005 · Bounded offline routing and H7

Status: local protocol before evaluation. Independent approval pending.

## Replay and limits

[PROPOSED] Freeze a new synthetic SPY calendar from 2025-07-01 with seed 41 and 360 weekday closing marks at 21:00 UTC. Use decision indices 100–179 to fit, 185–226 for development validation and 240–357 for the untouched comparison. Execution uses the closes immediately after the decision and one interval later. Artefact hashes bind the frozen tape partitions. Training receives only its partition. A causal three-reading dwell limits regime changes. A market shock is an episode onset until two quiet observations clear it.

[PROPOSED] A risk-owned allowlist admits quant only, quant plus one mock provider and full mock debate. A denied decision remains in cash and incurs zero research spend. The controller emits only a mode with unchanged signal weights and thresholds. The tape supplies proposed positions from the frozen arms. The research gate owns whether those proposals are eligible for replay.

## Reward and rejection

[PROPOSED] Each permitted arm uses the Tier 1 long/cash fee ledger at 5 bps per side, including closing liquidation, with zero slippage, dividends or cash yield. Score each realized interval as log wealth growth minus its negative part, plus half its differential to the costed quant-only arm, minus simulated research dollars divided by a fixed $10,000 research notional. This uses the return, downside and differential ideas in the reward paper. Beta ratios are omitted because a cash-heavy policy can have beta near zero. [Risk-aware reward paper](https://arxiv.org/html/2506.04358)

[PROPOSED] Fit five seeds (11–15) using fixed offline fitted-Q settings. On development validation, partition aligned daily scores into six contiguous blocks and use combinatorially symmetric cross-validation. Select the best candidate on one half and count below-median ranks in the complement. Use conservative midranks with ties, and reject if the empirical negative-logit share is at least 0.20. This finite-split rank diagnostic adapts the paper's overfit criterion. [Backtest-overfitting paper](https://arxiv.org/pdf/2209.05559)

## H7 and abuse checks

[PROPOSED] Compare each learned seed and all three static options on the identical held-out tape. The primary score is mean realized composite reward. Report the mean, range and worst training seed and a paired moving-block bootstrap interval for the mean learned score versus each static option (five-observation blocks, 2,000 replicates, seed 111). Support H7 only if the overfit diagnostic passes and the lower interval bound is positive versus every static option. Re-run static arms as falsification controls against constant cheap/expensive policies. A negative result keeps learned routing in research.

[PROPOSED] Verify unknown or denied modes fail closed, future marks never enter training, prices and costs come from the same replay tape, and alert carryover cannot multiply shock episodes. Simulated results establish workflow behaviour. Real-market validation remains pending.

[REPO] The quant-only counterfactual fits the existing boosted-tree model on decisions 50–95. The volatility and shock snapshots fit through close 99. Mock modes reuse Tier 2 single and debate, with independently carried reflection. All five fitted-Q seeds use 80 full-batch updates, discount 0.90, seeded initial perturbations of scale 1e-6, and quant-only fallback for unseen states.
