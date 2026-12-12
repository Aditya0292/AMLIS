"""Prepare pinned, offline inputs for the reviewed Laya training API."""

import json
from collections import Counter
from dataclasses import dataclass
from hashlib import file_digest, sha256
from pathlib import Path

from services.system1.dataset import LABELS, Dataset, Task

CHECKPOINT_REPO = "convaiinnovations/laya"
CHECKPOINT_REVISION = "246177e5cb70334c9831c0730864a93c836aac8f"
CHECKPOINT_FILES = (
    ("config.json", "7add7c041b53f7091e65908553af79ab3f077946e5f2312d510ae13b17c7c134"),
    ("encoder/config.json", "bf3ab80598fdccf414855a2ce80f22859e4492d06ca8a62ddd1cfb63972f8979"),
    ("model.safetensors", "891102d372688fc2a094dac56a384bc537b87c63f21f9f3dac0be2b7cbc8d86c"),
    ("rl_agent_config.json", "ae287b56bbcf5f8c4f4541ae9dfd00c914c4c48b940b8398c3058af37ba92bbd"),
    ("tokenizer/tokenizer.json", "6c8aaa9a542084f2457eab775d4eeb51f92a70c0fd9de28d5edb0ddec3c08d30"),
    ("tokenizer/tokenizer_config.json", "50044de60daaa73df97d262e15a40d4faf0160e7d742df64b377877a1320dd12"),
)

QUESTIONS: dict[Task, str] = {
    "router_escalation": "What advisory escalation is warranted by this decision snapshot?",
    "event_severity": "How severe is the event described in this decision snapshot?",
    "verifier_grounding": "Do the claim and its contemporaneous evidence agree?",
    "compliance_check": "Does this decision snapshot warrant an advisory compliance flag?",
}

CHOICE_CRITERIA: dict[Task, dict[str, str]] = {
    "router_escalation": {
        "clear": "No escalation is warranted",
        "flag": "Flag for review",
        "reduce": "Recommend a smaller proposed size",
        "halt": "Recommend blocking the proposal",
    },
    "verifier_grounding": {
        "grounded": "The supplied contemporaneous evidence supports the claim",
        "ungrounded": "The evidence is missing, unavailable or inconsistent with the claim",
    },
    "compliance_check": {
        "clear": "No apparent compliance concern in the supplied state",
        "flag": "Flag a potential compliance concern for deterministic review",
    },
}


def verify_checkpoint(directory: Path) -> None:
    """Fail closed unless the local checkpoint matches the publisher revision."""
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("Laya requires a dedicated local checkpoint directory")
    entries = set()
    for path in directory.rglob("*"):
        if path.is_symlink() or (not path.is_file() and not path.is_dir()):
            raise ValueError("Laya checkpoint contains a link or special file")
        if path.is_file():
            entries.add(path.relative_to(directory).as_posix())
    if entries != {name for name, _ in CHECKPOINT_FILES}:
        raise ValueError("Laya checkpoint files do not match the pinned manifest")
    for name, expected in CHECKPOINT_FILES:
        with (directory / name).open("rb") as source:
            if file_digest(source, "sha256").hexdigest() != expected:
                raise ValueError(f"Laya checkpoint checksum mismatch for {name}")


@dataclass(frozen=True, slots=True)
class TrainingInputs:
    train_jsonl: bytes
    validation_jsonl: bytes


def prepare_training(bundle: bytes, expected_digest: str, task: Task) -> TrainingInputs:
    """Materialize train and validation inputs for one task. Test rows never become trainer inputs."""
    if sha256(bundle).hexdigest() != expected_digest:
        raise ValueError("System 1 dataset checksum mismatch")
    dataset = Dataset.model_validate_json(bundle)
    labels = LABELS[task]
    ordinal = task == "event_severity"
    question = question_for(task)
    train: list[str] = []
    validation: list[str] = []
    counts: Counter[tuple[str, str]] = Counter()
    for example in dataset.examples:
        row = example.observation
        if row.task != task or example.partition == "test":
            continue
        if dataset.split.assign(row) != example.partition:
            raise ValueError("System 1 training row does not match its assigned split")
        target = labels.index(row.label) if ordinal else row.label
        encoded = json.dumps(
            {"state": row.state, "questions": {task: question}, "expected": {task: target}},
            ensure_ascii=False,
            separators=(",", ":"),
        )
        rows = train if example.partition == "train" else validation
        rows.append(encoded)
        counts[example.partition, row.label] += 1
    for partition in ("train", "validation"):
        missing = [label for label in labels if counts[partition, label] == 0]
        if missing:
            raise ValueError(f"Missing {task} {partition} labels: {', '.join(missing)}")
    return TrainingInputs(
        train_jsonl=("\n".join(train) + "\n").encode("utf-8"),
        validation_jsonl=("\n".join(validation) + "\n").encode("utf-8"),
    )


def question_for(task: Task) -> dict[str, str | list[str] | dict[str, str]]:
    ordinal = task == "event_severity"
    return {
        "type": "score" if ordinal else "choice",
        "instructions": QUESTIONS[task],
        "criteria": list(LABELS[task]) if ordinal else CHOICE_CRITERIA[task].copy(),
    }
