# Tier 7 · Local System 1 evaluation

[REPO] **Real-data H9 remains inconclusive.** All four Laya heads completed three full fine-tunes on the RTX 4050. The synthetic corpus repeats teaching templates with varied numerical references. Its results establish reproducible training and serving on the fixture. A matched, real LLM reference and end-to-end policy replay with real independent labels are still missing.

## Protocol

[REPO] The pinned synthetic bundle is `5319685a933ad1f04a576e2e6468b4db80fe46fc8965a01a475c6916ca479a0c`. Training decisions run from January 1 to February 1, 2025. Validation runs February 11 to 18. The test boundary is March 2 at 21:00 UTC, followed by a one-day embargo. The holdout runs March 3 to 10 at 21:00 UTC. Costs include no market execution or provider charges. Local hardware, energy and depreciation costs were unmeasured.

[REPO] All Laya runs use seeds 17, 29 and 61, one epoch, the pinned Laya base, CUDA forward and backward passes, CPU AdamW state, micro-batch one and accumulation eight. A separate seed-17 grounding run reproduced the exact `model.safetensors` hash. An upstream scheduler warning indicates that mixed-precision gradient scaling skipped an early optimizer step. Grounding's fit also had fewer calibration items than the upstream minimum, so its temperature stayed at the default.

| Task | Test rows per seed | Laya test accuracy, all seeds | Majority | TF-IDF logistic | Small trained encoder |
|---|---:|---:|---:|---:|---:|
| Router escalation | 32 | 100% | 25% | 100% | 100% |
| Event severity | 24 | 100% | 33.3% | 100% | 100% |
| Verifier grounding | 16 | 100% | 50% | 50% | 81.25% |
| Compliance warning | 16 | 100% | 50% | 100% | 100% |

[REPO] Accuracy includes abstentions in its denominator. Every Laya run reached full fixture coverage. The cheap controls equalled Laya for three tasks. The grounding result merits a harder, independently collected test with claims that vary in phrasing, source and timing.

[REPO] For the grounding seed-17 checkpoint, synchronous CPU loopback HTTP latency on the same test window was 265.7 ms p50 and 276.9 ms p95 and p99 across 16 serial requests. The JSON records each timed request, per-run class results, calibration diagnostics and in-process latency. No vendor cost or latency is inferred from these measurements. [Raw numeric evidence](tier7-h9-measurements.json)

[REPO] On the same offline March 3–10 holdout, four concurrent clients produced 1,124.1 ms p95 over 16 requests. The single-process HTTP implementation serializes inference. The model-loaded process working set was 2.18 GiB with a 2.96 GiB peak during load. Grounding stayed correct on all 16 seeded typos and instruction overrides. It returned eight correct answers and only one abstention after the evidence trace was truncated. Full-width digits produced 14 correct predictions and two abstentions. These failure cases support keeping the learned head outside the gating path. [Raw robustness and concurrency measurements](tier7-grounding-robustness.json)

## Reproduce

[REPO] The dataset builder, training CLI and local serving procedure are in the [System 1 guide](../guides/system1-training.md). On a checkout with the existing quant extra, run:

```powershell
python -m docs.benchmarks.system1_controls artifacts/system1-fixture/dataset.json $datasetHash `
  artifacts/system1-fixture/controls-replay.json
```

[REPO] Trained checkpoints and detailed run logs live in the ignored `artifacts/system1-runs/` directory. Pass the expected manifest hash from the measurements to `amlis system1 serve` or `amlis system1 evaluate`. H9 remains unqualified for release.
