# AMLIS handoff for Google Antigravity

[REPO] Updated 2026-12-10 against the local `feat/T8.4-terminal-install-v1` branch at `9a20bcf`. Open the nested `AMLIS` repository. The parent workspace contains `AGENTS.md` and `docs/ai/SESSION_LOG.md`. Preserve any local working changes. The earlier hosted CI result applies to `9d4563d`, not this local candidate.

## Paste this prompt into Antigravity

```text
Continue AMLIS using ANTIGRAVITY_HANDOFF.md as the project checkpoint. Read the applicable AGENTS.md, the parent workspace session log, and the current task brief before editing. Verify the branch and worktree. Work across the full application and use the build order in this handoff.

AMLIS is a zero-cash-spend, paper-only decision-support application. Keep the terminal install and run path available on PowerShell and Linux. The first scope is synthetic SPY. Use the connected SQLite store and paper ledger. Only deterministic risk and compliance can authorize a simulated fill. Keep LIVE blocked. Use only explicitly allowlisted free hosted APIs on non-billed accounts, with no paid or automatic model fallback. If free quota or zero-fee eligibility is unavailable, stop the hosted run safely and keep the offline run usable. No source datasets, tapes, secrets or weights in Git.

Reproduce the installed terminal run and desk demo first. Then complete the evidence handoff in the LangGraph handler. Pass analyst rationales and original evidence references into the debate, use the same handoffs in the benchmark and integrated path, and cover contradictory, missing and future-dated evidence. Keep replay versions explicit. Wire an opt-in hosted synthetic run through the existing free adapter. Verify one complete hosted debate and a pinned offline replay before expanding the conference. Follow the remaining phases and their acceptance checks. Keep CI keyless and independent of external inference. Keep licensed and holdout data out of hosted prompts and traces unless permissions are documented.

Write down exactly what was implemented, verified and deferred. Keep changes local unless publishing is separately authorized. No guide email or submission step is requested. Continue independently verifiable work when data rights, free quotas or release approval are unresolved.
```

## What AMLIS is becoming

[SPEC] A terminal-first, point-in-time research and paper decision-support desk. The target path is evidence intake, feature generation, quant and regime inference, research routing, agent conference, assurance, deterministic risk and compliance, simulated execution and a verifiable audit trail. Later outcomes feed evaluation. Every reported result carries its data window, costs, out-of-sample boundary and provenance.

[REPO] The synthetic path exists through the terminal, including the trained quant bundle, regime and shock inference, static router, eight LangGraph roles, assurance and SQLite audit. The simulated-fill path is also verified separately. [Architecture plan](docs/architecture-completion.md) · [Engineering report](docs/report/README.md)

| Area | Built and verified | Remaining |
| --- | --- | --- |
| Frontend and operator experience | [REPO] The frontend is a terminal CLI. `amlis run` shows paper mode, decisions, role sequence, attempts, simulated research cost, disposition and audit head. JSON is available for scripts. A local wheel was installed from outside the checkout. | [PROPOSED] Finish inspection of per-agent rationale, evidence, provider status and run history. If a browser frontend is required, add a local read-only dashboard backed by the same verified receipts. There is no browser UI in this checkout. |
| Backend and database | [REPO] Python services use local SQLite for point-in-time market bars, the calendar store, research/audit records and paper execution. Both gates, the kill switch and the audit verifier work locally. Model artifacts and response tapes are separate hashed files. | [PROPOSED] Wire scheduled-event execution, qualified historical input and later outcome capture. Verify restart and operational recovery together on the release candidate. |
| Agent AI pipeline | [REPO] The integrated graph runs technical, fundamental, calendar, shock, bull, bear, base and facilitator in that order. News, cross-asset, sentiment and company news also appear in the offline research benchmark. | [PROPOSED] Fill role-specific evidence channels, preserve rationales and citations across handoffs, align the two entry points, and finish trader synthesis, risk perspectives, memory and bounded scheduling. |
| Agent AI model calls | [REPO] The installed full pipeline uses a mock and replay transport. The research-provider abstraction, metering, free-only guards and single-call hosted synthetic smoke tests exist. | [PROPOSED] Run the full graph through an explicit free hosted synthetic mode, enforce account/model/fee eligibility and quota handling, and prove exact replay from its tape. |
| Observability and System 1 | [REPO] The terminal and local ledger expose run evidence. Laya heads have standalone training, serving and synthetic evaluation. LangSmith tracing is explicitly disabled in the graph handler. | [PROPOSED] Connect System 1 as advisory shadow, expose a local graph or trace view, and qualify opt-in LangSmith only if the account can be used at zero cost with synthetic-only trace data. |
| Real data and release | [REPO] Private Massive SPY sample capture is implemented. The protocol is a draft. Local package verification and earlier hosted CI are recorded separately. | [UNKNOWN] No verified real sample, frozen historical evaluation, or published release for this candidate. Qualify permitted free data, freeze before inspecting outcomes, and run the release checks on the same revision. |

### SQLite verification

[REPO] SQLite is already connected through Python's built-in driver. No standalone or paid database service is required. Read-only inspection of `artifacts/terminal-smoke-2026-12-10/replay/paper.db` showed 41 audit rows and zero paper fills. Both sample decisions abstained before opening an account. `artifacts/terminal-release-2026-12-10/ops-paper.db` contained `audit` and `paper_fills`, with two fill receipts from the desk demo. The demo's audit and initialized account passed health checks. The market-bar store used during replay is created in a temporary directory. [Storage](services/data_plane/store.py) · [Calendar](services/data_plane/calendar.py) · [Paper desk](services/execution/paper.py)

## LangGraph handler checkpoint

[REPO] `services/llm_research/graph.py` compiles a sequential `StateGraph` with shared typed report history, bounded recursion and disabled remote tracing. The benchmark uses `apps/cli/research.py`. The integrated handler is `recorded_debate` in `apps/cli/replay_ensemble.py`. Role names and prompts are in `libs/config/defaults/research.yaml`. `services/llm_research/provider.py` validates availability times, expected roles and citation IDs; it meters attempts and logs call outcomes.

[REPO] The facilitator currently receives stance labels. A review probe confirmed that two same-stance reports with different rationales and citations become identical downstream evidence. The benchmark slices the available report history. The integrated path passes all earlier reports to its debate nodes. The integrated fundamental and calendar channels are empty. The mock does not interpret the shock message, and ensemble grounding uses a technical-report proxy. [Debate conversion](services/llm_research/debate.py) · [Integrated decision](apps/cli/replay.py)

[PROPOSED] Use a shared, explicit handoff by role. Preserve the role, rationale, citations and availability metadata, and give assurance a trace to the original evidence. Verify that conflicting arguments change facilitator inputs, missing analysts are handled explicitly, and invalid or unavailable evidence produces a reproducible abstention. Use named modules when a role has distinct logic. Keep provider validation and replay common. This project documentation belongs beside the handler and in the handoff. Agent prompts should contain only the role instructions and approved decision evidence.

## Development history and evidence

| Checkpoint | Evidence |
| --- | --- |
| Foundations through paper assurance | [REPO] Typed point-in-time contracts and stores, leakage checks, synthetic boosted trees and temporal model, calibrated stack, regime and shock detectors, static route, deterministic approvals, kill switch and append-only audit. |
| Deterministic research | [REPO] `e9d7bdb` derives call IDs from run ID, sequence and prompt hash, with elapsed time kept outside the hashed payload. `5cbf3b7` adds recorded-provider replay. |
| Hosted free synthetic smoke | [REPO] Earlier separate recordings replayed locally for Groq GPT-OSS 120B, Groq Qwen 3.8 27B and OpenRouter Nemotron 3 Ultra. This does not establish current free eligibility or full-graph behavior. The draft primary uses GPT-OSS only; the other models are exploratory. See `docs/free-hosted-study-protocol.md`. |
| Integrated local release candidate | [REPO] `1d56818` adds pinned trained synthetic replay and the debate. `ac99a25` adds private SPY sample capture, `807a9d9` documents the Massive reply, and `9a20bcf` packages the terminal path. Windows `check.ps1` passed 203 tests, including 108 leakage tests, at 83.45% coverage. A subsequent focused agent review passed 27 tests. |
| Cross-platform and release | [REPO] The installed command ran on Windows and WSL. Replaying identical pinned inputs matched the Windows ledger head on WSL. Fresh training on WSL produced different snapshot and model digests. Earlier hosted CI was green on `9d4563d`. [Earlier hosted run](https://github.com/Aditya0292/AMLIS/actions/runs/47640399122) |
| Sample evaluation | [REPO] Quant report in `artifacts/terminal-smoke-2026-12-10/quant.txt`. Synthetic out-of-sample boundary 2025-01-17 UTC. Execution marks 2025-01-20 through 2025-05-19 UTC, 5 bps per side, zero slippage, dividends or cash yield. Separate benchmark results describe synthetic data only. H7 did not qualify the experimental router and H9 remains inconclusive. |

## Reproduce the local checkpoint

Run from the nested `AMLIS` directory. Choose a fresh output directory.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install ".[quant,research]"
.\.venv\Scripts\amlis.exe run --output artifacts\antigravity-terminal
.\.venv\Scripts\amlis.exe demo
$runEvidence = Get-Content artifacts\antigravity-terminal\replay\evidence.json -Raw | ConvertFrom-Json
.\.venv\Scripts\amlis.exe ledger verify artifacts\antigravity-terminal\replay\paper.db --expected-head $runEvidence.ledger_head
```

[REPO] See [README quickstart](README.md#quickstart) for Linux and developer checks. For cross-platform byte-for-byte evidence, use `amlis replay` with the same explicit run ID, model registry and hash, snapshot hash, tape and tape hash. Read the values from `artifacts/terminal-smoke-2026-12-10/replay/evidence.json`. The known Windows replay head is `549576abf60eb4ce2c65c49fdc9fb3f6afcd1d824c8e3bf6ffb7febfc2893f0c`. The WSL fresh-training manifest and wheel are under `artifacts/terminal-release-2026-12-10/`. These local artifacts may be absent on another machine.

## Remaining work in build order

1. **Shared, evidence-linked debate.** [PROPOSED] Make each role's input and missing-evidence behavior explicit. Carry individual arguments through facilitation and verification. Add regressions for differing rationales with equal stances, unsupported citations, and mismatches between benchmark and replay. Preserve the existing versioned replay evidence when prompts or schemas change.
2. **One full free hosted synthetic run.** [PROPOSED] Reuse the existing adapter and explicit run IDs. Reserve quota for a decision and its retries. Confirm zero-billing eligibility, cap output, and halt on ambiguous eligibility or an unexpected charge. Save the allowed responses outside Git and replay to the same head. Stop matched evaluation arms together when any cannot finish. Keep the keyless run usable without provider availability.
3. **Conference and operator visibility.** [PROPOSED] Add trader synthesis and advisory risk perspectives, schedule known events separately from shocks, connect versioned knowledge and restartable point-in-time memory, and only then parallelize independent analysts with bounded dispatch and stable ordering. Expose role status, sources, rationale, attempts and failure reasons through the terminal/JSON. Qualify any local UI or eligible synthetic-only tracing against the same evidence. Integrate the four System 1 heads in advisory shadow with digest, deadline and safe fallback checks.
4. **Private SPY evidence and evaluation.** [PROPOSED] Verify the replacement market-data credential, plan entitlements, coverage and data permissions locally. Start with unadjusted bars, separate splits/dividends and time-aware macro/event vintages as available. Keep licensed and holdout data out of hosted prompts and traces. Freeze the eligible window, seeds and sample hashes, comparator, costs, held-out data hash and evaluation rules before inspecting outcomes. Report uncertainty and label inconclusive results. The proposed calendar draw and dates in the [draft protocol](docs/free-hosted-study-protocol.md) are not a frozen holdout.
5. **Release the demo.** [PROPOSED] Run fresh Windows/Linux install, keyless CI and fault/recovery checks on the same candidate. Verify the initialized desk health, simulated fills, audit head, persisted halt and LIVE veto. Publish an identifiable revision and wheel checksum when authorized. Preserve the project scope of zero out-of-pocket cost and paper execution.
