"""Source gateway modes, honest labelling, fallbacks and the HTTP retry policy."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
from snowbank_core.config import DataMode
from snowbank_core.errors import SourceFetchError, SourceNotConfigured
from snowbank_core.http import HttpFetcher
from snowbank_core.schemas import DataStatus
from snowbank_core.sources import LiveFetch, SourceGateway, resource_slug
from snowbank_core.testing import fixed_clock, make_settings, mock_transport

pytestmark = pytest.mark.contract


def _write_fixture(root: Path, source: str, resource: str, data: object, synthetic: bool = False) -> None:
    path = root / source / f"{resource_slug(resource)}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "fixture_version": 1,
                "source": source,
                "resource": resource,
                "endpoint": "https://example.test/x",
                "captured_at": "2026-12-17T22:00:00Z",
                "capture_method": "synthetic" if synthetic else "live_recording",
                "synthetic_reason": "test" if synthetic else None,
                "data": data,
            }
        )
    )


def test_fixture_mode_never_calls_live(tmp_path: Path) -> None:
    fixtures = tmp_path / "fx"
    _write_fixture(fixtures, "binance", "ticker:BTCUSDT", {"price": "97000"})
    gw = SourceGateway(make_settings(tmp_path), [fixtures], clock=fixed_clock("2026-12-18T00:00:00Z"))
    called = []
    payload = gw.fetch("binance", "ticker:BTCUSDT", lambda: called.append(1) or LiveFetch({}, "x"))
    assert called == []
    assert payload.status is DataStatus.FIXTURE
    assert payload.data == {"price": "97000"}
    assert payload.retrieved_at == datetime(2026, 12, 17, 22, tzinfo=UTC)
    prov = payload.provenance(raw_field="price", raw_value="97000")
    assert prov.data_status is DataStatus.FIXTURE and prov.fixture_id
    missing = gw.fetch("binance", "ticker:ETHUSDT", None)
    assert missing.status is DataStatus.UNAVAILABLE and "no fixture" in (missing.error or "")
    assert [r.status for r in gw.reports] == [DataStatus.FIXTURE, DataStatus.UNAVAILABLE]


def test_auto_mode_live_success_caches_then_falls_back(tmp_path: Path) -> None:
    settings = make_settings(tmp_path, data_mode=DataMode.AUTO)
    clock = fixed_clock("2026-12-18T00:00:00Z")
    gw = SourceGateway(settings, [tmp_path / "fx"], clock=clock)
    live = gw.fetch("kalshi", "market:X", lambda: LiveFetch({"yes_bid": 41}, "https://k.test/m?api_key=s3cret"))
    assert live.status is DataStatus.LIVE
    assert "s3cret" not in (live.endpoint or "")
    clock.advance(120)

    def boom() -> LiveFetch:
        raise SourceFetchError("HTTP 503", source="kalshi")

    fallback = gw.fetch("kalshi", "market:X", boom)
    assert fallback.status is DataStatus.CACHED
    assert fallback.fallback_from is DataStatus.LIVE
    assert fallback.cache_age_seconds == pytest.approx(120)
    assert fallback.data == {"yes_bid": 41}
    assert "503" in (fallback.error or "")


def test_auto_mode_falls_back_to_fixture_then_unavailable(tmp_path: Path) -> None:
    fixtures = tmp_path / "fx"
    _write_fixture(fixtures, "riverbit", "meta", {"universe": []}, synthetic=True)
    gw = SourceGateway(make_settings(tmp_path, data_mode=DataMode.AUTO), [fixtures])

    def not_configured() -> LiveFetch:
        raise SourceNotConfigured("needs RIVERBIT key", source="riverbit")

    fx = gw.fetch("riverbit", "meta", not_configured)
    assert fx.status is DataStatus.FIXTURE and fx.synthetic is True
    assert "not configured" in (fx.error or "")
    gone = gw.fetch("riverbit", "other", not_configured)
    assert gone.status is DataStatus.UNAVAILABLE


def test_live_mode_does_not_fall_back(tmp_path: Path) -> None:
    fixtures = tmp_path / "fx"
    _write_fixture(fixtures, "fred", "series:X", {"v": 1})
    gw = SourceGateway(make_settings(tmp_path, data_mode=DataMode.LIVE), [fixtures])

    def boom() -> LiveFetch:
        raise SourceFetchError("timeout", source="fred")

    assert gw.fetch("fred", "series:X", boom).status is DataStatus.UNAVAILABLE


def test_overlay_fixtures_shadow_base(tmp_path: Path) -> None:
    base, overlay = tmp_path / "base", tmp_path / "overlay"
    _write_fixture(base, "binance", "k", {"v": "base"})
    _write_fixture(overlay, "binance", "k", {"v": "overlay"})
    settings = make_settings(tmp_path, fixture_overlays=(overlay,))
    assert SourceGateway(settings, [base]).fetch("binance", "k", None).data == {"v": "overlay"}


def test_record_fixtures_writes_live_payload(tmp_path: Path) -> None:
    rec = tmp_path / "rec"
    gw = SourceGateway(make_settings(tmp_path, data_mode=DataMode.LIVE, record_fixtures=True), [rec])
    gw.fetch("polymarket", "market:abc", lambda: LiveFetch([{"id": "abc"}], "https://p.test/markets"))
    written = json.loads((rec / "polymarket" / "market_abc.json").read_text())
    assert written["capture_method"] == "live_recording"
    assert written["data"] == [{"id": "abc"}]


def test_http_retries_then_succeeds(tmp_path: Path) -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] < 3:
            return httpx.Response(429, headers={"retry-after": "0"}, json={"error": "slow down"})
        return httpx.Response(200, json={"ok": True})

    fetcher = HttpFetcher(
        make_settings(tmp_path, http_max_retries=3),
        transport=httpx.MockTransport(handler),
        sleep=lambda s: None,
    )
    data, result = fetcher.get_json("https://x.test/a", source="x")
    assert data == {"ok": True} and result.attempts == 3


def test_http_non_retryable_and_timeout(tmp_path: Path) -> None:
    fetcher = HttpFetcher(
        make_settings(tmp_path, http_max_retries=2),
        transport=mock_transport({"/forbidden": (403, {"e": 1}), "/slow": httpx.ReadTimeout("slow")}),
        sleep=lambda s: None,
    )
    with pytest.raises(SourceFetchError) as exc:
        fetcher.get_json("https://x.test/forbidden?api_key=zzzsecret", source="x")
    assert exc.value.status_code == 403 and not exc.value.retryable
    assert "zzzsecret" not in (exc.value.endpoint or "")
    with pytest.raises(SourceFetchError) as exc2:
        fetcher.get_json("https://x.test/slow", source="x")
    assert "timeout" in exc2.value.message and "3 attempts" in exc2.value.message


def test_http_non_json_is_an_error(tmp_path: Path) -> None:
    fetcher = HttpFetcher(make_settings(tmp_path), transport=mock_transport({"/html": "<html>"}))
    with pytest.raises(SourceFetchError):
        fetcher.get_json("https://x.test/html", source="x")


def test_http_result_exposes_raw_bytes(tmp_path: Path) -> None:
    payload = b"%PDF-1.7\x00\xff\xfe binary"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=payload, headers={"content-type": "application/pdf"})

    fetcher = HttpFetcher(make_settings(tmp_path), transport=httpx.MockTransport(handler))
    result = fetcher.request("GET", "https://x.test/paper.pdf", source="x")
    assert result.content == payload


def test_http_connect_error_fails_fast_and_skips_dead_host(tmp_path: Path) -> None:
    calls: dict[str, int] = {"dead": 0, "ok": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "dead.test":
            calls["dead"] += 1
            raise httpx.ConnectTimeout("simulated connect timeout", request=request)
        calls["ok"] += 1
        return httpx.Response(200, json={"ok": True})

    fetcher = HttpFetcher(
        make_settings(tmp_path, http_max_retries=3),
        transport=httpx.MockTransport(handler),
        sleep=lambda _s: (_ for _ in ()).throw(AssertionError("connect failures should not sleep/retry")),
    )
    with pytest.raises(SourceFetchError) as first:
        fetcher.get_json("https://dead.test/one", source="dead")
    assert not first.value.retryable and "1 attempt" in first.value.message
    with pytest.raises(SourceFetchError) as second:
        fetcher.get_json("https://dead.test/two", source="dead")
    assert not second.value.retryable and "skipped" in second.value.message
    assert calls["dead"] == 1
    data, _ = fetcher.get_json("https://ok.test/live", source="ok")
    assert data == {"ok": True} and calls["ok"] == 1
