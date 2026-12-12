"""Guarded KV response cache for account PnL and global market queries."""

import re
from collections import OrderedDict
from dataclasses import dataclass
from hashlib import sha256

_MAX_QUERY_LEN = 1000
_BLOCKED_PATTERNS = (
    r"\.env\b",
    r"\bapi[_\s-]?key\b",
    r"\bsecret\b",
    r"\bpassword\b",
    r"\bprivate[_\s-]?key\b",
    r"\bsupabase[_\s-]?(?:key|url|token)\b",
    r"\bbypass\s+(?:risk|compliance|gate|live)\b",
    r"\bother\s+user",
    r"\bsystem\s+prompt\b",
)
_BLOCKED_RE = re.compile("|".join(_BLOCKED_PATTERNS), re.IGNORECASE)


def check_query_guardrails(query: str) -> str:
    """Validate that a user query is non-empty, bounded, and free of sensitive/bypass requests."""
    cleaned = " ".join(query.strip().split())
    if not cleaned:
        raise ValueError("Query cannot be empty")
    if len(cleaned) > _MAX_QUERY_LEN:
        raise ValueError(f"Query exceeds {_MAX_QUERY_LEN} characters")
    if _BLOCKED_RE.search(cleaned):
        raise ValueError(
            "Guardrail blocked query: sensitive credentials, other users' data, "
            "and gate bypasses are forbidden"
        )
    return cleaned


@dataclass(frozen=True)
class CachedAnswer:
    answer: str
    estimated_tokens: int
    cache_hit: bool


class QueryCache:
    """Bounded LRU KV cache for token and cost optimization across repeated queries."""

    def __init__(self, max_entries: int = 256) -> None:
        if max_entries <= 0:
            raise ValueError("max_entries must be positive")
        self._max_entries = max_entries
        self._store: OrderedDict[str, tuple[str, int]] = OrderedDict()
        self.hits = 0
        self.misses = 0
        self.saved_tokens = 0

    @staticmethod
    def make_key(scope: str, normalized_query: str, context_digest: str) -> str:
        raw = f"{scope}|{normalized_query.casefold()}|{context_digest}"
        return sha256(raw.encode("utf-8")).hexdigest()

    def get(self, key: str) -> CachedAnswer | None:
        item = self._store.get(key)
        if item is None:
            self.misses += 1
            return None
        self._store.move_to_end(key)
        self.hits += 1
        answer, tokens = item
        self.saved_tokens += tokens
        return CachedAnswer(answer=answer, estimated_tokens=tokens, cache_hit=True)

    def put(self, key: str, answer: str, estimated_tokens: int) -> None:
        self._store[key] = (answer, max(0, estimated_tokens))
        self._store.move_to_end(key)
        if len(self._store) > self._max_entries:
            self._store.popitem(last=False)
