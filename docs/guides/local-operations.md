# Local operational checks

```powershell
amlis health artifacts/paper.db --expected-head $paperHead
amlis health artifacts/paper.db --expected-head $paperHead --research-db artifacts/research.db `
  --research-head $researchHead --model-port 8091 --model-sha256 $modelVersion
amlis report drift artifacts/drift-windows.json
```

[REPO] Store pinned ledger heads and the model manifest hash separately. The command reads a consistent audit snapshot in read-only mode. A missing or changed ledger is down, a halted paper account is degraded, and an optional model endpoint must respond on loopback with the pinned version. A non-healthy configured component returns exit status 2. The JSON exposes component states and counters and leaves out prompts, answers, tokens and headers.

[REPO] The research ledger reports terminal costs by timestamp and pricing version, plus started calls without a terminal event. A single timestamp may contain more than one research mode. The current ledger does not associate every provider call with a unique decision and mode. Recorded micro-USD are calculated with the ledger's configured pricing and do not establish provider invoice costs.

[REPO] The drift input contains `cutoff`, `reference` and `current`. Each window includes observations of the same feature, model and outcome horizon. Each item contains `feature`, `prediction`, `outcome`, `decided_at` and `settled_at`. The check requires at least 20 settled observations per window. It flags feature PSI at 0.25 and a Brier increase at 0.05. These are operator alerts. The paper desk continues to obtain risk and compliance approval through the established gates.
