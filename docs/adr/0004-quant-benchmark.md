# ADR-0004 · Tier 1 daily replay benchmark

Status: local protocol frozen for the first engineering run, pending independent review.

[PROPOSED] Use a deterministic synthetic SPY fixture of 360 weekday closing marks beginning 2024-01-02 at 21:00 UTC. Weekdays are fixture intervals, with no exchange holiday or DST simulation. Seed 17 controls the fixture and training. Each completed bar becomes knowable at its close. This fixture tests the pipeline and cannot establish a market edge.

Use zero-based decision indices 50–179 for base training, 183–229 for stacking, 233–269 for calibration and 273–357 for the final holdout. Each signal sees information through decision close i. Its label and paper return use close i+1 to close i+2, so fills occur after signal formation. Purge overlapping label intervals between splits. Freeze training settings before reading holdout results.

Use the same long/cash ledger for buy-and-hold, trailing five-interval momentum and model decisions. Start in cash, reinvest fractional units, charge five basis points on buys and sells, hold through unchanged positions and liquidate at the final mark. Assume zero slippage, dividends and cash yield. Report Brier score and ten-bin expected calibration error against held-out directions, including abstentions. Abstain at calibrated up probabilities between 0.45 and 0.55. Report net return, exposure and peak-to-trough drawdown alongside the actual UTC window, OOS boundary and model hash.

[UNKNOWN] Real-data evaluation requires a permitted, versioned input with historical publication timestamps. A fixture verdict is engineering evidence only.
