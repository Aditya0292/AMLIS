# Tier 3 detector findings

[REPO] The two synthetic fixtures were evaluated independently over seeds 0–9. Training ends on 2024-06-28 at 21:00 UTC. The held-out window is 2024-06-29 through 2024-10-26 at 21:00 UTC. Each holdout has 120 daily observations. The fixtures measure detection and use no trading or transaction-cost model.

## Volatility regimes

[REPO] The model estimates three ordered zero-mean Gaussian emissions from a training prefix. The transition matrix is fixed. A forward recursion produces the probabilities available at the decision. Degenerate training prefixes produce a conservative high-volatility reading. The fitted snapshot stays frozen during each holdout.

[REPO] Mean argmax accuracy is 74.8%, with seeds ranging from 62.5% to 90.0%. Mean first-match delays are 4.7, 0.7 and 0.4 observations for low, transitional and high regimes. All 30 segments obtained a match. Argmax changed 18 times per holdout on average even though the fixture has two regime boundaries. This makes raw argmax unsuitable as a durable routing switch.

![Filtered volatility probabilities](tier3-regime.png)

## Shock detector

[REPO] A rank-one linear autoencoder reconstructs five-return windows normalized by earlier volatility. The reconstruction threshold is fixed from the training prefix. Scheduled releases, unscheduled releases and market reconstruction signals are preserved as distinct inputs.

[REPO] All 30 injected jumps crossed the threshold on their injection bar. There were 120 additional alarms over the next four bars after jumps and nine off-event alarms. A jump remains in the reconstruction window for four subsequent bars, so consumers need to distinguish the start of an episode from repeated flagged observations. These fixtures do not establish real-market accuracy or alert precision.

![Shock reconstruction error](tier3-shocks.png)

## Reproduce

[REPO] Run `python -m docs.benchmarks.regime_eval` from the AMLIS root. Add `--plots` in an environment with Matplotlib to regenerate the committed figures. This report used the existing Matplotlib 3.10.8 installation. The accompanying notebook runs the summary and displays the committed figures.
