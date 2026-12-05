# ADR-0010 · Deterministic research audit records

[REPO] Research callers derive a replay scope from the workflow, starting ledger head and benchmark arm. A call ID is the SHA-256 of the compact JSON array containing that scope, a one-based call sequence and the prompt hash. Started and terminal records share an ID. Each retry obtains the next sequence number. Run independent replays against separate ledger files. The starting head distinguishes successive replays appended to one ledger.

[REPO] The hash chain commits the decision timestamp, call identity, provider and model, prompt hash, status, token counts, cost and price version. Elapsed time is process telemetry emitted through the research logger. The audit verifier validates historical rows in their original format, and the cost report reads both formats.

[REPO] I12 is tested for the deterministic mock workflow. A provider response that changes can legitimately change the ledger hash. Pin the actual starting and final heads with each benchmark record.
