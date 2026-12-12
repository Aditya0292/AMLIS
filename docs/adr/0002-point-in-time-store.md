# ADR-0002 · Point-in-time market bars and revisions

- Status: proposed, pending independent review
- Date: 2026-11-21
- Decisions: D1, D2 and D3 in the workspace decision register

## Context

[REPO] A replay may use a market observation only after it became knowable. The earlier store implementation at `f4d4e1d` replaced an existing bar on matching close time. Once replaced, the original was unavailable even to a replay whose decision preceded the correction.

## Decision

The first fixture universe is one US equity ETF, SPY, with synthetic OHLCV data. The typed bar carries its UTC close time and the UTC time the observation became available. An observation may become available at close or later. A revision to a bar carries the same close time and its own availability time.

Store bar vintages in an append-only SQLite table using the Python standard library. A query always receives an explicit, timezone-aware `as_of` value. For each close time, return the observation with the latest `knowable_at` at or before `as_of`. If none qualify, omit the bar. The boundary is inclusive. Ingest order does not affect the result.

[PROPOSED] Key the initial table by symbol, close time and availability time. An identical repeat is idempotent and a conflicting observation at the same key is an error. Use exact UTC microseconds for timestamp ordering and return bars in close-time order. Keep the database behind a typed store interface.

## Acceptance evidence

- A later correction leaves the original visible before the correction's availability time, including when the correction is ingested first.
- A query at the exact availability time sees that observation. A query one microsecond earlier excludes it.
- An older close that arrives after the decision is absent from that decision's replay.
- Restarting the store preserves both the original and revised as-of results.
- Repeated input is idempotent and conflicting same-key input leaves the stored observation intact.

## Consequences

SQLite supports local durable replay. Any external provider will need an explicit policy for publication timestamps, historical revisions, and source permissions before its data can support evaluation. [UNKNOWN] A real historical feed and its policy have not been selected.
