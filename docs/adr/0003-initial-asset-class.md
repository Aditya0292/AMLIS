# ADR-0003 · Initial asset class and source evaluation

Status: approved synthetic SPY scope, pending independent review and integration.

[REPO] The first replay uses one US equity ETF and synthetic SPY observations. The replay store requires the availability of each vintage. A market timestamp alone cannot establish when a revision could first have influenced a decision.

| Candidate | Coverage | Replay implications |
|---|---|---|
| Alpaca historical equities | IEX and consolidated SIP feeds | Pin the feed in the input manifest. Comparing single-venue and consolidated bars can produce genuine differences. [Alpaca feed documentation](https://docs.alpaca.markets/us/docs/historical-stock-data-1) |
| Alpha Vantage | Daily raw and daily adjusted series, dividends and splits | Specify the price series and how corporate actions become knowable before using adjusted prices in replay. [Alpha Vantage API](https://www.alphavantage.co/documentation/#dailyadjusted) |
| FRED / ALFRED | Revision-aware macro observations with date-based real-time periods | Query historical vintages explicitly. Intraday replay additionally needs a timestamped release source. [FRED real-time periods](https://fred.stlouisfed.org/docs/api/fred/realtime_period.html) |

[UNKNOWN] Feed permissions, historical availability timestamps and an approved real provider remain open. [PROPOSED] Require a sample showing an original and corrected observation, with source identity, adjustment policy and publication times, before recording an empirical benchmark.
