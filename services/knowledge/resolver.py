"""Resolve approved local knowledge by identity, hash and availability."""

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
