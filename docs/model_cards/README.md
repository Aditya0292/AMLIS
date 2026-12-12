# AMLIS model inventory

| Model | Intended scope | Evidence and limitations |
|---|---|---|
| Boosted stumps, temporal CNN, logistic stack and probability calibration | Quant forecast for synthetic SPY replay | [Tier 1 model card](tier1-quant.md). The evaluated stack held a constant long position. Real-feed performance is open. |
| Volatility HMM and rank-one shock autoencoder | Context and candidate shock episodes | [Regime model card](regime.md). Repeated alarms within a reconstruction window must be grouped before acting on an episode. |
| Bounded fitted-Q router | Research comparison | [H7 benchmark](../benchmarks/tier4-h7.md). Kept outside the execution workflow after the negative result. |
| Reliability bins and abstention rules | Advisory calibration and paper demo | [H10 benchmark and rules](../benchmarks/tier6-h10.md). Synthetic evaluation, fixture-specific support threshold, no real-market coverage estimate. |
| Laya router escalation, event severity, grounding and compliance | Local advisory evaluation | [System 1 model card](system1.md). Uses teacher imitation on synthetic templates. The deterministic paper gates exercise all approval authority. |

[REPO] Research completion in the local demo uses a deterministic mock provider. There is no release-approved hosted provider in the repository.
