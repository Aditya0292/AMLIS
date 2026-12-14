# BASELINE METRICS

[REPO] Windows Python 3.12.7, RTX 4050 Laptop 6141 MiB, driver 610.91. CPU runs with one OMP/MKL thread. check.ps1 at 35ba87f passed 232 tests including 112 leakage, 82.31% coverage, four import contracts, Ruff and strict mypy. One LangGraph pending deprecation warning. See artifacts/baseline/35ba87f/{quant,research,assurance,routing}.txt. SHA256SUMS.json covers 22 files including the separately gathered private November sample. Manifest SHA-256 b284ef900b53376bdfe7508f532b72adcd0e5cadbcd675898207b5f778e1d7e8. Local checksum pinning detects changes against this reference. Independent immutable storage remains outstanding.

All returns below are synthetic SPY long/cash, 5 bps per side, zero slippage, dividends and cash interest.

* ADR-0004, seed 17, 85 OOS decisions from 2025-01-17, execution 2025-01-20 through 2025-05-19. Buy/hold and calibrated stack +0.62%, momentum +4.04%, boosted trees +5.33%, temporal CNN −1.37%. Stack Brier 0.2598, ECE(10) 0.1075, exposure 100%. CNN Brier 0.2694.
* Same boundary and execution window, mock single/vote/debate +4.04/+3.75/+4.04%, respectively 3995/10965/67309 simulated micro-USD. Use this rerun for comparison. Earlier debate cost figures differ.
* Seed 61, 200 OOS decisions 2025-05-25 through 12-10, execution 05-26 through 12-12. Forced +22.36%, abstention +29.24%, 80 abstentions avoided 41 losing and missed 39 positive intervals. Brier 0.1858. Constructed fixture.
* ADR-0005, OOS decisions 2026-06-02 through 11-12, maturity 11-16, mock research on USD 10,000. Mean log reward quant-only −0.0017309, fitted-Q −0.0034100 across seeds 11–15. Paired block interval versus quant-only [−0.0052710, +0.0017170]. CSCV 0.60 fails 0.20 threshold. CPU holdout 486a2844785a0ca4f684fca986fb4935c61858c7b82d8a7f8b932d773e407799. Do not pool device-specific outputs without reconciliation.
