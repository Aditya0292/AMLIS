# System 1 training preflight

[REPO] `services.system1.laya_input` verifies a local checkpoint before training. It pins the Apache-2.0 English base checkpoint to revision `246177e5cb70334c9831c0730864a93c836aac8f` and verifies the weights, configuration and tokenizer against the recorded SHA-256 values. Stage only the listed files as regular files in a dedicated local directory. Run verification before passing that directory to the trainer. The verifier performs no network requests. [Publisher model card](https://huggingface.co/convaiinnovations/laya)

[REPO] The adapter requires the dataset SHA-256 printed by `amlis system1 dataset`. It produces separate Laya JSONL inputs for one task's training and validation. Event severity uses ordinal score levels. The remaining tasks use named choices. The adapter excludes test rows, audit metadata and decision group IDs, and rejects a split if any class is absent. Minimum class presence is a preflight check. Experiment sample sizes and real-data coverage are separate release evidence. [Pinned Laya input format](https://github.com/NandhaKishorM/laya/blob/309f865eb2373ffaf1b9e375f30496841492d7b0/docs/finetune.md)

[PROPOSED] Use an isolated optional `laya==0.5.6` environment. Verify the GPU memory budget before launching all seeds. The upstream trainer loads the model in FP32. Full-model optimization with FP32 weights, gradients and two Adam moments has a parameter-state footprint above the local GPU's available memory before activations. This is a sizing estimate. If measured memory confirms the limit, use a larger GPU or validate optimizer offload before comparing runs. [Pinned Laya trainer source](https://github.com/NandhaKishorM/laya/blob/309f865eb2373ffaf1b9e375f30496841492d7b0/laya/train.py)

[REPO] Run the local CUDA command below in the approved training environment. The run directory must be new. The command keeps training and validation files in temporary storage, invokes the pinned trainer with offline mode set, and writes stdout and stderr to `training.log`. Laya's internal calibration draws only from the training input. The chronological validation input is supplied as its separate evaluation file. The final test split stays outside both.

```powershell
amlis system1 train data/system1.json --dataset-sha256 $datasetHash --base artifacts/laya-base `
  --task verifier_grounding --seed 17 --epochs 1 --run-dir artifacts/grounding-17
```

[REPO] A successful run prints the `manifest.json` SHA-256. The manifest records the checkpoint file hashes, training log hash, dependency versions, hyperparameters and input hashes. An unsuccessful trainer invocation leaves the log and any partial output for diagnosis. A run directory without a manifest is incomplete. Restart using a new run directory.

[UNKNOWN] Actual GPU training compatibility, versioned output weights and logs, and held-out model metrics await an approved training run. Compliance remains an advisory prediction task with no integration into the deterministic gates.
