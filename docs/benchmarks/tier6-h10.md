# Tier 6 local assurance evidence

[REPO] The synthetic verifier corpus consists of eight values across five classes. It contains grounded claims, fabricated values, missing trace references, wrong instruments and future availability. The verifier detected all 32 invalid examples and accepted all eight valid examples. Invalid-claim precision and recall were both 1.00 on this generated corpus. The corpus is a rule check, with no market execution, fee model or dated holdout.

## Abstention assay

[REPO] Seed 61 generates synthetic daily SPY observations from January 1, 2024 at 21:00 UTC. Calibration uses indices 0–499, with labels settled by index 501. The out-of-sample decisions run from May 25 through December 10, 2025 at 21:00 UTC. The execution window runs from May 26 through December 12 at 21:00 UTC. The shared long/cash ledger charges 5 basis points per side, with zero slippage, dividends or cash yield.

| Rule | Net return | Maximum drawdown | Exposure |
|---|---:|---:|---:|
| Forced threshold call | 22.36% | 4.73% | 80.00% |
| Assurance with abstention | 29.24% | 1.69% | 40.00% |

[REPO] The assurance rule abstained on 80 of 200 held-out decisions. It skipped 39 positive long intervals and avoided 41 losing long intervals under the forced-call comparison. Held-out Brier score was 0.1858 and expected calibration error was 0.0470 with ten bins. The generator assigns outcome probabilities as a function of its own input forecasts and uses fixed, asymmetric returns. The result measures fixture behaviour and leaves real-market H10 untested.

## Rules and reproduction

[REPO] The fixed probability weights for quant, research and optional market consensus are 0.60, 0.30 and 0.10, normalized over present sources. Five empirical reliability bins use nominal 95% Wilson intervals for the observed up-rate. These intervals describe calibration-bin uncertainty. They give no guarantee for an individual forecast or a shifted population.

[REPO] Abstain if grounding or integrity fails, the spread between input forecasts exceeds 0.30, the bin contains fewer than 24 observations, interval width exceeds 0.35, or the interval crosses the 0.48–0.52 directional buffer. One broken stress scenario flags the proposal. Two or more cap its size at half. Integrity and grounding failures halt the proposal.

[REPO] Reproduce with `amlis report assurance` from AMLIS.
