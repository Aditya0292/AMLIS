# POINT IN TIME POLICY

[REPO] Include only records with knowable_at <= decision UTC. For a Massive download, 21:00 UTC is a conservative session label, never proof of historical availability. The CLI requires the sibling capture receipt and validates the raw checksum. Direct library callers must supply trustworthy receipt time or use the ingestion cutoff. Receipts are locally controlled, so protect a separate manifest externally.

[PROPOSED] Keep sources separate until calendars, gaps, adjustments and publication evidence are checked. A revision enters only at documented availability. Exclude unverified vintages. Never backdate macro releases to observation dates or current filing facts to prior periods. Never use public QA documents as historical market signals.
