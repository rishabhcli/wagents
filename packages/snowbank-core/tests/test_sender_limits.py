"""Per-sender admission limits and the public-endpoint transport settings."""

from __future__ import annotations

from pathlib import Path

import pytest
from snowbank_core.chat.limits import SenderLimiter, limit_notice
from snowbank_core.config import _sender_limits, load_settings
from snowbank_core.errors import ConfigError
from snowbank_core.testing import make_settings

pytestmark = pytest.mark.unit


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def test_limiter_allows_up_to_the_limit_then_notifies_once() -> None:
    clock = Clock()
    limiter = SenderLimiter([(3, 60)], clock=clock)
    assert [limiter.admit("bot").allowed for _ in range(3)] == [True, True, True]
    first = limiter.admit("bot")
    assert not first.allowed and first.notify and first.reason == "rate_limited"
    assert first.retry_after_s == 60
    # every later rejection in the same streak is silent, so two agents cannot loop on notices
    again = limiter.admit("bot")
    assert not again.allowed and not again.notify
    # other senders are unaffected
    assert limiter.admit("human").allowed


def test_limiter_frees_slots_as_the_window_slides() -> None:
    clock = Clock()
    limiter = SenderLimiter([(2, 60)], clock=clock)
    assert limiter.admit("a").allowed
    clock.now += 30
    assert limiter.admit("a").allowed
    clock.now += 10
    rejected = limiter.admit("a")
    assert not rejected.allowed and rejected.retry_after_s == 20  # the first message ages out at +60 s
    clock.now += 20
    assert limiter.admit("a").allowed
    # an admitted message ends the streak: the next rejection notifies again
    clock.now += 1
    assert limiter.admit("a").notify


def test_limiter_applies_every_window() -> None:
    clock = Clock()
    limiter = SenderLimiter([(5, 10), (6, 3600)], clock=clock)
    for _ in range(5):
        assert limiter.admit("a").allowed
    clock.now += 11
    assert limiter.admit("a").allowed  # short window cleared, 6 of 6 per hour used
    clock.now += 11
    rejected = limiter.admit("a")
    assert not rejected.allowed and rejected.retry_after_s > 3000


def test_blocked_senders_get_no_reply_and_siblings_are_exempt() -> None:
    limiter = SenderLimiter([(1, 60)], blocked=["agent1bad"], exempt=lambda s: s == "agent1sibling")
    blocked = limiter.admit("agent1bad")
    assert not blocked.allowed and not blocked.notify and blocked.reason == "blocked"
    assert all(limiter.admit("agent1sibling").allowed for _ in range(50))


def test_no_limits_means_unlimited() -> None:
    limiter = SenderLimiter([])
    assert all(limiter.admit("a").allowed for _ in range(500))


def test_limiter_prunes_idle_senders() -> None:
    clock = Clock()
    limiter = SenderLimiter([(1, 60)], clock=clock, max_tracked=3)
    for name in ("a", "b", "c"):
        limiter.admit(name)
    clock.now += 61
    limiter.admit("d")
    assert set(limiter._seen) == {"d"}


def test_limit_notice_reads_naturally() -> None:
    assert "about 1 minute " in limit_notice("MarketGrid", 20)
    assert "about 5 minutes" in limit_notice("MarketGrid", 290)


def test_sender_limit_parsing() -> None:
    assert _sender_limits(None) == ((20, 300), (60, 3600))
    assert _sender_limits("10/60, 100/86400") == ((10, 60), (100, 86400))
    assert _sender_limits("off") == ()
    with pytest.raises(ConfigError):
        _sender_limits("ten per minute")
    with pytest.raises(ConfigError):
        _sender_limits("0/60")


def test_settings_read_limits_blocklist_and_endpoint(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SNOWBANK_HOME", str(tmp_path))
    monkeypatch.setenv("SNOWBANK_SENDER_LIMITS", "5/60")
    monkeypatch.setenv("SNOWBANK_BLOCKED_SENDERS", "agent1aaa, agent1bbb;agent1ccc")
    monkeypatch.setenv("SNOWBANK_PUBLIC_ENDPOINT", "https://example.org/marketgrid/submit")
    settings = load_settings()
    assert settings.sender_limits == ((5, 60),)
    assert settings.blocked_senders == ("agent1aaa", "agent1bbb", "agent1ccc")
    assert settings.public_endpoint == "https://example.org/marketgrid/submit"


def test_public_endpoint_must_be_a_submit_url(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        make_settings(tmp_path, public_endpoint="ftp://example.org/submit")
    with pytest.raises(ValueError):
        make_settings(tmp_path, public_endpoint="https://example.org/marketgrid")
