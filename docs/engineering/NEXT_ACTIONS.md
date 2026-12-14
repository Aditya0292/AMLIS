# NEXT ACTIONS

[PROPOSED] Verify receipts and the baseline manifest before reuse. Repeat local TAT-QA evaluation from the root using python -m docs.benchmarks.tatqa_retrieval. Compare the pinned ranker with python -c "from docs.benchmarks.tatqa_ranker import run; print(run())" without overwriting its manifest.

[REPO] FRED and IEX captures completed. From the project root use python -m apps.cli.session_audit, python -m docs.benchmarks.macro and python -m docs.benchmarks.temporal_replay to reproduce cached evidence. See the [follow-up](../release/QUALIFICATION_2026_12_14.md).

[PROPOSED] Resolve SPY availability and corporate actions for 2021–2024 before backtesting. Never splice into Massive history. Prioritize adversarial date cases and human annotations before retraining. Follow the [roadmap](IMPLEMENTATION_ROADMAP.md).
