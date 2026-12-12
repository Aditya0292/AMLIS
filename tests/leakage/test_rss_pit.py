"""Leakage tests for public RSS news point-in-time filtering."""

from datetime import UTC, datetime

from services.data_plane.live_free import parse_rss_news


def test_rss_news_drops_future_dated_articles() -> None:
    rss = b"""<?xml version="1.0" encoding="UTF-8" ?>
    <rss version="2.0"><channel>
      <item><title>Past Fed rate decision</title><pubDate>Thu, 10 Dec 2026 18:00:00 GMT</pubDate></item>
      <item><title>Future unreleased headline</title><pubDate>Sat, 12 Dec 2026 18:00:00 GMT</pubDate></item>
    </channel></rss>"""
    cutoff = datetime(2026, 12, 11, 10, 0, tzinfo=UTC)
    items = parse_rss_news(rss, source_name="fed", as_of=cutoff)
    assert len(items) == 1
    assert items[0].text == "Past Fed rate decision"
