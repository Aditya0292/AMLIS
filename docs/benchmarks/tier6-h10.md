# Tier 6 local assurance evidence

[REPO] The synthetic verifier corpus consists of eight values across five classes, plus cases for a correct value from the wrong date and a partly grounded view. The verifier detected all 34 invalid views and accepted all eight valid views. Invalid-view precision and recall were both 1.00 against the local fixture target of perfect classification for these seeded rules. The corpus has no market execution, fee model or dated holdout.

## Abstention assay

[REPO] Seed 61 generates synthetic daily SPY observations from January 1, 2024 at 21:00 UTC. Calibration uses indices 0–499, with labels settled by index 501. The out-of-sample decisions run from May 25 through December 10, 2025 at 21:00 UTC. The execution window runs from May 26 through December 12 at 21:00 UTC. The shared long/cash ledger charges 5 basis points per side, with zero slippage, dividends or cash yield.

| Rule | Net return | Maximum drawdown | Exposure | Long entries |
|---|---:|---:|---:|---:|
| Forced threshold call | 22.36% | 4.73% | 80.00% | 40 |
| Assurance with abstention | 29.24% | 1.69% | 40.00% | 40 |
| All cash | 0.00% | 0.00% | 0.00% | 0 |

[REPO] The assurance rule abstained on 80 of 200 held-out decisions. It skipped 39 positive long intervals and avoided 41 losing long intervals under the forced-call comparison. Held-out Brier score was 0.1858 and expected calibration error was 0.0470 with ten bins. The generator assigns outcome probabilities as a function of its own input forecasts and uses fixed, asymmetric returns. The result measures fixture behaviour and leaves real-market H10 untested.

[REPO] The fixture labels runs below 30 long entries as having insufficient activity. This threshold exposes the all-cash case in the report and is specific to this fixture. A cash-to-long transition counts as one entry. Market interval coverage by regime remains unevaluated.

## Rules and reproduction

[REPO] The fixed probability weights for quant, research and optional market consensus are 0.60, 0.30 and 0.10, normalized over present sources. Five empirical reliability bins use nominal 95% Wilson intervals for the observed up-rate. These intervals describe calibration-bin uncertainty. They give no guarantee for an individual forecast or a shifted population.

[REPO] Abstain if grounding or integrity fails, the spread between input forecasts exceeds 0.30, the bin contains fewer than 24 observations, interval width exceeds 0.35, or the interval crosses the 0.48–0.52 directional buffer. One broken stress scenario flags the proposal. Two or more cap its size at half. Integrity and grounding failures halt the proposal.

[REPO] Reproduce with `amlis report assurance` from AMLIS.

[REPO] Use `amlis paper demo --db <path> --id <unique-id> --scenario pass|flag|reduce|abstain|halt` to exercise one scenario at a time. The audit ledger records the advisory rationale in all five scenarios. A paper execution decision links the assurance receipt and applies both gates to the submitted quantity. Use `amlis ledger verify <path> --expected-head <hash>` with the reported audit head to verify the resulting chain.
