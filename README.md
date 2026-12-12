<p align="center">
  <h1>AMLIS: Adaptive Multi-LLM Intelligence System</h1>
  <b>Point-in-time quant ensemble + multi-LLM research conference + deterministic paper gates, on your own machine.</b><br/>
  Zero cash spend. Tamper-evident SQLite audit ledger. Calibrated abstention, and an honest "do not trade".
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11%2B-blue.svg" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/Mode-Paper%20Only%20(LIVE%20Blocked)-green.svg" alt="Paper Only" />
  <img src="https://img.shields.io/badge/Coverage-85.08%25%20(220%2B%20tests)-brightgreen.svg" alt="Coverage 85.08%" />
  <img src="https://img.shields.io/badge/Leakage%20Tests-110%2B%20Passed-success.svg" alt="Leakage Tests" />
  <img src="https://img.shields.io/badge/System%201-Laya%20(Apache%202.0)-orange.svg" alt="System 1 Laya" />
</p>

<p align="center">
  <a href="#quickstart">Quickstart</a> ·
  <a href="#project-progress-summary-repo">Progress (~90% Done)</a> ·
  <a href="#ai-fundamentals--architecture-repo">AI Architecture</a> ·
  <a href="#security--multi-step-guardrails-repo">Security & Guardrails</a> ·
  <a href="#verified-test--evaluation-results-repo">Benchmarks</a> ·
  <a href="#system-1-fine-tuning-convaiinnovationslaya-repo">Fine-Tuning</a> ·
  <a href="TIER_STATUS.md">Tier Status</a>
</p>

> **Decision-support only (`[REPO]`):** AMLIS is not an autonomous trader. Deterministic `risk_gate` and `compliance_gate` in plain Python are the only components that can approve a simulated paper fill; `LIVE` mode is permanently blocked.

## Team
| Member | Role |
|---|---|
| Aditya | Core builder (solo lead for remaining tasks, data, contracts, gates, ledger) |
| Vedant | Core builder (GPU work, fine-tuning lead) |
| Rushikesh | Supporting builder (docs, loaders, simple features, CLI, reports) |

## Quickstart

[REPO] From the AMLIS checkout, install the terminal package and run the synthetic paper pipeline.
Use a new output directory for each run. The default device is CPU.

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install ".[quant,research]"
.\.venv\Scripts\amlis.exe run --output artifacts\paper-run
```

**Linux / WSL**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install '.[quant,research]'
.venv/bin/amlis run --output artifacts/paper-run
```

[REPO] `amlis run` trains and evaluates a quant ensemble on synthetic SPY bars, then runs two paper
decisions through regime detection, static routing and a connected LangGraph debate with an offline response
fixture. The technical, fundamental, calendar and shock analysts contribute reports. Bull, bear and base
agents read the prior reports and evidence, and the facilitator reads the debate reports. Its conclusion
enters assurance, which can abstain before order approval. A fill requires both deterministic gates.
The terminal shows the agent sequence, attempts, simulated research cost, paper disposition and verified
ledger head. `--format json` prints the evidence manifest for scripts.

[REPO] The output contains `quant.txt` with the synthetic out-of-sample metrics and cost assumptions,
`models/` with hashed local artifacts, and `replay/` with the response tape, SQLite paper ledger and
`evidence.json`. A wheel can be built with `python -m pip wheel --no-deps --wheel-dir dist .` and installed
by passing the wheel path to `pip install` with the `[quant,research]` extras.

### Developer checks

```bash
git clone https://github.com/Aditya0292/AMLIS.git && cd AMLIS

# Linux / macOS:
make setup      # venv, dev dependencies, pre-commit hooks
make check      # lint + types + service boundaries + tests (same as CI)

# Windows (PowerShell):
python -m venv .venv
.\.venv\Scripts\pip install -e ".[dev]"
.\.venv\Scripts\pre-commit install
.\check.ps1     # runs ruff, mypy, import-linter, pytest, leakage
```

[REPO] With the project environment active, run `amlis demo` to exercise the offline SPY desk. It starts with a fresh ledger and verifies a fill, the persistent halt, a resized fill after resume, the LIVE veto and the final audit head. The printed ledger path can be passed to `amlis ledger verify` or `amlis health`. Use `--db` to choose a new ledger path.

[REPO] See the [engineering and evaluation report](docs/report/README.md) for verified results, model details and release evidence, and [TIER_STATUS.md](TIER_STATUS.md) for the full tier-wise (`T0.1`–`T8.7`) breakdown.

---

## Project Progress Summary (`[REPO]`)

**Overall status: ~88%–90% of the engineering system is built and verified; ~10%–12% remains** (full historical real-data `H1`–`H10` evaluation, plugging in custom external LSTM/Transformer checkpoints if desired, and final release tagging).

### What Is Built & Verified
- **Interactive Terminal UI (`amlis`):** Running `amlis` with no subcommand launches the box-drawn ANSI desk (`apps/cli/tui.py`, `apps/cli/desk.py`) with `SYSTEM TELEMETRY & BALANCES`, per-user isolated SQLite ledgers, and 8 interactive actions (`[1]` SPY Quant + Debate, `[2]` PnL Study, `[3]` Paper Order, `[4]` Kill Switch, `[5]` Exit, `[6]` Multi-Market 8-Analyst Roundtable, `[7]` Audit Inspector / `amlis inspect`, `[8]` Guarded Query Assistant with KV Cache).
- **Authentication (`apps/cli/auth.py`):** Supabase GoTrue REST auth (Email + Password, Phone + SMS OTP, Google OAuth) with automatic local offline profile fallback.
- **Multi-Market & Free Data Adapters (`services/data_plane/`):**
  - US (`SPY`, `QQQ`), Indian NSE (`NIFTYBEES`, `RELIANCE.NS`), Commodities & Energy (`GLD`, `USO`, `XLE`), Forex (`EURUSD`, `USDINR`, `GBPUSD`), and Crypto (`BTCUSD`, `ETHUSD`) configured in `libs/config/defaults/assets.yaml`.
  - Free public spot feeds (Coinbase Crypto, Frankfurter/ECB FX, public RSS news with UTC `knowable_at` filtering), Massive unadjusted SPY capture (`amlis report market-sample`) + `amlis data ingest-massive`, and IST/UTC CSV ingestion (`amlis data ingest`).
- **Multi-LLM Research & Free Hosted Execution (`services/llm_research/`):**
  - Evidence-linked debate handoffs preserving `role`, `stance`, `rationale`, and `citations` (`debate.py`), `trace_original_citations()`, 16 configured role prompts (`research.yaml`), OKF + point-in-time `Reflection` prompt wiring, and bounded parallel batching (`compile_research_batched`).
  - Zero-spend free-hosted adapter (`--hosted-provider groq|openrouter|cloudflare --confirm-billing-disabled`) with `QuotaGuard`, deterministic tape capture/replay, and `QueryCache` LRU KV response caching.
- **Core Quant, Regime, Gates, Ledger & System 1:** Boosted stumps + temporal CNN + logistic calibration stack, 3-state HMM + rank-1 shock autoencoder, scheduled-event prefetching, deterministic `risk_gate` + `compliance_gate`, paper execution (`LIVE` blocked), hash-chained SQLite audit ledger, and 4 fine-tuned local System 1 (Laya) heads wired in `system1_shadow` mode.

### What Is Remaining (`[PROPOSED]` / `[UNKNOWN]`)
1. **Full Historical Real-Data Ingestion (`T0.5`):** Expand beyond the 7-bar Massive SPY preflight capture to a frozen multi-month/year historical SPY and NSE/FX/Commodity dataset (plus optional integration of external trained LSTM/Transformer weights via `ModelRegistry`).
2. **Real-Data Hypothesis Evaluation (`T8.5`–`T8.6`):** Run matched arms (`quant-only`, `single-LLM`, `majority-vote`, `full-debate`, `System 1`) on the frozen historical window to resolve `H1`–`H6` and `H8`–`H10` (`H7` RL router is already rejected per ADR-0005).
3. **Final Report & Release (`T8.7`):** Record final `H1`–`H10` verdicts in `docs/report/` and merge `develop` -> `main` with release tag.

---

## AI Fundamentals & Architecture (`[REPO]`)

1. **Dual-Process Decision Architecture:**
   - **System 2 (Slow, Deliberative):** Quant Ensemble (Boosted Trees + Temporal CNN + Logistic Calibration) + 3-State Volatility HMM + Rank-1 Shock Autoencoder + LangGraph Multi-Agent Conference (8 Analysts -> Bull/Bear/Base Debate -> Facilitator -> Risky/Neutral/Safe -> Trader Synthesis).
   - **System 1 (Fast, Local):** 4 fine-tuned **Laya** transformer heads (`router_escalation`, `event_severity`, `verifier_grounding`, `compliance_check`) trained on RTX 4050 and served locally in advisory `system1_shadow` mode (~265.7 ms p50 loopback).
2. **Point-in-Time Knowledge & Caching:**
   - **OKF RAG (`services/knowledge/resolver.py`):** SHA-256 verified Markdown bundles with `knowable_at` vintage selection.
   - **KV Response Cache (`services/llm_research/query_cache.py`):** Bounded LRU cache (`QueryCache`) isolating private account queries per `user_id|ledger_head` while sharing public market/macro answers across users at 0 tokens.

---

## Security & Multi-Step Guardrails (`[REPO]`)

1. **Point-in-Time (PIT) Anti-Leakage:** Every market bar, macro event, RSS headline, and knowledge bundle carries a UTC `knowable_at` timestamp enforced by `assert_point_in_time()` and **110+ leakage tests**.
2. **Deterministic Execution Boundary:** `risk_gate` and `compliance_gate` are plain Python with zero ML or network imports (enforced by `import-linter`). No LLM or quant model can place or override an order. `LIVE` mode is permanently blocked.
3. **Anti-Hallucination Citation Grounding:** `Meter.call()` validates strict `AnalystReport` JSON and rejects any directional stance (`bull`/`bear`) without valid `citations` from its input evidence.
4. **Zero-Spend Hosted Policy (`FreeHostedProvider`):** Requires `--confirm-billing-disabled`, allowlists free models only, enforces `QuotaGuard`, disables paid/model fallbacks, and halts if reported cost != `$0`.
5. **Query & Credential Guardrails:** `check_query_guardrails()` blocks queries referencing `.env`, API keys, passwords, `supabase` secrets, other users' accounts, system prompts, or gate bypasses. Secrets stay in gitignored `.env`.
6. **Tamper-Evident Audit:** Every decision, model hash, shadow prediction, and paper fill is recorded in an append-only SHA-256 hash-chained SQLite ledger (`amlis ledger verify`).

---

## Verified Test & Evaluation Results (`[REPO]`)

### Automated Quality Gates (`.\check.ps1` on Windows, 2026-12-11)
| Check | Scope | Result |
|---|---|---|
| **Lint & Formatting (`ruff`)** | 345 Python files | **Passed** |
| **Static Types (`mypy --strict`)** | 103 source files | **Passed** (0 errors) |
| **Service Boundaries (`import-linter`)** | 142 files, 592 deps | **4/4 contracts kept, 0 broken** |
| **Leakage Test Suite** | `tests/leakage/` | **110+ passed** (IST/UTC, PIT, grounding, calendar, S1) |
| **Full Test Suite & Coverage** | `tests/` | **220+ passed**, **85.08% coverage** (gate >= 80%) |

### Quantitative & Model Benchmarks (`[REPO]`)
- **Synthetic SPY Quant & Mock Research (`docs/report/README.md`):** OOS boundary `2025-01-17 UTC`, execution `2025-01-20` to `2025-05-19 UTC`, 5 bps/side, zero slippage/dividends: Calibrated Quant Stack Brier `0.2598`, net return `0.62%` (matched buy-and-hold); Mock single `4.04%`, vote `3.75%`, debate `4.04%`.
- **Tier 4 RL Router (`docs/benchmarks/tier4-h7.md`):** **`H7` Not Supported.** Overfit diagnostic `0.60` (> `0.20` rejection threshold); Fitted-Q scored `-0.00341` vs static quant `-0.00173`. Kept outside active routing per ADR-0005.
- **Tier 7 System 1 Laya (`docs/benchmarks/tier7-h9.md`):** 4 heads trained on RTX 4050 (3 seeds) achieved `100%` accuracy on synthetic fixture templates and `265.7 ms` p50 serial loopback latency (`H9` remains Inconclusive pending matched real-LLM baseline).
- **Live Free Hosted Groq Run & Replay:** `amlis run --hosted-provider groq --confirm-billing-disabled` (`openai/gpt-oss-120b`) executed at **`$0` (`0 micro-USD`)** and replayed offline byte-for-byte to ledger head `c704844181d70d7a57556edf640fe288b1de7e38d731ab25406ca17e93cf7c58`.
- **Private Massive SPY Preflight:** `amlis report market-sample --start 2026-12-01 --end 2026-12-09` captured `7` unadjusted daily SPY bars (`response_sha256` `ad73c52b2b68c89814a151b8c5940735d3d936cfb7c11d8fbe994755a921d1ed`).
- **Hypotheses (`docs/report/h1-h5.md`, `h6-h10.md`):** `H7` Rejected; `H1`–`H6`, `H8`–`H10` Inconclusive until full historical real-data study completes.

---

## System 1 Fine-Tuning (`convaiinnovations/laya`) `[REPO]`

AMLIS uses **[Laya](https://github.com/NandhaKishorM/laya)** (`laya==0.5.6`) as its local System 1 decision engine, pinned to the pretrained Apache-2.0 English encoder **[`convaiinnovations/laya`](https://huggingface.co/convaiinnovations/laya)** (ModernBERT-large, ~421M parameters, revision `246177e5cb70334c9831c0730864a93c836aac8f`).

```powershell
# 1. Export point-in-time dataset from a verified audit ledger
.\.venv\Scripts\amlis.exe system1 dataset path\to\paper.db --expected-head <HEAD> --code-version v1 --validation-start <ISO> --test-start <ISO> --embargo-seconds 86400 --output data\system1.json

# 2. Fine-tune a specific head on CUDA (RTX 4050 compatible with --cpu-optimizer)
.\.venv\Scripts\amlis.exe system1 train data\system1.json --dataset-sha256 <SHA256> --base artifacts\laya-base --task verifier_grounding --seed 17 --epochs 1 --cpu-optimizer --run-dir artifacts\grounding-17

# 3. Serve locally on loopback in advisory shadow mode
.\.venv\Scripts\amlis.exe system1 serve artifacts\grounding-17 --manifest-sha256 <MANIFEST_SHA256> --device cpu --port 8091
```

See [System 1 training guide](docs/guides/system1-training.md) and [Tier 7 H9 benchmark](docs/benchmarks/tier7-h9.md) for full reproducibility details.

## Honest Limits `[REPO]`

* **Synthetic baseline vs. real data:** End-to-end paper execution and benchmarks currently run on synthetic `SPY` bars (plus a 7-bar Massive `SPY` preflight sample and live public Crypto/FX spot quotes). Real multi-month historical evaluation (`H1`–`H10`) is still open.
* **RL Router (`H7`):** Disabled after failing the overfit diagnostic (`0.60 > 0.20`); static routing remains the default.
* **System 1 (`H9`):** Trained heads reach `100%` on synthetic templates, but remain outside the approval gates until benchmarked against a matched real LLM on independent labels.

## Structure
```
amlis/
├── apps/cli/                 # command-line entry point (DEMO mode only)
├── services/                 # one folder per plane/component, see services/<name>/README.md
│   ├── data_plane/
│   ├── feature_plane/
│   ├── evaluation/
│   ├── quant_ensemble/
│   ├── llm_research/
│   ├── knowledge/
│   ├── regime/
│   ├── rl_controller/
│   ├── router/
│   ├── risk_gate/
│   ├── compliance_gate/
│   ├── execution/
│   ├── ledger/
│   ├── trust_assurance/
│   ├── calibration/
│   ├── system1/
│   ├── observability/
├── libs/
│   ├── contracts/            # typed models shared by all services
│   ├── config/               # feature schema, asset config, regime definitions (YAML + loader)
│   └── common/               # point-in-time helpers, model registry
├── knowledge/okf/            # curated OKF Markdown bundles
├── tests/{unit,integration,leakage}/
├── infra/   data/   docs/{adr,guides,model_cards}/
└── .github/                  # CI, CODEOWNERS, PR and issue templates
```

## Branching Model & Workflow

AMLIS uses a two-tier release workflow ([ADR-0001](docs/adr/0001-branching-and-tier-workflow.md), [CONTRIBUTING.md](CONTRIBUTING.md)):

```text
[main]      ──(tier-0-done)──────────────────────────► (tier-1-done)
                 ▲                                         ▲
                 │ (Release PR when all criteria pass)     │
[develop]   ─────┴──────●─────────●─────────●──────────────┴────►
                        ▲         ▲         ▲
  (Squash PRs)          │         │         │
                 feat/T0.3     feat/T0.4   feat/T0.5
                 (Aditya)      (Vedant)    (Aditya)
```

- **`main`**: Tier releases only. Always green. Tagged `tier-N-done`. Nobody commits directly.
- **`develop`**: Integration branch. Always green. All feature/task branches originate from and merge into `develop`.
- **`<type>/<task-id>-<slug>`**: Short-lived task branch (e.g. `feat/T0.4-config-schema`).

### Daily Task Workflow
1. Switch to `develop` and pull latest: `git switch develop && git pull`
2. Create your task branch: `git switch -c <branch-name>`
3. Build, test, and run checks: `.\check.ps1` (or `make check`)
4. Open PR into **`develop`** (requires 1 approval + green CI)
5. Squash-merge and delete your task branch

---

## Tier & Task Branch Directory

Full details, points, and exit criteria are tracked in [docs/TASKS.md](docs/TASKS.md) and [docs/TIERS.md](docs/TIERS.md).

### Tier 0: Foundations (Target Milestone: `tier-0-done`)
| ID | Task | Owner | Branch Name | Done When |
|---|---|---|---|---|
| T0.1 | Dev environment, Makefile/PowerShell, README | Rushikesh | `feat/T0.1-dev-env` | Fresh clone to green checks on all machines |
| T0.2 | Branch protection, CODEOWNERS, CI green | Aditya | `feat/T0.2-repo-protection` | Branch rules active; CI green on empty repo |
| T0.3 | Contracts library: typed models and tests | Aditya | `feat/T0.3-contracts` | Spec contracts typed, frozen, unit-tested |
| T0.4 | Config & schema single source of truth | Vedant | `feat/T0.4-config-schema` | YAML configs + validating loader |
| T0.5 | Point-in-time market data adapter & store | Aditya | `feat/T0.5-pit-store` | Every record carries `knowable_at`; no future data |
| T0.6 | Data-integrity gate (staleness, range sanity) | Vedant | `feat/T0.6-integrity-gate` | Stale/corrupt feeds rejected with reasons |
| T0.7 | Macro calendar loader (CPI, NFP, rates) | Rushikesh | `feat/T0.7-macro-calendar` | Calendar loaded into point-in-time store |
| T0.8 | Technical indicator features (RSI, MACD) | Rushikesh | `feat/T0.8-tech-features` | Features match schema, pass leakage tests |
| T0.9 | Fundamental, sentiment & macro features | Vedant | `feat/T0.9-other-features` | Surprise vs consensus & shock flags per ts |
| T0.10 | Evaluation harness: backtest, cost model | Vedant | `feat/T0.10-eval-harness` | Reproducible backtest with stated window/costs |
| T0.11 | Permanent leakage-regression suite | Aditya | `feat/T0.11-leakage-suite` | Planted look-ahead bug caught by CI |
| T0.12 | Data-source comparison and ADR-001 | Rushikesh | `docs/T0.12-adr-asset-class` | ADR merged after team review |

### Tier 1: Quant Baseline (Target Milestone: `tier-1-done`)
| ID | Task | Owner | Branch Name | Done When |
|---|---|---|---|---|
| T1.1 | Baselines: buy-and-hold & simple momentum | Rushikesh | `feat/T1.1-baselines` | Runs in harness with cost model |
| T1.2 | Gradient-boosted tree model & training | Aditya | `feat/T1.2-gbt-model` | Trains on PIT features, outputs ModelPrediction |
| T1.3 | Sequence model (LSTM/TCN) on GPU | Vedant | `feat/T1.3-seq-model` | Trains and evaluates on held-out windows |
| T1.4 | Stacking meta-learner & calibrated probs | Aditya | `feat/T1.4-stacking` | Calibration error reported; abstain flag supported |
| T1.5 | Model registry: immutable versioned artifacts | Vedant | `feat/T1.5-model-registry` | Artifacts hashed/immutable; ledger references hash |
| T1.6 | Quant benchmark report command | Rushikesh | `feat/T1.6-quant-report` | `amlis report quant` prints metrics table |
| T1.7 | ADR-002: benchmark protocol | Rushikesh | `docs/T1.7-adr-benchmark` | ADR merged after team review |

### Tier 2: Multi-LLM Research Layer (Target Milestone: `tier-2-done`)
| ID | Task | Owner | Branch Name | Done When |
|---|---|---|---|---|
| T2.1 | LangGraph skeleton & cost tracking | Aditya | `feat/T2.1-graph-skeleton` | Graph runs end-to-end with mock provider |
| T2.2 | Analysts: technical and fundamental | Aditya | `feat/T2.2-analysts-a` | Structured reports with tool traces |
| T2.3 | Analysts: news, calendar, event/shock | Vedant | `feat/T2.3-analysts-b` | Calendar vs shock paths kept separate |
| T2.4 | Analysts: sentiment and company news | Rushikesh | `feat/T2.4-analysts-c` | Both agents produce schema-valid reports |
| T2.5 | Debate tier: bull, bear, base & facilitator | Vedant | `feat/T2.5-debate-tier` | Facilitator output recorded structurally |
| T2.6 | Layered memory & reflection step | Aditya | `feat/T2.6-memory-reflection` | Reflection reviews misses before next decision |
| T2.7 | OKF curated bundles & RAG store | Vedant | `feat/T2.7-okf-rag` | KnowledgeRef resolves to versioned Markdown |
| T2.8 | Prompt library and call logging | Rushikesh | `feat/T2.8-prompt-lib` | Prompts versioned in files; calls logged |
| T2.9 | Baseline arms: single-LLM, vote, TradingAgents | Vedant | `feat/T2.9-llm-baselines` | Three arms selectable in harness |

### Tier 3: Regime Detection (Target Milestone: `tier-3-done`)
| ID | Task | Owner | Branch Name | Done When |
|---|---|---|---|---|
| T3.1 | Three-state regime detector (HMM) | Aditya | `feat/T3.1-hmm-regime` | RegimeState emitted with valid probabilities |
| T3.2 | Event-shock anomaly detector (autoencoder) | Vedant | `feat/T3.2-shock-detector` | Flags shocks distinct from volatility drift |
| T3.3 | Detector evaluation plots and notebook | Rushikesh | `docs/T3.3-detector-eval` | Plots committed with findings note |
| T3.4 | Wire event flags into detectors | Aditya | `feat/T3.4-event-wiring` | Calendar drift & shocks are separate inputs |

### Tier 4: RL Regime Controller (Target Milestone: `tier-4-done`)
| ID | Task | Owner | Branch Name | Done When |
|---|---|---|---|---|
| T4.1 | RL environment (historical replay) | Vedant | `feat/T4.1-rl-env` | Gym env with bounded action space |
| T4.2 | Composite reward & overfit hypothesis test | Aditya | `feat/T4.2-reward-overfit` | Policies failing test rejected automatically |
| T4.3 | Training pipeline & policy versioning | Vedant | `feat/T4.3-rl-train` | Immutable versioned policies in RoutingAction |
| T4.4 | Static-router baseline & H7 evaluation | Aditya | `feat/T4.4-h7-eval` | Held-out comparison table reported |
| T4.5 | RL ADR and reward-hacking checklist | Rushikesh | `docs/T4.5-adr-rl` | ADR merged after team review |

### Tier 5: Risk, Compliance, Execution, Ledger (Target Milestone: `tier-5-done`)
| ID | Task | Owner | Branch Name | Done When |
|---|---|---|---|---|
| T5.1 | Deterministic risk gate | Aditya | `feat/T5.1-risk-gate` | No order placed without RiskDecision.approved |
| T5.2 | Compliance gate rule engine | Vedant | `feat/T5.2-compliance-gate` | ComplianceDecision produced independently |
| T5.3 | Paper execution gateway | Rushikesh | `feat/T5.3-paper-exec` | Paper execution in DEMO; LIVE blocked |
| T5.4 | Audit ledger (hash-chained, tamper-evident) | Aditya | `feat/T5.4-audit-ledger` | Tampering with entry fails verification |
| T5.5 | Ledger verification CLI command | Rushikesh | `feat/T5.5-ledger-verify` | `amlis ledger verify` reports broken links |
| T5.6 | Router coordination modes & pre-fetch | Vedant | `feat/T5.6-router` | All 4 coordination modes selectable |

### Tier 6: Trust & Assurance (Target Milestone: `tier-6-done`)
| ID | Task | Owner | Branch Name | Done When |
|---|---|---|---|---|
| T6.1 | Verifier pass (grounding check) | Aditya | `feat/T6.1-verifier` | Ungrounded reasoning flagged via VerifierResult |
| T6.2 | Stress-test agent | Vedant | `feat/T6.2-stress-test` | Breaking scenarios recorded |
| T6.3 | Calibration blender with abstention | Aditya | `feat/T6.3-calibration` | Abstain is a first-class output schema |
| T6.4 | Graded escalation (flag / reduce / halt) | Vedant | `feat/T6.4-graded-escalation` | Levels tied to documented triggers |
| T6.5 | Explainable ledger rationale generator | Rushikesh | `feat/T6.5-rationale` | Every ledger entry carries rationale |

### Tier 7: System 1 Fine-Tuning (Target Milestone: `tier-7-done`)
| ID | Task | Owner | Branch Name | Done When |
|---|---|---|---|---|
| T7.1 | Dataset builder from ledger logs | Aditya | `feat/T7.1-s1-dataset` | PIT labels, per-task splits |
| T7.2 | Fine-tuning pipeline (GPU) | Vedant | `feat/T7.2-s1-finetune` | Reproducible run, versioned weights |
| T7.3 | Task heads: escalation & shock severity | Vedant | `feat/T7.3-s1-heads-a` | Per-head accuracy on held-out split |
| T7.4 | Task heads: grounding & compliance | Aditya | `feat/T7.4-s1-heads-b` | Per-head accuracy on held-out split |
| T7.5 | Local serving & latency benchmark | Vedant | `feat/T7.5-s1-serve` | Synchronous local serving with latency stats |
| T7.6 | H9 results table: accuracy/latency/cost | Rushikesh | `docs/T7.6-h9-table` | Table committed with raw metrics |

### Tier 8: Hardening & Final Evaluation (Target Milestone: `tier-8-done`)
| ID | Task | Owner | Branch Name | Done When |
|---|---|---|---|---|
| T8.1 | Observability, health monitoring, drift | Aditya | `feat/T8.1-observability` | Health check reflects component status |
| T8.2 | CI hardening & coverage gates | Vedant | `feat/T8.2-ci-hardening` | Coverage threshold enforced in CI |
| T8.3 | Model cards and ADR index | Rushikesh | `docs/T8.3-model-cards` | Shipped models have cards; ADR index done |
| T8.4 | CLI polish and demo script | Rushikesh | `feat/T8.4-cli-polish` | One command runs full paper-trading demo |
| T8.5 | Final report: H1-H5 findings | Vedant | `docs/T8.5-report-a` | Verdicts for hypotheses H1-H5 |
| T8.6 | Final report: H6-H10 findings | Aditya | `docs/T8.6-report-b` | Verdicts for hypotheses H6-H10 |
| T8.7 | Final report compilation & formatting | Rushikesh | `docs/T8.7-report-format` | Formatted report compiled with figures |

---

## Read next
1. `CONTRIBUTING.md`: branches, commits, PR and review rules
2. `docs/TIERS.md`: what each tier must deliver before the next starts
3. `docs/TASKS.md`: detailed task definitions and point distributions
