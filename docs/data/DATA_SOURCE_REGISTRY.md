# DATA SOURCE REGISTRY

[REPO] Local inventory as of 2026-12-14. Default for every unverified source is no ingestion into decisions, no redistribution and no hosted inference. Unknown coverage, revision support or quotas remain unknown until verified. See [license register](DATA_LICENSE_REGISTER.md).

|Source and authority|Scope and timing|Status|
|---|---|---|
|[Massive](https://massive.com/docs/) aggregate API, key|SPY unadjusted daily, 2026-11-01 to 11-30 and 12-01 to 12-09. Snapshot only. Last capture 2026-12-14 UTC.|Private validation only. Larger entitlement unknown.|
|[Alpaca stock bars](https://docs.alpaca.markets/us/reference/stockbars) v2, key pair|SPY raw IEX daily only, receipt time. No SIP merge or revisions inferred.|2026-12-14 private retrieval and paper calendar verified. Gaps before 2021. Quarantined.|
|[TAT-QA](https://github.com/NExTplusplus/TAT-QA/tree/870accc41953dcde885aabeb963d94aabdc0fbc3) authors, public|Immutable revision pinned in docs/benchmarks/tatqa_retrieval.py. Financial reports, no trading clock.|Train/dev acquired 2026-12-14. Offline research.|
|[FRED](https://fred.stlouisfed.org/docs/api/fred/series_observations.html) and [ALFRED](https://alfred.stlouisfed.org/), key|2000–2024 date intervals for CPIAUCSL UNRATE PAYEMS GDP retrieved 2026-12-14. Next day 06 UTC convention.|Other candidates FEDFUNDS CPILFESL DGS10 DGS2 T10Y2Y VIXCLS DTWEXBGS WALCL M2SL INDPRO PCEPI pending review.|
|[EDGAR](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) issuer filings|10-K/Q, 8-K, facts by accession. Require acceptance and dissemination evidence.|Need identifying contact.|
|[GDELT](https://data.gdeltproject.org/) events|Targeted metadata only. Require first observation and crawl times.|No qualified archive acquired.|

[UNKNOWN] Additional candidates with no approved history in this run include Stooq and Yahoo Finance for comparison, Dukascopy and HistData for FX/gold, Binance archives for disabled crypto, Fed, BLS, BEA, ECB, Treasury, World Bank and RBI macro releases, Finnhub and Alpha Vantage news. Keep QQQ, GLD, TLT, India, FX and crypto disabled pending SPY qualification.
