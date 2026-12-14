# CURRENT STATE AUDIT

[REPO] 2026-12-14. Local Adeey at 35ba87f was clean before creating feat/T0.5-qualified-snapshots. No release inference from branch names. Inventory, installed packages and device details are under artifacts/baseline/35ba87f. The workspace planning pack predates this checkout. pyproject.toml now declares research, system1 and quant extras. Git history and packaged behavior take precedence over scaffold notes.

|Area|Evidence and qualification|
|---|---|
|T0|services/data_plane, libs/contracts and leakage suite implement UTC replay. Old Massive imports backdated availability. Rebuild any affected derived DB from original receipts into a new path.|
|T1|apps/cli/quant.py and services/quant_ensemble run synthetic CPU training. Stacking collapsed to 100% exposure.|
|T2|services/llm_research and apps/cli/desk.py connect LangGraph roles, review and advisory synthesis. The terminal roundtable includes synthetic signals. tests/integration/test_pipeline_replay.py exercises recorded failures and replay.|
|T3|services/regime and docs/benchmarks/tier3-findings.md describe experimental detectors. Real alarm precision unknown.|
|T4|services/rl_controller and docs/benchmarks/tier4-h7.md. Learned routing failed, retain bounded static control.|
|T5–6|services/risk_gate, compliance_gate, ledger, trust_assurance and apps/cli/paper.py support paper approvals and abstention. LIVE blocked.|
|T7|services/system1 and docs/benchmarks/tier7-h9.md document synthetic fine-tuning. Independent labels missing.|
|T8|apps/cli/operations.py, services/observability, check.ps1 and local CLI support health and checks. Shared deployment unqualified.|

[UNKNOWN] Neither exhaustive line-by-line security review nor hosted CI or WSL equivalence is certified. Baseline Windows file replacement failed under sandbox restrictions and passed unchanged outside them. A general Windows filesystem defect was not established.
