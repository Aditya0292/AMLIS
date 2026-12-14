# AMLIS Development Cycle 2
**14 December 2026 • Local paper research**

[REPO] This report follows the [December baseline](AMLIS_PROGRESS_2026_12_14.md). Cycle 2 completed new experiments for data qualification, macro intelligence and cross-document retrieval. Shared production remains unqualified. All computation ran locally. The only authenticated requests were read-only market and macro data requests. No trading or hosted inference fees were incurred.

## A. Data qualification

[REPO] The private SPY IEX snapshot matches all 1,005 sessions from 2021 to 2024. The wider 2016–2024 archive still lacks 1,147 sessions before 2021. A single [Alpaca corporate-actions request](https://docs.alpaca.markets/us/reference/corporateactions-1) covering processing dates December 2020 through March 2025 returned 17 cash dividend rows and no split groups. Sixteen dividends have ex-dates inside the target window, one per quarter. The audit requires unique dates, trading-session membership, the SPY symbol and CUSIP, positive amounts, and payment dates no earlier than ex-date. Absence of a split group is an observation about the response. Independent issuer reconciliation is still pending.

[REPO] The raw response is stored privately with its receipt and checksum. The generated exploratory manifest is artifacts/data/manifests/spy-exploratory-8d67e3f445524bc5e535095fc0f57b1253cd948a3fdf33cdbf5a66c3d02674e0.json. It pins the calendar, bar manifest and corporate-action payload. Alpaca documents processing delays and gives no creation-time guarantee. Retrospective capture therefore qualifies this version for exploratory research only. Historical first availability, independent price checks, cash treatment and a frozen evaluation holdout remain open. The wider Massive download was previously rejected by automatic approval review because free entitlement and billing limits were unverified. Cycle 2 used the existing Alpaca archive with one corporate-actions request. No missing sessions were filled, and no portfolio returns were calculated. [Alpaca documentation](https://docs.alpaca.markets/us/reference/corporateactions-1)

[REPO] Added 8,604 date-stamped vintage intervals for 2000–2024. FEDFUNDS has 301 intervals, INDPRO 5,044 and PCEPI 3,259. Each series spans 299 distinct observation periods. The original macro experiment still uses its four fixed series. All three newly captured series are tagged public domain with citation requested. The two Federal Reserve Board series and the BEA series are distributed through FRED by the Federal Reserve Bank of St. Louis. [FEDFUNDS](https://fred.stlouisfed.org/series/FEDFUNDS) · [INDPRO](https://fred.stlouisfed.org/series/INDPRO) · [PCEPI](https://fred.stlouisfed.org/series/PCEPI)

## B. Early warning development experiment

[REPO] Hypothesis. Earlier-only threshold selection can materially improve detection of unemployment increases, with a measurable false-alert cost. The original January 2016–November 2024 development window has 107 decisions, 30 positive. Each annual outer fold trained only on matured labels under a 31-day embargo. Threshold selection used the three preceding annual validation folds under the same maturity rule. The target, features, vintage availability and no-trading assumptions remain those in the original experiment. This reuse of an examined window makes the results exploratory. [Protocol](../benchmarks/macro-v2.md)

|Model|Alerts|Rises caught|Precision|Recall|F1|Average precision|Balanced accuracy|Brier|ECE|Log loss|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|Frequency, 0.50|0|0|0.000|0.000|0.000|0.268|0.500|0.203|0.076|0.597|
|Frequency, tuned|35|11|0.314|0.367|0.338|0.268|0.527|0.203|0.076|0.597|
|Logistic, 0.50|5|1|0.200|0.033|0.057|0.341|0.491|0.224|0.075|0.880|
|Logistic, tuned|74|26|0.351|0.867|0.500|0.341|0.622|0.224|0.075|0.880|
|Stumps, 0.50|3|2|0.667|0.067|0.121|0.364|0.527|0.198|0.048|0.584|
|Stumps, tuned|83|26|0.313|0.867|0.460|0.364|0.563|0.198|0.048|0.584|
|Balanced logistic, tuned|69|24|0.348|0.800|0.485|0.366|0.608|0.235|0.189|0.995|
|3x positive-weight stumps, tuned|87|26|0.299|0.867|0.444|0.368|0.537|0.243|0.225|0.680|

[REPO] Tuned logistic had a balanced-accuracy gain of 0.094 over tuned frequency. Its paired, six-month moving-block percentile interval was +0.026 to +0.177. It caught 26 of 30 increases and issued 48 false alerts. The baseline caught 11 and issued 24 false alerts. Brier delta for tuned logistic versus tuned frequency was +0.02069, interval −0.01204 to +0.07573, with higher values worse. Weighted stumps worsened Brier with an interval entirely above zero. The estimates describe the existing development window. They do not account for model selection across several arms or establish external validity. Probability calibration and class decisions are distinct. No candidate was promoted. LightGBM and XGBoost were absent from the current environment and remain unbenchmarked.

## F. Cross-document retrieval

[REPO] Hypothesis. Table-level BM25 fused with paragraph BM25 can improve recall in a cross-report search. Used the pinned TAT-QA development corpus of 278 reports and 1,356 paragraphs. Selected 100 distinct annotated questions by seed 17 after excluding keys from the training split. Retrieved across the full development corpus using paragraph annotations from the source report as gold. Fixed reciprocal rank fusion constant 60. No test questions, fitting, provider charges or trade simulation. Corpus tables were scored using cell text. External relevant paragraphs that lack annotations may be counted as misses.

|Retriever|Recall@3|Recall@10|MRR|
|---|---:|---:|---:|
|Paragraph BM25|0.525|0.605|0.4724|
|Paragraph and table reciprocal rank fusion|0.505|0.585|0.4254|

[REPO] Recall@10 change was −0.020 with a paired question-resampling interval of −0.09 to +0.05. This interval treats questions as resampling units, although reports may recur. BM25 remains the reference. Dense and cross-encoder comparisons, temporal multi-source integration and independently validated cross-document annotations remain outstanding. The result addresses evidence retrieval only.

## C–H. Qualification boundaries

|Phase|Status|Evidence or dependency|
|---|---|---|
|C Hosted research|Open|Prior synthetic GPT-OSS capture and replay remain the hosted evidence. This cycle did not run a matched multi-model study. Groq publishes paid rates alongside its models. Confirm the project key is bound to an unbilled plan and free quotas before dispatch. Check [Groq billing](https://console.groq.com/settings/billing) and [model limits](https://console.groq.com/docs/rate-limits) in the same account, then confirm the chosen model IDs are eligible on that plan.|
|D Routing|Open|Earlier shadow and failed fitted-Q records preserved. A new tool/LLM policy requires matched quality, cost and latency per action.|
|E Assurance|Open|Prior trusted timestamp checking remains in the tested advisory path. Independent contradiction and provenance annotations and wider wiring remain open.|
|F Retrieval|Partial|Cross-document baseline and table-aware comparison completed.|
|G Shared operations|Open|Local CLI and SQLite retained. Shared authenticated service and deployment remain unqualified.|
|H Verification|Partial|See test and replay evidence recorded below. Integrated real-SPY run requires Phase A qualification.|

## Reproduce locally

[REPO] Windows check.ps1 passed 253 tests including 122 leakage tests. Coverage was 81.23%, down 0.04 percentage points from the prior qualification and above the existing 80% floor. Strict mypy checked 110 source files and all four import contracts held. WSL passed the same 253 tests. Its synthetic replay matched the December ledger and tape digests. Both suites reported one upstream LangGraph warning. The installed langgraph-checkpoint 2.1.2 base module imports JsonPlusSerializer at module load. The warning concerns the future default for allowed_objects. No package upgrade or warning suppression was applied. The three new experiment reports reproduced their exact digest on repetition.

[REPO] Run from the AMLIS root with the existing environment and private snapshots. The commands reuse cached inputs.
```powershell
.\.venv\Scripts\python.exe -m docs.benchmarks.spy_qualification
.\.venv\Scripts\python.exe -m docs.benchmarks.macro_v2
.\.venv\Scripts\python.exe -m docs.benchmarks.tatqa_multidoc
```
