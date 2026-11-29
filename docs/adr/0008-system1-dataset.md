# ADR-0008 · Point-in-time System 1 datasets

Status: implemented locally for the dataset builder. Review pending.

[REPO] Training consumes versioned `system1_observation_v1` records from a read-only SQLite audit snapshot. Require an independently recorded audit head. Verify the chain and read the examples in one transaction so a concurrent append cannot change the exported snapshot. Legacy fill, reward, paper execution and research records have no implicit conversion to teacher labels.

[REPO] Each observation carries an independently timestamped input snapshot and teacher label. Both timestamps must be at or before the decision. The source must supply a stable group identifier shared by repeats, revisions and paraphrases of a decision. The builder rejects a group or a Unicode-normalized input shared by different splits. Detecting a paraphrase with an unrelated group ID requires upstream provenance. An audit hash authenticates the supplied bytes against the pinned head. Producer review must establish timestamp and label provenance.

[REPO] The caller fixes UTC boundaries and a positive embargo before exporting. Rows before the validation boundary train the model. The validation and test windows begin after their respective embargoes. Every task's class counts include absent classes. The bundle carries the split specification, source head, exact code revision, individual audit receipts and counts. The CLI prints the SHA-256 of the entire exported file. Reserve the test split for final evaluation.

[REPO] The dataset format supports router escalation, ordinal event severity, verifier grounding and advisory compliance labels. A teacher label measures imitation under this protocol. Training artifacts carry no approval authority. The exporter leaves the ledger read-only and writes a new artifact via an atomic hard link on a local filesystem that supports it. Keep the bundle and its source ledger outside Git.

```powershell
$revision = git rev-parse HEAD
amlis system1 dataset data/source.db --expected-head $pinnedHead --code-version $revision `
  --validation-start 2025-10-01T00:00:00Z --test-start 2025-11-01T00:00:00Z `
  --embargo-seconds 86400 --output data/system1.json
```

[REPO] The dates in the command illustrate CLI syntax. The experiment must freeze its own boundaries before training.
