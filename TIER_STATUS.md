# AMLIS Tier-Wise Status & Remaining Work

[REPO] Snapshot verified against local branch `feat/T8.4-terminal-install-v1` (commit `9a20bcf`) and [ANTIGRAVITY_HANDOFF.md](ANTIGRAVITY_HANDOFF.md) on **2026-12-10**.

> **Important scope note `[REPO]`:** Almost all implemented pipelines (Tiers 0–8) are **verified on synthetic SPY fixtures and mock/recorded LLM providers** with SQLite persistence. **Real market-data evaluation, full free-hosted multi-LLM debate, and final hypothesis verdicts (H1–H10)** remain open or inconclusive. `LIVE` trading is permanently blocked; AMLIS is paper-only decision support.

---

## Summary by Tier

| Tier | Name | Code & Synthetic Status | Real-Data / Release Status | Primary Remaining Work |
|---|---|---|---|---|
| **Tier 0** | Foundations | **Done** (`T0.1`–`T0.12` implemented, 108 leakage tests) | **Partial** (`T0.5` private SPY sample command added, unverified key) | Qualify private SPY feed & corporate actions; freeze real-data window |
| **Tier 1** | Quant Baseline | **Done** (`T1.1`–`T1.7` implemented & benchmarked on synthetic SPY) | **Open** (synthetic only; stack stayed 100% long) | Re-evaluate on qualified historical SPY bars |
| **Tier 2** | Multi-LLM Research Layer | **Done (Local/Opt-in Hosted)** (`T2.1`–`T2.9` evidence-linked debate, 16 prompts, OKF/memory wiring, bounded batching, `--hosted-provider` + `QuotaGuard`) | **Open** (awaiting live `$0` free-key run & real-data `H1`–`H5` arms) | Run one live full-graph `--hosted-provider` synthetic debate with `.env` key, then run real-data `H1`–`H5` study |
| **Tier 3** | Regime Detection | **Done** (`T3.1`–`T3.4` HMM + shock autoencoder + plots) | **Open** (synthetic fixtures only) | Validate on real historical regimes and shocks |
| **Tier 4** | RL Regime Controller | **Done (Negative Result)** (`T4.1`–`T4.5` built; H7 rejected by overfit gate) | **Excluded from active route** | Keep static router as default per ADR-0005 unless H7 passes on real data |
| **Tier 5** | Risk, Compliance, Execution, Ledger | **Done** (`T5.1`–`T5.6` deterministic gates, paper desk, hash-chained SQLite ledger, scheduled-event prefetch in `replay`) | **Done (Synthetic)** | Run on real SPY & NSE/global feeds |
| **Tier 6** | Trust & Assurance | **Done** (`T6.1`–`T6.5` verifier with `trace_original_citations`, stress-test, calibration/abstention, escalation, rationale) | **Partial** (synthetic fixture & controlled codes) | Measure `H10` opportunity cost on real market feed; optionally test LLM-written advisory rationales |
| **Tier 7** | System 1 Fine-Tuning | **Done (Fixture + Shadow)** (`T7.1`–`T7.6` 4 Laya heads trained on RTX 4050, loopback served, `system1_shadow` wired in `replay`) | **Inconclusive (H9)** (synthetic templates; no matched LLM comparator) | Run matched LLM baseline & real independent labels for `H9` |
| **Tier 8** | Hardening & Final Evaluation | **Partial** (`T8.1`–`T8.4` observability, CI, model cards, `amlis run`/`demo`/`desk`/`data ingest`) | **Open (`T8.5`–`T8.7`)** (H1–H6, H8–H10 inconclusive; H7 rejected) | Complete real-data H1–H10 study, fresh Windows/Linux release checks, and final report |

---

## Detailed Task Breakdown (`T0.1` – `T8.7`)

### Tier 0: Foundations (`docs/TIERS.md`, `docs/TASKS.md`)
| ID | Task | Status | Done `[REPO]` | Remaining `[PROPOSED]` / `[UNKNOWN]` |
|---|---|---|---|---|
| `T0.1` | Dev environment, Makefile/PowerShell, README | **Done** | `Makefile`, `check.ps1`, `pyproject.toml`, `README.md` quickstart verified on Windows & WSL | Re-verify fresh install on release candidate commit |
| `T0.2` | Branch protection, CODEOWNERS, CI green | **Done** | `.github` workflows & ruleset `28864910` (Windows + Linux CI green at `1eac4d1`) | Remote `develop` ref was absent when checked; verify before tier release |
| `T0.3` | Contracts library (`libs/contracts`) | **Done** | Typed, frozen Pydantic models unit-tested across services | No changes unless required by conference/evidence handoff |
| `T0.4` | Config & schema single source of truth | **Done** | YAML configs in `libs/config` + validating loader | Keep synced if new roles/providers are added |
| `T0.5` | Point-in-time market data store (`knowable_at`) | **Partial** | SQLite PIT store (`services/data_plane/store.py`) + private Massive SPY sample command (`amlis report market-sample`) | Verify replacement Massive API key, entitlements, coverage, and corporate actions; freeze real SPY sample |
| `T0.6` | Data-integrity gate | **Done** | Staleness, range sanity, and cross-source checks in `services/data_plane` + leakage tests | Validate against live/private SPY feed once ingested |
| `T0.7` | Macro calendar loader | **Done** | PIT calendar store (`services/data_plane/calendar.py`) + vintage tests | Populate with qualified historical macro vintages for real-data study |
| `T0.8` | Technical indicator features | **Done** | RSI, MACD, MAs, volatility in `services/feature_plane` + leakage tests | None for synthetic SPY |
| `T0.9` | Fundamental, sentiment & macro features | **Done** | Surprise-vs-consensus & shock flags implemented & tested | Wire live/historical fundamental & sentiment feeds for real-data study |
| `T0.10` | Evaluation harness (backtest, cost model) | **Done** | Rolling backtest with 5 bps/side cost model in `services/evaluation` | Run on frozen historical SPY window |
| `T0.11` | Permanent leakage-regression suite | **Done** | 108 tests in `tests/leakage/` enforced by `check.ps1` / `make check` | Maintain coverage for new handoff/memory features |
| `T0.12` | Data-source comparison & ADR-001/003 | **Done** | ADRs `0002` (PIT store) and `0003` (initial asset class: SPY) | Expand beyond SPY only after SPY release |

### Tier 1: Quant Baseline
| ID | Task | Status | Done `[REPO]` | Remaining `[PROPOSED]` / `[UNKNOWN]` |
|---|---|---|---|---|
| `T1.1` | Baselines (buy-and-hold, momentum) | **Done** | Implemented in harness with 5 bps/side cost model | Re-run on real SPY holdout |
| `T1.2` | Gradient-boosted tree model | **Done** | Boosted stumps trained on PIT features (`services/quant_ensemble`) | Re-evaluate on real SPY |
| `T1.3` | Sequence model (LSTM/TCN) on GPU | **Done** | Temporal CNN trained on CUDA/CPU (`amlis report quant`) | Re-evaluate on real SPY |
| `T1.4` | Stacking meta-learner & calibration | **Done** | Logistic stack + probability calibration + abstain flag (0.2598 Brier on synthetic holdout) | Tune/evaluate on real SPY (synthetic stack stayed 100% long) |
| `T1.5` | Immutable model registry | **Done** | SHA-256 hashed artifacts in `libs/common` referenced by ledger | None |
| `T1.6` | Quant benchmark report command | **Done** | `amlis report quant` prints metrics, window, costs, and hashes | None |
| `T1.7` | ADR-004: benchmark protocol | **Done** | `docs/adr/0004-quant-benchmark.md` & `docs/model_cards/tier1-quant.md` | Freeze real-data OOS window before inspecting outcomes |

### Tier 2: Multi-LLM Research Layer
| ID | Task | Status | Done `[REPO]` | Remaining `[PROPOSED]` / `[UNKNOWN]` |
|---|---|---|---|---|
| `T2.1` | LangGraph skeleton, provider abstraction, cost tracking | **Partial** | `services/llm_research/graph.py` sequential `StateGraph`; `provider.py` metering & free-only guards; single-call hosted smokes for Groq GPT-OSS 120B, Groq Qwen 3.8 27B, OpenRouter Nemotron | Run **one complete full-graph free hosted synthetic debate** with quota reservation, fee-eligibility check, and exact tape replay |
| `T2.2` | Analysts: technical & fundamental | **Partial** | Both roles in `libs/config/defaults/research.yaml` and graph | Integrated fundamental evidence channel is currently empty; populate & preserve rationales/citations |
| `T2.3` | Analysts: news, calendar, event/shock, cross-asset | **Partial** | Calendar & shock in integrated graph; news & cross-asset in offline benchmark | Integrated calendar channel is empty; mock ignores shock message; align benchmark and integrated replay |
| `T2.4` | Analysts: sentiment & company news | **Partial** | Present in offline research benchmark (`apps/cli/research.py`) | Wire into integrated conference path with bounded parallel dispatch |
| `T2.5` | Debate tier: bull, bear, base & facilitator | **Partial** | All 4 nodes run sequentially in `graph.py` | **Critical gap `[REPO]`:** `debate.py` passes stance labels without rationales/original citations; fix handoff + add trader synthesis & risky/neutral/safe perspectives |
| `T2.6` | Layered memory & reflection | **Partial** | Memory/reflection module & leakage test (`test_research_memory.py`) exist | Connect durable restartable PIT memory & OKF evidence into live/integrated prompts |
| `T2.7` | OKF curated bundles & RAG store | **Done (Local)** | `services/knowledge` + `knowledge/okf/` + `test_knowledge_resolver.py` | Wire versioned OKF evidence into integrated debate prompts |
| `T2.8` | Prompt library & call logging | **Done** | `libs/config/defaults/research.yaml`, deterministic call IDs (`ADR-0010`), tape replay | Preserve replay version compatibility when prompts/schemas change |
| `T2.9` | Baseline arms (single, vote, TradingAgents-style) | **Done (Mock)** | `amlis report research` runs single, vote, debate on synthetic holdout with mock provider | Run matched real-provider arms on frozen real SPY window for H1–H5 |

### Tier 3: Regime Detection
| ID | Task | Status | Done `[REPO]` | Remaining `[PROPOSED]` / `[UNKNOWN]` |
|---|---|---|---|---|
| `T3.1` | Three-state HMM regime detector | **Done (Synthetic)** | `services/regime` emits `RegimeState` with valid probabilities | Validate on real market regimes |
| `T3.2` | Event-shock anomaly detector (autoencoder) | **Done (Synthetic)** | Rank-one shock autoencoder in `services/regime` | Group repeated alarms within reconstruction window before acting |
| `T3.3` | Detector evaluation plots & notebook | **Done** | `docs/benchmarks/tier3-regime.ipynb`, `.png` plots, `tier3-findings.md` | Add real-data detector findings |
| `T3.4` | Wire scheduled-vs-unscheduled flags | **Done** | Separate calendar drift vs shock inputs tested (`test_regime_events.py`) | None |

### Tier 4: RL Regime Controller (Extended Objective)
| ID | Task | Status | Done `[REPO]` | Remaining `[PROPOSED]` / `[UNKNOWN]` |
|---|---|---|---|---|
| `T4.1`–`T4.5` | RL env, overfit test, CUDA training, H7 eval, ADR | **Done (H7 Rejected)** | `services/rl_controller`, `docs/adr/0005-offline-routing.md`, `docs/benchmarks/tier4-h7.md`. Overfit diagnostic = `0.60` (> `0.20` threshold); learned policy scored `-0.00341` vs static quant `-0.00173` | **Kept outside active execution.** Only revisit if H7 passes on real data |

### Tier 5: Risk, Compliance, Execution, Ledger
| ID | Task | Status | Done `[REPO]` | Remaining `[PROPOSED]` / `[UNKNOWN]` |
|---|---|---|---|---|
| `T5.1` | Deterministic risk gate | **Done** | `services/risk_gate` (sizing, limits, kill switch, no ML/network imports) | None |
| `T5.2` | Compliance gate rule engine | **Done** | `services/compliance_gate` runs independently after risk | None |
| `T5.3` | Paper execution gateway (`DEMO`/`LIVE` block) | **Done** | `services/execution/paper.py`; `LIVE` permanently blocked; rollback on ledger failure | None |
| `T5.4` | Hash-chained SQLite audit ledger | **Done** | `services/ledger` append-only SHA-256 chain; verified across Windows & WSL | None |
| `T5.5` | Ledger verification CLI | **Done** | `amlis ledger verify` detects tampered or broken links | None |
| `T5.6` | Router: coordination modes & pre-fetch | **Partial** | All 4 static modes selectable; `amlis replay` & `amlis paper route --calendar-csv` preview work | Execute scheduled-event prefetch jobs inside integrated replay |

### Tier 6: Trust & Assurance
| ID | Task | Status | Done `[REPO]` | Remaining `[PROPOSED]` / `[UNKNOWN]` |
|---|---|---|---|---|
| `T6.1` | Verifier pass | **Done (Proxy)** | `services/trust_assurance` flags ungrounded reasoning | Ensemble grounding currently uses a technical-report proxy; trace to original analyst citations |
| `T6.2` | Stress-test agent | **Done (Local)** | Records breaking scenarios (`services/trust_assurance`) | Connect evidence-linked stress challenge in integrated debate |
| `T6.3` | Calibration blender & abstention | **Done (Synthetic)** | Abstention is first-class; H10 synthetic benchmark in `tier6-h10.md` | Measure H10 opportunity cost on independent real market feed |
| `T6.4` | Graded escalation (flag / reduce / halt) | **Done** | Trigger-based escalation wired to paper desk & persistent halt | None |
| `T6.5` | Explainable ledger rationale | **Done (Codes)** | Controlled reason codes recorded on every ledger entry | Optionally test LLM-written advisory rationale text alongside deterministic codes |

### Tier 7: System 1 Fine-Tuning (Laya)
| ID | Task | Status | Done `[REPO]` | Remaining `[PROPOSED]` / `[UNKNOWN]` |
|---|---|---|---|---|
| `T7.1`–`T7.5` | Dataset builder, CUDA fine-tune, 4 heads, local serve | **Done (Fixture)** | `services/system1`: 4 Laya heads trained on RTX 4050 (100% synthetic fixture accuracy; 265.7 ms p50 serial / 1,124.1 ms p95 concurrent loopback) | Integrate System 1 in **advisory shadow mode** with digest/deadline/fallback checks |
| `T7.6` | H9 results table | **Partial (Inconclusive)** | `docs/benchmarks/tier7-h9.md` & raw JSON measurements committed | Add matched LLM baseline & real independent labels to resolve H9 |

### Tier 8: Hardening & Final Evaluation
| ID | Task | Status | Done `[REPO]` | Remaining `[PROPOSED]` / `[UNKNOWN]` |
|---|---|---|---|---|
| `T8.1` | Observability, health, drift, cost | **Done** | `services/observability`, `amlis health`, per-decision cost metering | Qualify opt-in zero-cost synthetic-only LangSmith tracing if desired |
| `T8.2` | CI hardening & coverage gates | **Done** | `check.ps1` / `make check` + GitHub Actions (83.45% coverage, 203 tests) | Re-run hosted CI on final release candidate |
| `T8.3` | Model cards & ADR index | **Done** | `docs/model_cards/` (5 cards) & `docs/adr/` (10 ADRs) | Update if new real-data models/decisions are added |
| `T8.4` | CLI polish & one-command demo | **Done (Synthetic)** | `amlis run` & `amlis demo` packaged as wheel (`artifacts/terminal-release-2026-12-10/`) | Add CLI/JSON inspection of per-agent rationale, evidence, and provider status |
| `T8.5` | Final report: H1–H5 verdicts | **Open (Inconclusive)** | `docs/report/h1-h5.md` & `docs/free-hosted-study-protocol.md` drafted | Run matched real-data & free-hosted LLM study to resolve H1–H5 |
| `T8.6` | Final report: H6–H10 verdicts | **Partial** | `docs/report/h6-h10.md`: H7 rejected; H6, H8, H9, H10 inconclusive | Resolve H6, H8, H9, H10 on real data + matched baselines |
| `T8.7` | Final report compilation & formatting | **Partial** | `docs/report/README.md` compiled with synthetic evidence | Compile final department-format report after real-data study & release checks |

---

## Recommended Next Build Order (`ANTIGRAVITY_HANDOFF.md`)

1. **Shared, evidence-linked debate:** Preserve role, rationale, citations, and availability metadata through `services/llm_research/debate.py` and `graph.py`; populate fundamental/calendar channels; add regressions for equal-stance/different-rationale and missing/future-dated evidence.
2. **One full free hosted synthetic run:** Run the full 8-role graph through the existing free adapter (`Groq` / `OpenRouter`) with quota reservation, `$0` billing guard, and exact tape replay.
3. **Conference & operator visibility:** Add trader synthesis, risk perspectives, scheduled-event execution, OKF/PIT memory wiring, bounded parallel analysts, terminal/JSON rationale inspection, and System 1 advisory shadow mode.
4. **Private SPY evidence & evaluation:** Verify replacement Massive key & data permissions, freeze historical window before inspecting outcomes, and run the H1–H10 comparator study.
5. **Release the demo:** Fresh Windows/Linux install checks, keyless CI, fault/recovery verification, and final report compilation.
