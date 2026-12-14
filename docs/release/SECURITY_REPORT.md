# SECURITY REPORT

[REPO] apps/cli/desk.py previously allowed presence of a Groq key to cause terminal query dispatch. Interactive queries now run locally. Programmatic hosted calls require explicit billing confirmation and pass through the free provider guard. Roundtable labels synthetic technical and fundamental inputs. tests/unit/test_query_and_cache.py checks unwanted dispatch. Keep untrusted queries offline.

[REPO] tests/integration/test_pipeline_replay.py covers replay, outage, gate exceptions and ledger failures. tests/integration/test_ledger_copy.py verifies pinned restore and refuses destination reuse. tests/integration/test_market_sample.py rejects changed bytes. These tests have bounded scope.

[UNKNOWN] Prompt injection, malicious documents and invented citations may corrupt advice. Restrict retrieved text to evidence, deny tool authority and verify claims independently. A compromised host can replace data and local checksums together. Anchor externally before trusting recovery. Stale approval, duplicate execution under concurrency, malicious replay, cache isolation and resource exhaustion need independent adversarial testing. No shared use or external telemetry. Rotate exposed credentials.
