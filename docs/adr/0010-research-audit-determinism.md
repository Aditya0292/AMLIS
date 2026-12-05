# ADR-0010 · Deterministic research audit records

[REPO] Research callers derive a replay scope from the workflow, starting ledger head and benchmark arm. A call ID is the SHA-256 of the compact JSON array containing that scope, a one-based call sequence and the prompt hash. Started and terminal records share an ID. Each retry obtains the next sequence number. Run independent replays against separate ledger files. The starting head distinguishes successive replays appended to one ledger.

[REPO] The hash chain commits the decision timestamp, call identity, provider and model, prompt hash, status, token counts, cost and price version. Elapsed time is process telemetry emitted through the research logger. The audit verifier validates historical rows in their original format, and the cost report reads both formats.

[REPO] I12 is tested for the deterministic mock workflow. A provider response that changes can legitimately change the ledger hash. Pin the actual starting and final heads with each benchmark record.

[REPO] For a variable provider, wrap the billed transport in `RecordingProvider` and configure the meter with the same explicit run ID. After capture, save the recording to permitted local artifact storage and anchor its SHA-256 beside the benchmark manifest. It contains provider and model identity, ordered request hashes and output limits, returned text, token counts, and recorded transport failures. The meter applies the same limits and schema validation during capture and replay.

[REPO] To verify a run, start from a fresh ledger for the genesis head or use a copy of the original ledger prefix. Pass the anchored recording and run ID to `ReplayProvider`, and require `assert_consumed()` after the workflow. Replay rejects mismatched requests and never calls the transport. The regression uses a local fixture transport. Use the original price schedule and application inputs when comparing heads.

[REPO] The optional local smoke uses one synthetic input through an already installed, digest-pinned Ollama model and validates an offline replay against the resulting head. Run `python -m docs.benchmarks.recorded_provider_smoke --help` for its explicit model, digest, run ID and artifact directory arguments. This smoke makes no billable hosted calls.
