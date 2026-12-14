# DEPLOYMENT GUIDE

[REPO] Private single-user Windows research setup from the repository root. Use Python 3.12.7 for parity. For an existing environment omit installation. No API keys needed for synthetic replay.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev,quant]"
.\check.ps1
.\.venv\Scripts\amlis.exe replay --run-id local-rc1 --output artifacts/rc1-replay
$head = (Get-Content artifacts/rc1-replay/evidence.json -Raw | ConvertFrom-Json).ledger_head
.\.venv\Scripts\amlis.exe health artifacts/rc1-replay/paper.db --expected-head $head
.\.venv\Scripts\python.exe -m apps.cli.ledger_copy artifacts/rc1-replay/paper.db artifacts/backup.db --expected-head $head
.\.venv\Scripts\python.exe -m apps.cli.ledger_copy artifacts/backup.db artifacts/restored.db --expected-head $head
```

[PROPOSED] In an incident use a separately retained trusted head. Stop writers, use fresh destinations, discard failed outputs from consideration and verify health before switching paths. Keep the original. For Linux use .venv/bin executables and make check. Clean installations and Linux recovery are unverified. Keep LangSmith tracing disabled.
