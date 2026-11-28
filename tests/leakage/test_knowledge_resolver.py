from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path

import pytest

from libs.common.pit import LookAheadError
from libs.contracts import KnowledgeRef
from services.knowledge.resolver import resolve_bundle


def test_bundle_resolves_only_verified_available_content(tmp_path: Path) -> None:
    body = b"---\nid: fixture\ntype: entity\nversion: '1'\n---\nEvidence"
    (tmp_path / "fixture.md").write_bytes(body)
    digest = sha256(body).hexdigest()
    t = datetime(2026, 1, 1, tzinfo=UTC)
    ref = KnowledgeRef(bundle_id="fixture", type="entity", version="1", path="fixture.md")
    assert resolve_bundle(tmp_path, ref, digest, t, t) == "Evidence"
    with pytest.raises(LookAheadError):
        resolve_bundle(tmp_path, ref, digest, t, t - timedelta(seconds=1))
    with pytest.raises(ValueError, match="checksum"):
        resolve_bundle(tmp_path, ref, "0" * 64, t, t)
    with pytest.raises(ValueError, match="root"):
        resolve_bundle(tmp_path, ref.model_copy(update={"path": "../fixture.md"}), digest, t, t)
