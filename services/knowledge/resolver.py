"""Resolve approved local knowledge by identity, hash and availability."""

import re
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict

from libs.common.pit import assert_point_in_time
from libs.contracts import KnowledgeRef


class BundleHeader(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    id: str
    type: str
    version: str
    links: tuple[str, ...] = ()


@dataclass(frozen=True)
class CatalogEntry:
    ref: KnowledgeRef
    sha256: str
    knowable_at: datetime
    keywords: tuple[str, ...]


def retrieve(
    root: Path,
    catalog: tuple[CatalogEntry, ...],
    query: str,
    cutoff: datetime,
    *,
    limit: int = 3,
) -> tuple[tuple[KnowledgeRef, str], ...]:
    """Select the latest visible vintage per ID before keyword ranking and file reads."""
    if cutoff.utcoffset() is None or not 1 <= limit <= 16:
        raise ValueError("Expected an aware cutoff and a retrieval limit in [1, 16]")
    latest: dict[str, CatalogEntry] = {}
    for entry in catalog:
        if entry.knowable_at.utcoffset() is None:
            raise ValueError("Catalog availability requires a timezone")
        if entry.knowable_at > cutoff:
            continue
        previous = latest.get(entry.ref.bundle_id)
        if previous and previous.knowable_at == entry.knowable_at and previous != entry:
            raise ValueError("Conflicting catalog vintage")
        if previous is None or entry.knowable_at > previous.knowable_at:
            latest[entry.ref.bundle_id] = entry
    terms = set(re.findall(r"\w+", query.casefold()))
    ranked = sorted(
        (
            (len(terms.intersection(k.casefold() for k in entry.keywords)), key, entry)
            for key, entry in latest.items()
        ),
        key=lambda candidate: (-candidate[0], candidate[1]),
    )
    return tuple(
        (entry.ref, resolve_bundle(root, entry.ref, entry.sha256, entry.knowable_at, cutoff))
        for score, _, entry in ranked[:limit]
        if score
    )


def resolve_bundle(root: Path, ref: KnowledgeRef, digest: str, available: datetime, cutoff: datetime) -> str:
    if available.utcoffset() is None or cutoff.utcoffset() is None:
        raise ValueError("Bundle availability and replay cutoff require timezones")
    assert_point_in_time(available, cutoff)
    root = root.resolve()
    candidate = Path(ref.path)
    path = (root / candidate).resolve()
    if candidate.is_absolute() or not path.is_relative_to(root) or path.suffix.lower() != ".md":
        raise ValueError("Knowledge path must resolve inside the bundle root")
    with path.open("rb") as stream:
        payload = stream.read(131073)
    if len(payload) > 131072 or sha256(payload).hexdigest() != digest:
        raise ValueError("Knowledge bundle exceeds size limit or failed checksum")
    lines = payload.decode("utf-8").splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        raise ValueError("Expected Markdown frontmatter")
    end = lines.index("---", 1)
    header = BundleHeader.model_validate(yaml.safe_load("\n".join(lines[1:end])))
    if (header.id, header.type, header.version) != (ref.bundle_id, ref.type, ref.version):
        raise ValueError("Knowledge identity mismatch")
    return "\n".join(lines[end + 1 :]).strip()
