# ADR-0006 · Paper desk approval and commit boundary

Status: locally implemented under the approved SPY demo scope. Independent review pending.

[REPO] The application wires trusted risk and compliance functions into the paper execution gateway. User input contains an order and its quote. The gateway obtains fresh risk approval for the exact content hashes, asks the independent OKF rules for clearance, and checks both references and expiry before proceeding. It treats each request ID as a one-time nonce. LIVE and the persistent halt flag prevent fills even if an injected gate returns an approval.

[REPO] SQLite serializes submissions with a write transaction. The gateway inserts its decision receipt before the fill, then appends the account state and fill to the audit chain. The decision, database-issued fill ID, account state and audit records commit together. An exception rolls back the whole transaction. The chain is checked before execution. Keep an expected head in a separate trusted location to detect truncation or a full rewrite.

[REPO] Limits are in `libs/config/defaults/paper.yaml`. The demo starts with USD 100,000 and charges 5 bps on each fill, rounded up to cents. Buy sizing is the smaller of 5% of marked equity and quarter-Kelly sizing with a symmetric payoff assumption. It applies 15% single-name and 20% correlated limits to the same SPY position. Buy-side drawdown limit is 10% against the highest recorded pre-fill equity. Reducing a position still requires both gates and an inactive halt flag. A quote is usable for up to 60 seconds, with approval expiring at the earlier of quote expiry and 30 seconds after decision time.

[REPO] Fills use the explicit synthetic mark and enforce the order's limit. The fixture assumes full-size execution at that mark. It provides no market liquidity or broker confirmation. The scope evaluates only SPY long/cash, so cross-asset correlation and real-market calibration remain outside the verified demo.

## Local verification commands

```powershell
$desk = Join-Path $env:TEMP ('amlis-desk-' + [guid]::NewGuid() + '.db')
amlis paper demo --db $desk --id demo-1
amlis ledger verify $desk
amlis paper halt --db $desk
amlis paper resume --db $desk
amlis paper route --coordination frontier_review
```

[REPO] The four static coordination modes can be selected independently of execution. Paper fills use the deterministic desk and its approval gates. Frontier selection in the CLI demonstrates the mode contract and performs no provider call. Learned routing remains outside the release path after the negative H7 result.
