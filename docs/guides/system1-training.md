# System 1 training preflight

[REPO] `services.system1.laya_input` verifies a local checkpoint before training. It pins the Apache-2.0 English base checkpoint to revision `246177e5cb70334c9831c0730864a93c836aac8f` and verifies the weights, configuration and tokenizer against the recorded SHA-256 values. Stage only the listed files as regular files in a dedicated local directory. Run verification before passing that directory to the trainer. The verifier performs no network requests. [Publisher model card](https://huggingface.co/convaiinnovations/laya)

[REPO] The adapter requires the dataset SHA-256 printed by `amlis system1 dataset`. It produces separate Laya JSONL inputs for one task's training and validation. Event severity uses ordinal score levels. The remaining tasks use named choices. The adapter excludes test rows, audit metadata and decision group IDs, and rejects a split if any class is absent. Minimum class presence is a preflight check. Experiment sample sizes and real-data coverage are separate release evidence. [Pinned Laya input format](https://github.com/NandhaKishorM/laya/blob/309f865eb2373ffaf1b9e375f30496841492d7b0/docs/finetune.md)

[REPO] Use the optional `system1` extra in an isolated environment with a compatible CUDA-enabled PyTorch 2.11.0 wheel. The upstream trainer loads the model in FP32. On a memory-limited GPU, `--cpu-optimizer` runs the same AdamW parameter updates one tensor at a time on the host and keeps Adam's moment tensors there. Forward and backward passes remain on CUDA. Use the recorded optimizer mode when comparing runs. [Pinned Laya trainer source](https://github.com/NandhaKishorM/laya/blob/309f865eb2373ffaf1b9e375f30496841492d7b0/laya/train.py)

[REPO] Run the local CUDA command below in the approved training environment. The run directory must be new. The command keeps training and validation files in temporary storage, invokes the pinned trainer with offline mode set, and writes stdout and stderr to `training.log`. Laya's internal calibration draws only from the training input. The chronological validation input is supplied as its separate evaluation file. The final test split stays outside both.

```powershell
amlis system1 train data/system1.json --dataset-sha256 $datasetHash --base artifacts/laya-base `
  --task verifier_grounding --seed 17 --epochs 1 --cpu-optimizer --run-dir artifacts/grounding-17
```

[REPO] A successful run prints the `manifest.json` SHA-256. The manifest records the checkpoint file hashes, training log hash, dependency versions, hyperparameters and input hashes. An unsuccessful trainer invocation leaves the log and any partial output for diagnosis. A run directory without a manifest is incomplete. Restart using a new run directory.

[REPO] To exercise the local synthetic pipeline, call `apps.cli.system1_fixture.build_fixture` with a new audit path under a local temporary directory and the current Git revision. Write `bundle.canonical_bytes()` to the dataset file and obtain its digest from `bundle.digest()`. The generator uses seeded variations of known teaching templates. Fixture results establish plumbing and provide no real-market or H9 evidence. Compliance remains advisory.

## Serve and evaluate the resulting artifact

```powershell
amlis system1 serve artifacts/grounding-17 --manifest-sha256 $runHash --device cpu --port 8091
Invoke-RestMethod http://127.0.0.1:8091/advice -Method Post -ContentType 'application/json' `
  -Body '{"state":"The statement cites an observation recorded at the decision time."}'
amlis system1 evaluate artifacts/grounding-17 --manifest-sha256 $runHash `
  --dataset data/system1.json --device cpu --output artifacts/grounding-17-test.json
```

[REPO] The synchronous endpoint binds only to loopback and returns an advisory prediction, a distribution and the checkpoint version. Invalid inputs, malformed model outputs, backend errors and low confidence produce abstentions. The evaluation command pins the original dataset and reports the final test window, individual results, class accuracy, calibration, and in-process latency after one validation warm-up. Its timing excludes HTTP overhead. The endpoint uses serial inference and is intended for local use.
