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

## CUDA verification

[REPO] Two fresh Windows CLI processes trained and evaluated the temporal model on an NVIDIA RTX 4050 Laptop GPU with PyTorch `2.11.0+cu128` and scikit-learn `1.8.0`. Both used `OMP_NUM_THREADS=1` and `CUBLAS_WORKSPACE_CONFIG=:4096:8`. The complete reports and CUDA artifact SHA-256 matched across the two runs. All displayed returns, drawdowns, exposures and calibration metrics matched the CPU table above for the same synthetic fixture, execution window, out-of-sample boundary and fee assumptions.

[REPO] CUDA artifact SHA-256 is `ad5d311bfa9e4120b1b51106f12a7b324077b746765e47dff0dccbcd15e92863`. The Windows Python 3.12 CUDA wheel was checked against the [official wheel hash](https://download-r2.pytorch.org/whl/cu128/torch-2.11.0%2Bcu128-cp312-cp312-win_amd64.whl#sha256=7c78215c3af4f62e63f2b2e360f1722fc719b0853c7ac22666483d9810613a4c) before installation.
