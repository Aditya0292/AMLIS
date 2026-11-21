"""Content-addressed, atomically published model bytes."""

import hashlib
import os
import re
import tempfile
from pathlib import Path


class ModelRegistry:
    def __init__(self, directory: Path) -> None:
        self.directory = directory
        directory.mkdir(parents=True, exist_ok=True)

    def read(self, digest: str) -> bytes:
        if re.fullmatch("[0-9a-f]{64}", digest) is None:
            raise ValueError("Invalid SHA-256 model reference")
        payload = (self.directory / digest).read_bytes()
        if hashlib.sha256(payload).hexdigest() != digest:
            raise ValueError("Model checksum mismatch")
        return payload

    def publish(self, payload: bytes) -> str:
        digest = hashlib.sha256(payload).hexdigest()
        with tempfile.NamedTemporaryFile(dir=self.directory, delete=False) as handle:
            temp = Path(handle.name)
        try:
            with temp.open("wb") as out:
                out.write(payload)
                out.flush()
                os.fsync(out.fileno())
            try:
                if os.name == "nt":
                    os.rename(temp, self.directory / digest)
                else:
                    os.link(temp, self.directory / digest)
            except FileExistsError:
                self.read(digest)
        finally:
            temp.unlink(missing_ok=True)
        return digest
