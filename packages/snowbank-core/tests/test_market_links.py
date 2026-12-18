"""Kalshi symbols in starter prompts, pasted links and regular chat."""

import pytest
from snowbank_core.market_links import Kind, MarketLink, find_market_links

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("ticker", "kind"),
    [
        ("KXCPI-26DEC", "event"),
        ("KXCPI-26DEC-T-0.1", "market"),
        ("KXCPI-26DEC-T0.2", "market"),
        ("KXBTCD-26DEC1817", "event"),
        ("KXBTCD-26DEC1817-T44999.99", "market"),
    ],
)
def test_kalshi_ticker_in_chat_and_url(ticker: str, kind: Kind) -> None:
    text = f"Check {ticker.lower()}. Again, {ticker}?"
    assert find_market_links(text) == [MarketLink("kalshi", kind, ticker)]
    url = f"https://kalshi.com/markets/{ticker.split('-')[0].lower()}/overview/{ticker.lower()}"
    assert find_market_links(f"Check {url}. Compare {ticker}") == [MarketLink("kalshi", kind, ticker, url)]


def test_invalid_month_and_truncated_strikes_do_not_produce_partial_tickers() -> None:
    assert find_market_links("KXCPI-26ABC-T0.1 KXCPI-26DEC-T-0.1.2 KXCPI-26DEC-T") == []
