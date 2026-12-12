# ADR-0009 · Local System 1 training and serving

Status: implemented locally. Independent review pending.

[REPO] Pin the optional Laya runtime and the exact publisher checkpoint. Stage verified local files for training in offline mode, keep the final test split separate, and record checkpoint and log hashes in a run manifest. Full CUDA fine-tuning may offload AdamW state to the host. The configuration stays visible in the manifest.

[REPO] The loader verifies the exact published directory and its staged copy before serving. Laya may normalize the tokenizer configuration during load, so inference uses a disposable copy. The service binds to loopback, pins one model version and accepts a bounded request. It returns an advisory label and probabilities or abstains. The upstream probability model provides input to local research only.

[REPO] Keeping the serving process separate preserves the paper risk and compliance decisions. Report inference and network latency independently, and distinguish local compute from provider billing. Source labels and independent reference outcomes are required before drawing conclusions about H9.
