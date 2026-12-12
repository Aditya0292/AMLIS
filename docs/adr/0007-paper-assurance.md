# ADR-0007 · Advisory decision and paper execution

Status: locally implemented under the approved Tier 6 scope. Independent review pending.

[REPO] The application combines structured grounding, point-in-time calibration and deterministic stress tests into a typed assurance decision. Abstention carries a flat direction, zero size and a rationale. The allowed direction must agree with the order side. A size reduction rounds down to whole shares, and zero shares produces an abstention.

[REPO] The paper demo appends an advisory receipt before attempting submission. An abstention records the receipt alone. If the rationale formatter rejects its inputs, the app records an abstention with a rationale-unavailable flag. For a permitted submission the receipt binds the exact final order and quote by hash. The desk verifies the chain and binding inside the write transaction that evaluates risk and compliance. Both deterministic gates still have veto power. The advisory record survives an execution rollback, so an audit reader can distinguish the proposal from a committed fill.

[REPO] A proposal-level halt applies to one decision. The Tier 5 operator halt remains persistent and continues to block execution. Trusted callers of the lower-level `PaperDesk.submit` API retain the existing direct gate workflow. The CLI demo uses the assured path for every scenario.

[REPO] The whole demo uses synthetic inputs, a fixed injected clock and the existing SPY paper limits. The evaluation protocol and documented trigger thresholds are in `docs/benchmarks/tier6-h10.md`.
