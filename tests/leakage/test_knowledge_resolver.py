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


def test_retrieval_does_not_open_future_versions(tmp_path: Path) -> None:
    from services.knowledge.resolver import CatalogEntry, retrieve

    blob = b"---\nid: fixture\ntype: entity\nversion: '1'\n---\nOriginal"
    (tmp_path / "one.md").write_bytes(blob)
    t = datetime(2026, 1, 1, tzinfo=UTC)
    first = KnowledgeRef(bundle_id="fixture", type="entity", version="1", path="one.md")
    future = first.model_copy(update={"path": "missing.md", "version": "2"})
    catalog = (
        CatalogEntry(first, sha256(blob).hexdigest(), t, ("SPY",)),
        CatalogEntry(future, "", t + timedelta(days=1), ("SPY",)),
    )
    assert retrieve(tmp_path, catalog, "SPY mechanics", t) == ((first, "Original"),)
    assert retrieve(tmp_path, catalog, "unrelated", t) == ()
