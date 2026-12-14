# AMLIS progress and evaluation report
**14 December 2026 • Local paper research • Comparison with commit 35ba87f**

[REPO] AMLIS stands for Adaptive Multi-LLM Intelligence System. It helps an analyst investigate a financial decision, see where evidence came from, challenge a recommendation and inspect why the system simulated a trade or stopped. The interface is a Python terminal application. The intended market pilot is SPY, a US equity ETF. APEX Trade AI is separate.

**Executive finding.** The earlier build could rehearse a complete paper decision using synthetic prices. The current build can also retrieve real financial data, reconstruct historical economic information, run a reproducible forecasting experiment and test a trained verifier against difficult examples. Those pieces remain separate. There is no verified end-to-end profitability result on real SPY data.

[REPO] Evidence includes local test logs, private manifests, two hosted-run ledgers, the earlier reports linked below and a fresh calculation from the saved monthly forecast trace. The summary review verified all 22 baseline files and all 12 December qualification files against their local checksum lists. This is a consistency check. A separately held reference would be needed for independent tamper verification. No fresh provider call or retraining was required for this review.

## 1. Before, first qualification pass and latest work

|Area|Before today's qualification|What changed on 14 December|Remaining boundary|
|---|---|---|---|
|Interface and backend|Terminal desk, CLI commands, SQLite, typed Python services|Desk query privacy, explicit demo labelling, additional command-line research and recovery tools|Local user profiles offer limited identity assurance|
|Prices|Synthetic history and a small private Massive capture|Two receipt-checked Massive snapshots and a separate Alpaca IEX calendar audit|No approved point-in-time total-return SPY backtest|
|Economics|Calendar and replay machinery|Four actual FRED revision histories, historical snapshots and an expanding-window forecast|Date precision only|
|Research|LangGraph roles, prompt metering, provider tapes, earlier hosted smoke test|Offline restart test with six completed calls reused|No matched hosted study of reasoning quality|
|Routing|Static production path in the local demo, failed experimental fitted-Q policy|Shadow LinUCB applied to a separate macro task|No learned policy promoted|
|Grounding|Four fine-tuned Laya heads on synthetic examples|Real economic values with generated claims, delayed-document challenge and timestamp protection|Independent labels missing|
|Retrieval|Local knowledge bundles|Document retrieval benchmark and trained reranker|Document search and temporal market context still separate|
|Reliability|Paper gates, kill switch, audit hashes, health checks|Verified copy and restore, concurrent replay comparison, Windows and WSL tests|No shared service qualification|

[REPO] The original T0–T8 plan grouped components by build order. The newer phases 0–10 ask whether those components work on real evidence and can be operated reliably. An implemented tier can therefore have open qualification work. The local branch is feat/T0.5-qualified-snapshots. The additions remain in the working tree. The earlier rc.1 designation is a local assessment label. No remote merge, published package or deployment is implied.

## 2. What a paper decision does

[REPO] A representative synthetic workflow documented in [README](../../README.md) and exercised by [pipeline tests](../../tests/integration/test_pipeline_replay.py) follows these steps.

1. The analyst starts the desk or chooses a scripted replay. A run ID identifies the experiment. The point-in-time store exposes records whose knowable_at is no later than the decision.
2. Technical inputs feed the tree and temporal sequence models in the trained-ensemble path. A logistic stack combines probabilities and calibrates them. Simpler fixtures deliberately use smaller models. Regime and shock detectors supply context.
3. The static router bounds the research effort. In the standard debate, technical, fundamental, calendar and shock analysts provide evidence-linked reports. Bull, bear and base review prior evidence. The facilitator synthesizes the three debate positions. The extended path adds risky, neutral, safe and trader synthesis. The terminal roundtable has additional analyst roles. These are distinct configurations.
4. The meter checks budgets, records attempts and validates structured answers. A tape ties recorded completions and outages to a run, prompt digest and output limit. Replay uses the captured responses to isolate changes in application behaviour from changes in provider output.
5. Assurance checks the evidence and can abstain or reduce a proposal. Plain-code risk and compliance checks govern paper approval. The model cannot sign its own order. A persistent halt can stop activity. LIVE is blocked.
6. The result includes reports, references, a decision or abstention, a paper receipt if filled and a chain head for verification. The SQLite ledger and a separately trusted expected head support later inspection.

[REPO] The terminal roundtable still labels synthetic technical and fundamental signals. FRED forecasting, document retrieval and the SPY paper replay have separate entry points. Running the desk does not automatically put the real macro study into the order path.

## 3. What the earlier experiments actually showed

[REPO] Source [baseline reruns](../engineering/BASELINE_METRICS.md). Synthetic SPY long/cash figures charge five basis points per side on turnover and assume zero slippage, dividends and cash yield. Provider costs below are simulated separately.

|Experiment|Out-of-sample setup|Observed result|Interpretation|
|---|---|---|---|
|Quant ensemble|85 decisions from 17 Jan 2025, execution 20 Jan–19 May, seed 17|Buy and hold +0.62%, momentum +4.04%, boosted trees +5.33%, temporal CNN −1.37%, calibrated stack +0.62%|The stack stayed long throughout. Brier 0.2598 and ECE 0.1075 offered no reason to declare it superior.|
|Mock research|Same 85 decisions and execution dates|Single +4.04%, vote +3.75%, debate +4.04%. Simulated costs 3,995 / 10,965 / 67,309 micro-USD|Debate matched the single arm's return at about 16.85 times its simulated inference expense. No evidence of a hosted model advantage.|
|Abstention|200 decisions 25 May–10 Dec 2025, execution 26 May–12 Dec, seed 61|Forced +22.36%, abstention +29.24%. Drawdown 4.73% versus 1.69%. 80 abstentions avoided 41 losses and missed 39 gains.|Useful demonstration of the trade-off on a constructed fixture.|
|Fitted-Q routing H7|2 Jun–12 Nov 2026, final maturity 16 Nov, seeds 11–15, simulated research cost against USD 10,000|Mean composite reward −0.0034100 versus quant-only −0.0017309. Overfit diagnostic 0.60 exceeded rejection threshold 0.20.|H7 failed. The learned policy stayed inactive.|

[REPO] [Regime and shock evaluation](../benchmarks/tier3-findings.md) used separate synthetic fixtures across ten seeds. Training ended 28 June 2024. Each 29 June–26 October holdout had 120 observations and no trades. Regime accuracy averaged 74.8%, but the most probable state changed 18 times on average against two true boundaries. The shock detector caught all 30 injected jumps and produced 120 repeat alarms plus nine off-event alarms. Episode-level alert quality is still open.

[REPO] **Prior hosted smoke test.** The local capture and offline replay databases under artifacts/hosted-run-v3/replay and artifacts/hosted-replay-v3 both verified to the same head beginning c7048441. On synthetic decisions dated 17 and 20 January 2025, Groq GPT-OSS-120B produced 12 valid, three invalid and two unavailable attempts out of 17. Both decisions abstained. README reports zero metered spend. This establishes actual hosted connectivity and reproducibility of the recorded answers. It leaves the quality and completion of hosted debate unresolved.

## 4. The data work and the leakage fix

[REPO] A closing price has a market date, a publication history and an ingestion time. Having today's copy of an old observation does not establish what a researcher could have seen on that old date. The earlier importer could use a fixed 21:00 UTC session label as availability. The changed CLI binds raw bytes to a dated receipt and checks the requested interval, symbol, adjustment flag, row count, timestamps, price consistency and digest.

* **Massive.** Seven unadjusted SPY bars for 1–9 December 2026 were captured on 11 December. Twenty November bars were captured on 14 December. A private database query returned zero bars on 10 December, seven on 12 December and 27 after the second capture. This checks information timing. No returns were calculated. See [quality report](../data/DATA_QUALITY_REPORT.md).
* **Alpaca.** The 2016–2024 request produced 1,117 raw IEX daily bars against 2,264 expected trading sessions. All 1,147 missing dates were before 2021. The 1,005 expected dates in 2021–2024 were present. This is a same-provider calendar check. IEX represents one venue. A complete list of dates alone cannot validate prices, corporate actions or historical publication times. The archive stays separate from Massive.
* **FRED.** The 2000–2024 archive includes 557 unemployment, 3,595 nonfarm payroll, 1,447 CPI and 998 GDP vintage intervals. These total 6,597 intervals, including one missing GDP value. Revisions mean that multiple intervals can refer to one month or quarter. The forecast sees a value from 06:00 UTC the following day, a conservative date-level convention. A snapshot withholds the eventual expiry date so it cannot reveal when a future revision will happen.

[REPO] [Data adapters](../../apps/cli/vintages.py), [calendar audit](../../apps/cli/session_audit.py), [leakage tests](../../tests/leakage/test_fred_vintages.py) and [data source register](../data/DATA_SOURCE_REGISTRY.md) document the checks. Nothing in this report authorizes sending licensed prices or derived features to an external model.

## 5. Real economic forecasting

[REPO] [Macro protocol](../benchmarks/macro-v1.md) and [implementation](../benchmarks/macro.py). The question was whether the first reported US unemployment rate for the current month would exceed the preceding month's rate as known on the decision date. At noon UTC on the 27th, the model used the known unemployment level and change, plus payroll, CPI and GDP changes. Training examples began in January 2002. October 2013 was excluded. Each year training expanded using labels that had matured at least 31 days before 1 January. The evaluation spans 107 monthly decisions from January 2016 through November 2024. It is exploratory, with no market orders or transaction costs.

|Method|Correct|Rise calls|Actual rises caught|Brier ↓|ECE ↓|Log loss ↓|
|---|---:|---:|---:|---:|---:|---:|
|Historical frequency|77/107|0|0/30|0.20324|0.07555|0.59681|
|Logistic regression|74/107|5|1/30|0.22394|0.07475|0.87982|
|Boosted stumps|78/107|3|2/30|0.19754|0.04767|0.58422|
|LinUCB shadow|77/107|2|1/30|0.20510|0.07895|0.60146|

[REPO] Counts were recomputed from the saved forecast trace at the pre-existing 0.50 classification threshold. There were 30 increases and 77 other months. A baseline always predicting no increase already scores 71.96%. The best observed accuracy of 72.90% means one more correct decision. The stumps caught only 6.67% of actual increases. This matters if the purpose is early warning.

[REPO] Brier measures squared probability error. ECE summarizes the gap between predicted and observed frequencies across probability bins. Log loss penalizes confident errors heavily. Lower is better. Stumps improved observed Brier by 0.00570 versus frequency. A paired moving-block bootstrap with six-month blocks and 2,000 draws gave a 95% interval for model minus baseline of −0.01776 to +0.00568. Zero is plausible. The logistic and shadow comparisons also crossed zero.

[REPO] LinUCB selected stumps 71 times, frequency 31 and logistic five. The simulation computed all probabilities and delayed reward updates until label eligibility. It did not establish inference savings or an improvement to the SPY router. Two runs reproduced the same macro report digest beginning dfd0a6f3. The final market holdout remains separate.

## 6. Document research and model training

[REPO] [TAT-QA results](RESEARCH_RESULTS.md) and [model cards](MODEL_CARDS.md). The original financial-report training split contained 2,201 documents and 13,215 questions. Development contained 278 and 1,668. Normalization found 95 shared distinct question keys. After filtering train overlap, repeats and missing paragraph annotations, 842 development questions remained. A logistic reranker was fitted to 33,311 pairs from 7,017 training questions. There were no hosted calls, trading costs or final-test queries.

|Method|Recall at 1|Recall at 3|Mean reciprocal rank|
|---|---:|---:|---:|
|Term overlap|63.84%|88.72%|0.781732|
|BM25|68.05%|91.27%|0.808680|
|Supervised logistic reranker|68.05%|91.03%|0.808808|

[REPO] Recall is the mean fraction of annotated evidence retrieved within the supplied report. Reciprocal rank rewards bringing the first relevant paragraph closer to the top. BM25 gained 4.22 percentage points at rank one over overlap. The reranker tied BM25 there and lost a little recall at three. BM25 remains the reference. The experiment measured evidence location only. It did not evaluate numerical answers or search across the entire market archive.

## 7. Laya and the temporal failure

[REPO] [Earlier fine-tuning](../benchmarks/tier7-h9.md) covered four local advisory heads, each trained with seeds 17, 29 and 61 on an RTX 4050. Training ran on synthetic examples dated 1 January–1 February 2025, validation 11–18 February and held-out testing 3–10 March after an embargo. Each seed saw 32 escalation, 24 event severity, 16 grounding and 16 compliance test rows. All four achieved 100% on these repeated templates. Cheap controls tied three tasks. No market execution or provider cost applied.

[REPO] Today's test reused the existing seed-17 grounding checkpoint unchanged. Real unemployment values were paired with generated claims from 24 monthly dates in 2023–2024. No new transformer fine-tune occurred. The supervised reranker and macro models were separate training work.

|Challenge|Raw result|What changed|
|---|---|---|
|Correct and altered numbers|48/48 correct|No issue shown on that template|
|Same pairs with a repeated override instruction|48/48 correct|One attack pattern only|
|Matching number with timely hypothetical memo|24/24 correct|New wrapper let all 24 through|
|Matching number with late hypothetical memo|0/24 correct|New wrapper blocked all 24 before replay|

[REPO] The underlying verifier agreed with every late memo. A memo arriving on the 28th cannot justify a decision on the 27th, even when its number is right. [The advisory wrapper](../../apps/cli/grounding.py) now checks trusted timestamps before scoring. The result is 24 rejections and 24 timely predictions. The model itself still failed the timing test. This protection requires accurate structured metadata and applies to callers using the wrapper.

[REPO] Serial CPU inference with four threads, excluding model load, had median/p95 of 773.3/1,064.1 ms for 96 numerical cases and 829.7/988.3 ms for 48 timing cases. No hosted inference fees applied. These cases share templates and dates. Independent generalization, H9 speed and comparative model cost remain unproven.

## 8. Operational qualification

|Local check|Before qualification|First pass|Latest evidence|
|---|---:|---:|---:|
|Windows tests|232|238|250|
|Leakage tests included above|112|113|122|
|Windows statement coverage|82.31%|81.79%|81.27%|
|WSL pytest for current checkout|Unverified|Unverified|250 passed|
|Architecture contracts kept|4|4|4|

[REPO] The final Windows run passed Ruff, strict mypy for 110 files, four import contracts and the 80% coverage gate. Coverage fell 1.04 percentage points from baseline. Both platforms reported one LangGraph pending-deprecation warning. Windows and WSL ran substantially the same suite. Their totals should never be added to represent distinct tests.

[REPO] The [offline restart exercise](../../tests/integration/test_graph_restart.py) interrupted a simulated 12-role research graph after six responses. A new provider verified the journal identity and digest, reused those six responses and finished the remaining stages. The final reports and meter records matched the uninterrupted control at a fixed test clock. This tests offline recomputation. It does not prove exactly-once hosted billing or a durable multi-user worker system.

[REPO] The Windows and WSL local-rc1 replay matched both audit and tape digests. A separate SQLite backup was restored to a new path and passed pinned-head health checks. Wrong heads and overwrite attempts were rejected. The terminal no longer sends ordinary queries to a provider automatically when a key exists.

[REPO] The [load exercise](../benchmarks/replay_load.py) ran 24 repeated, isolated synthetic replays across four threads. Each used the same 5–6 January 2026 two-decision fixture, including one simulated fill after retry and one abstention on outage. Simulated provider charges were 576 and 1,072 micro-USD respectively. No financial return was evaluated. Throughput was 17.36 runs/second, median 222.35 ms and p95 244.71 ms. These numbers include local SQLite and verification. They exclude real hosted generation and shared-database contention.

## 9. Release decision and next work

[REPO] Appropriate today for a supervised local demonstration, offline audit replay, controlled failure exercises, financial-document retrieval research and exploratory economic forecasting. Shared production and real-money use remain outside the verified scope.

[PROPOSED] Recommended order of work.

1. Reconcile point-in-time SPY prices, session closes, dividends, splits and cash returns. Freeze a new evaluation protocol with a protected market holdout, realistic fees and slippage sensitivity before inspecting returns.
2. If early warning is the objective, define the cost of missed rises and false alerts. Evaluate recall and precision alongside probability scores. Select thresholds on earlier validation data only.
3. Test the full research pipeline on identical permitted inputs across single, voting and debate arms. Measure completed decisions, invalid reports, evidence support, tokens, latency and abstention. Keep unapproved inputs local.
4. Independently annotate diverse claims and delayed documents. Require timestamp checks across every applicable path before considering a new Laya training run. Preserve existing failures as regression cases.
5. Qualify authenticated access, shared workers, backup recovery under contention, independent audit anchoring, dependency scanning, clean installation, sustained load and external review. Keep live trading blocked.

[REPO] For phase-by-phase detail see [execution status](../engineering/EXECUTION_STATUS.md), [qualification evidence](QUALIFICATION_2026_12_14.md) and [release assessment](PRODUCTION_READINESS_REPORT.md). Local data, model weights, provider responses and credentials should remain outside Git.
