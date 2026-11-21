# Tier 1 synthetic SPY benchmark

[REPO] Run `amlis report quant --device cpu` or select `--device cuda` on a supported NVIDIA environment. Install the project's `quant` extra for training. The default input is the deterministic synthetic fixture in `apps/cli/quant.py`. A supplied `--bars PATH` must be a UTF-8 CSV with the exact OHLCVBar contract header and 360 daily SPY closes. Include an original mark available at each decision close. Later revisions carry their own availability time.

[REPO] Base training decisions span 2024-03-12 through 2024-09-09 on the fixture. The last base label matures 2024-09-11. Stacking decisions span 2024-09-13 through 2024-11-18. Calibration uses 2024-11-22 through 2025-01-13, with labels matured by 2025-01-15. All decision marks are 21:00 UTC. The out-of-sample boundary is 2025-01-17. Test executions run 2025-01-20 through 2025-05-19. Each position change pays five basis points per side with zero slippage, cash yield and dividends.

[REPO] The 24 boosted decision stumps use learning rate 0.08 and a minimum of six training samples per leaf. The temporal CNN takes eight trailing log returns in percent. Four length-three filters feed a tanh activation and a linear logit. Adam runs for 40 full-batch steps at learning rate 0.01. The logistic stack and calibration stages use distinct chronological samples. The ensemble abstains inside the 0.45–0.55 probability band.

## CPU fixture results

| Strategy | Net return | Maximum drawdown | Exposure |
|---|---:|---:|---:|
| Buy-and-hold | 0.62% | 9.73% | 100.00% |
| Five-interval momentum | 4.04% | 5.99% | 56.47% |
| Boosted trees | 5.33% | 3.20% | 51.76% |
| Temporal CNN | -1.37% | 5.57% | 34.12% |
| Calibrated stack | 0.62% | 9.73% | 100.00% |

[REPO] On the evaluation window and costs above, the stack stayed long for all 85 decisions. Brier score was 0.2598 and ten-bin expected calibration error was 0.1075. The temporal CNN Brier score was 0.2694. The fixture establishes repeatable execution and exposes this constant-position outcome. Empirical performance on a permitted real feed remains unknown.

[REPO] CPU artifact SHA-256: `49d7a3770062fa2e9af648b1171a40d6d7f5f218dd215fb387078d47169e0698`. The default registry location is the ignored `artifacts/quant/` directory. The report reloads the checksummed JSON artifact for held-out inference. Replacing every held-out price in a second CPU run preserved the trained artifact hash.
