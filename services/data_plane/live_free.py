"""Zero-cost public market quote and RSS news adapters with UTC point-in-time stamps."""

import json
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from libs.common.pit import assert_point_in_time
from libs.contracts import OHLCVBar
from libs.contracts.models import ResearchEvidence

Transport = Callable[[str], bytes]


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(
        self, req: object, fp: object, code: int, msg: str, headers: object, newurl: str
    ) -> None:
        return None


def default_http_get(url: str, *, timeout: int = 15) -> bytes:
    request = Request(url, headers={"User-Agent": "AMLIS/0.1 free-market-data"})
    try:
        with build_opener(_NoRedirect()).open(request, timeout=timeout) as response:
            return bytes(response.read(262_144))
    except (HTTPError, URLError, TimeoutError) as exc:
        raise OSError(f"Public feed unavailable ({url}): {exc}") from None


@dataclass(frozen=True)
class LiveQuoteSnapshot:
    symbol: str
    price: float
    source: str
    knowable_at: datetime


def fetch_crypto_spot(
    symbol: str,
    *,
    clock: Callable[[], datetime],
    transport: Transport = default_http_get,
) -> OHLCVBar:
    """Fetch a zero-cost crypto spot bar from Coinbase public API."""
    pair_map = {"BTCUSD": "BTC-USD", "ETHUSD": "ETH-USD"}
    pair = pair_map.get(symbol)
    if pair is None:
        raise ValueError(f"Unsupported free crypto symbol: {symbol}")
    now = clock().astimezone(UTC)
    payload = json.loads(transport(f"https://api.coinbase.com/v2/prices/{pair}/spot"))
    amount = float(payload["data"]["amount"])
    return OHLCVBar(
        symbol=symbol,
        timestamp=now,
        knowable_at=now,
        open=amount,
        high=amount,
        low=amount,
        close=amount,
        volume=0.0,
    )


def fetch_fx_spot(
    symbol: str,
    *,
    clock: Callable[[], datetime],
    transport: Transport = default_http_get,
) -> OHLCVBar:
    """Fetch a zero-cost FX reference rate from Frankfurter (ECB)."""
    fx_map = {
        "EURUSD": ("EUR", "USD"),
        "USDINR": ("USD", "INR"),
        "GBPUSD": ("GBP", "USD"),
    }
    pair = fx_map.get(symbol)
    if pair is None:
        raise ValueError(f"Unsupported free FX symbol: {symbol}")
    base, quote = pair
    now = clock().astimezone(UTC)
    payload = json.loads(transport(f"https://api.frankfurter.app/latest?from={base}&to={quote}"))
    rate = float(payload["rates"][quote])
    return OHLCVBar(
        symbol=symbol,
        timestamp=now,
        knowable_at=now,
        open=rate,
        high=rate,
        low=rate,
        close=rate,
        volume=0.0,
    )


def parse_rss_news(
    xml_bytes: bytes,
    *,
    source_name: str,
    as_of: datetime,
    limit: int = 5,
) -> tuple[ResearchEvidence, ...]:
    """Parse public RSS headlines into point-in-time ResearchEvidence items."""
    if as_of.utcoffset() is None:
        raise ValueError("as_of requires a timezone")
    root = ET.fromstring(xml_bytes)
    items: list[ResearchEvidence] = []
    for index, node in enumerate(root.findall(".//item")):
        if len(items) >= limit:
            break
        title = (node.findtext("title") or "").strip()
        pub_raw = (node.findtext("pubDate") or "").strip()
        if not title or not pub_raw:
            continue
        published = parsedate_to_datetime(pub_raw)
        if published.utcoffset() is None:
            published = published.replace(tzinfo=UTC)
        published_utc = published.astimezone(UTC)
        if published_utc > as_of:
            continue
        assert_point_in_time(published_utc, as_of)
        items.append(
            ResearchEvidence(
                evidence_id=f"rss:{source_name}:{index}",
                source="news",
                knowable_at=published_utc,
                text=title[:2000],
            )
        )
    return tuple(items)
