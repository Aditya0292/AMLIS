# Laya System 1 advisory heads

[REPO] The model family provides router escalation and grounding choices, ordinal event severity, and a compliance warning. It serves one verified local version per process. It has no access to order submission, account controls or the paper gates.

[REPO] The base checkpoint is the English Laya revision `246177e5cb70334c9831c0730864a93c836aac8f` under Apache-2.0. AMLIS verifies base checkpoint files before use and individual fine-tuned artifacts against their run manifests. Training artifacts remain in ignored local storage. [Training and serving guide](../guides/system1-training.md)

[REPO] The export uses chronological training, validation and test partitions with an embargo and groups that stay within one split. The synthetic corpus uses repeated teaching templates with randomized numerical references. Performance on it measures fixture behavior and provides no evidence of generalization to real market regimes, novel language or independent teacher decisions.

[REPO] Advisory inference abstains when the model output is malformed or the leading probability is below the configured local threshold. The small validation slices can be insufficient to fit a temperature. High-confidence predictions still require deterministic risk and compliance review for paper execution. [Checkpoint and serving decision](../adr/0009-system1-local-runtime.md)
