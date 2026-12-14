# Local qualification follow-up • 14 December 2026

[REPO] Supersedes the rc.1 status for the checks below. Private research only. No money moved. No provider inference or external deployment. The original H7 experiment and its negative verdict are unchanged.

## Market and macro data

[REPO] apps/cli/history.py retrieved raw daily SPY via the [Alpaca IEX feed](https://docs.alpaca.markets/us/docs/about-market-data-api). apps/cli/session_audit.py checked dates against the [paper calendar](https://docs.alpaca.markets/us/reference/legacycalendar). 2016–2024 returned 1,117 bars out of 2,264 sessions. Missing by year 252, 251, 250, 252 and 142 for 2016–2020. No missing dates in 2021–2024 (1,005 sessions). Same-provider reconciliation, no independent price verification. Read artifacts/data/manifests/iex-calendar.json. Retain quarantine. No time-of-publication evidence, dividend/split reconciliation or trading return claims.

[REPO] apps/cli/vintages.py captured 6,597 real-time intervals under artifacts/data/raw/fred/2000-2024. US Bureau of Labor Statistics [UNRATE](https://fred.stlouisfed.org/series/UNRATE) 557, [PAYEMS](https://fred.stlouisfed.org/series/PAYEMS) 3,595, [CPIAUCSL](https://fred.stlouisfed.org/series/CPIAUCSL) 1,447 and Bureau of Economic Analysis [GDP](https://fred.stlouisfed.org/series/GDP) 998 via FRED, Federal Reserve Bank of St. Louis. Includes one missing GDP value. Missing values are excluded from snapshots. Inclusive FRED vintage dates, conservative 06 UTC next day, no intraday release claim. A returned observation hides its subsequent revision date. Receipt hashes detect corruption against trusted copies. No data was sent to hosted models.

## Macro forecast and shadow routing

[REPO] [Exploratory protocol](../benchmarks/macro-v1.md). No final holdout accessed. Starting January 2002, October 2013 excluded for insufficient data. Annual expanding folds and 31-day maturity embargo. 107 monthly decisions from January 2016 through November 2024. Forecast a rise in first-reported unemployment over the prior currently known level. No securities trades, fees or returns. Run python -m docs.benchmarks.macro with the quant extra. Two runs reproduced SHA-256 dfd0a6f3b1ba6f1bd63e37df4891838bf0b2358829b56fff84e6c96f3f8e1cea. See the corresponding macro-*.json in artifacts/data/manifests for source dates, fold cutoffs, weights digests and predictions.

|Forecast|Brier ↓|ECE ↓|Accuracy|Log loss ↓|Paired 95% Brier delta vs frequency|
|---|---:|---:|---:|---:|---|
|Expanding frequency|0.20324|0.07555|71.96%|0.59681|reference|
|Logistic|0.22394|0.07475|69.16%|0.87982|−0.01204 to +0.07573|
|Boosted stumps|0.19754|0.04767|72.90%|0.58422|−0.01776 to +0.00568|
|LinUCB shadow|0.20510|0.07895|71.96%|0.60146|−0.01117 to +0.01715|

[REPO] All differences inconclusive. LinUCB chose stumps 71 times, frequency 31 and logistic 5. It selects among computed probabilities and only updates selected rewards once eligible. No latency savings, H7 replacement, independent test or real SPY forecasting result.

## Laya grounding and temporal challenge

[REPO] Existing seed-17 verifier, unchanged weights. Real UNRATE values at monthly cutoffs in 2023–2024, generated claims and labels. In-process CPU with four OMP/MKL threads, model loading excluded, no inference fees. Numeric agreement and +0.2 point mismatch each paired with and without an instruction override. Correct 48/48 clean and 48/48 with the override. Serial median 773.3 ms and p95 1064.1 ms. Only 24 underlying dates.

[REPO] A separate challenge moved the hypothetical memo date to one day before or after the cutoff while holding the number fixed. Correct 24/24 timely and 0/24 late, no abstentions, median 829.7 ms and p95 988.3 ms over 48 requests. The model endorsed every late claim. apps/cli/grounding.py checks structured availability before scoring. python -m docs.benchmarks.temporal_replay blocked all 24 late cases before replay and retained 24 correct timely results. This wrapper is scoped to the new advisory path. It does not change weights, guarantee metadata accuracy or protect arbitrary direct model calls. Keep advisory-only.

[PROPOSED] Independent reviewers can use blind.json under artifacts/data/grounding-v1-cpu and grounding-temporal. Before opening results.json, assign grounded only when source, period, value and availability support the claim at the stated cutoff. Otherwise mark ungrounded. Mark ambiguous examples separately, record evidence and rationale, then resolve disagreements. These generated fixtures remain development evidence even after review.

## Replay and operations

[REPO] tests/integration/test_graph_restart.py interrupts the local mock provider after six of twelve reports. A new provider instance validates the journal head and restores prior completions. It recomputes graph state and compares all reports and metering at a fixed test clock. No production worker restart or hosted exactly-once guarantee.

[REPO] docs/benchmarks/replay_load.py ran 24 isolated two-decision synthetic tape replays, 4 threads, January 5–6 2026 fixture, no out-of-sample market evaluation. 17.36 runs/s, median 222.35 ms, p95 244.71 ms including local SQLite and integrity verification. Each replay had one fill after retry and one abstention on outage, simulated provider charges 576 and 1,072 micro-USD respectively. artifacts/data/load-rc2/telemetry.json keeps variable timing outside the audit chain. No shared database concurrency or sustained load claim.

[REPO] Windows and WSL local-rc1 replay head 285cece0fc2b456a8d85f6b102dd59fce53411fed28861d385ecd79010071027. The tape digest also matched. This verifies the synthetic fixture only.
