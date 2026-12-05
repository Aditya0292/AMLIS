"""Capture provider attempts and replay a pinned recording without network I/O."""

from hashlib import sha256
from pathlib import Path
from typing import Literal

from libs.contracts.models import Frozen
from services.llm_research.provider import Completion, Provider


class Attempt(Frozen):
    prompt_hash: str
    max_output: int
    completion: Completion | None


class ResponseTape(Frozen):
    version: Literal[1] = 1
    run_id: str
    provider: str
    model: str
    attempts: tuple[Attempt, ...]


class RecordingProvider:
    def __init__(self, provider: Provider, *, run_id: str) -> None:
        if not run_id.strip():
            raise ValueError("A recording requires an explicit run ID")
        self.name = provider.name
        self.model = provider.model
        self.run_id = run_id
        self._provider = provider
        self._attempts: list[Attempt] = []

    def complete(self, prompt: str, max_output: int) -> Completion:
        prompt_hash = sha256(prompt.encode()).hexdigest()
        try:
            result = self._provider.complete(prompt, max_output)
        except OSError:
            self._attempts.append(Attempt(prompt_hash=prompt_hash, max_output=max_output, completion=None))
            raise
        self._attempts.append(Attempt(prompt_hash=prompt_hash, max_output=max_output, completion=result))
        return result

    def save(self, path: Path) -> str:
        tape = ResponseTape(
            run_id=self.run_id, provider=self.name, model=self.model, attempts=tuple(self._attempts)
        )
        payload = tape.model_dump_json().encode()
        with path.open("xb") as destination:
            destination.write(payload)
        return sha256(payload).hexdigest()


class ReplayProvider:
    def __init__(self, path: Path, *, expected_hash: str, run_id: str) -> None:
        payload = path.read_bytes()
        if sha256(payload).hexdigest() != expected_hash:
            raise ValueError("Research response recording hash mismatch")
        self._tape = ResponseTape.model_validate_json(payload)
        if not run_id.strip() or self._tape.run_id != run_id:
            raise ValueError("Research response recording run ID mismatch")
        self.name = self._tape.provider
        self.model = self._tape.model
        self._index = 0

    def complete(self, prompt: str, max_output: int) -> Completion:
        if self._index >= len(self._tape.attempts):
            raise ValueError("Research response recording is exhausted")
        attempt = self._tape.attempts[self._index]
        if (sha256(prompt.encode()).hexdigest(), max_output) != (attempt.prompt_hash, attempt.max_output):
            raise ValueError("Research response recording request mismatch")
        self._index += 1
        if attempt.completion is None:
            raise OSError("Recorded provider attempt was unavailable")
        return attempt.completion

    def assert_consumed(self) -> None:
        if self._index != len(self._tape.attempts):
            raise ValueError("Research response recording has unused attempts")
