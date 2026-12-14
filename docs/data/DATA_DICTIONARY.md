# DATA DICTIONARY

[REPO] Massive bars.json contains t (epoch milliseconds), o/h/l/c in USD and v in provider volume units. evidence.json binds response_sha256, requested_start, requested_end, observed_at UTC and bar_count. services/data_plane/ingest.py maps SPY to OHLCVBar with timestamp as session label and knowable_at as receipt. Keep provenance with the sidecar and isolate source databases.

[REPO] apps/cli/history.py stores separate raw IEX pages with params, received, body and sha256. Manifest pins ordered page hashes, feed, adjustment, row count and latest receipt. Quarantined pages cannot seed the paper desk automatically.

[REPO] TAT-QA document contains table, paragraphs with order and text, questions with question text and rel_paragraphs. The latter provides supervision only. No trading timestamp is assigned.
