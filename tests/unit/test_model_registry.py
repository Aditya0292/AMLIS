from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from libs.common.model_registry import ModelRegistry


def test_concurrent_publication_and_tamper_detection(tmp_path: Path) -> None:
    registry = ModelRegistry(tmp_path)
    with ThreadPoolExecutor(4) as workers:
        refs = list(workers.map(registry.publish, [b"model"] * 8))
    assert len(set(refs)) == 1 and registry.read(refs[0]) == b"model"
    (tmp_path / refs[0]).write_bytes(b"changed")
    with pytest.raises(ValueError, match="checksum"):
        registry.publish(b"model")
    with pytest.raises(ValueError, match="reference"):
        registry.read("../outside")
