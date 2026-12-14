"""Restart offline graph runs from a pinned sequence of fixture responses."""

import json
import sqlite3
from contextlib import closing
from hashlib import sha256
from pathlib import Path

from services.llm_research.mock import MockProvider
from services.llm_research.provider import Completion
from services.llm_research.recording import Attempt


class ResumableFixture:
    name = "fixture"

    def __init__(self, path: Path, run_id: str, model: str, *, expected_head: str | None = None):
        if not run_id.strip() or not model.strip():
            raise ValueError("Explicit identity required")
        self.model = model
        self._mock = MockProvider(model)
        self._path = path
        self._seed = sha256(json.dumps([run_id, self.name, model]).encode()).hexdigest()
        self.head = self._seed
        self.position = 0
        self.reused = 0
        if expected_head is None:
            path.touch(exist_ok=False)
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("CREATE TABLE steps (seq INTEGER PRIMARY KEY, response TEXT NOT NULL)")
        elif not path.is_file():
            raise ValueError("Missing journal")
        with closing(sqlite3.connect(path)) as db:
            self._prior = tuple(db.execute("SELECT seq,response FROM steps ORDER BY seq"))
        for index, (seq, payload) in enumerate(self._prior):
            if index != seq:
                raise ValueError("Journal sequence gap")
            self.head = sha256((self.head + payload).encode()).hexdigest()
        if expected_head is not None and expected_head != self.head:
            raise ValueError("Journal identity or checksum mismatch")

    def complete(self, prompt: str, max_output: int) -> Completion:
        digest = sha256(prompt.encode()).hexdigest()
        if self.position < len(self._prior):
            attempt = Attempt.model_validate_json(self._prior[self.position][1])
            if (attempt.prompt_hash, attempt.max_output) != (
                digest,
                max_output,
            ) or attempt.completion is None:
                raise ValueError("Research request diverged")
            result = attempt.completion
            self.reused += 1
        else:
            result = self._mock.complete(prompt, max_output)
            payload = Attempt(prompt_hash=digest, max_output=max_output, completion=result).model_dump_json()
            with closing(sqlite3.connect(self._path)) as db, db:
                db.execute("INSERT INTO steps VALUES (?,?)", (self.position, payload))
            self.head = sha256((self.head + payload).encode()).hexdigest()
        self.position += 1
        return result

    def assert_consumed(self) -> None:
        if self.position < len(self._prior):
            raise ValueError("Unconsumed research history")
