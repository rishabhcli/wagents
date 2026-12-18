"""Close-based price forecasts and independent, traceable cross-checks."""

from datetime import UTC, datetime

import pytest
from snowbank_core.errors import RequestValidationError
from thesislab import cli
from thesislab.service import ThesisLabService

pytestmark = pytest.mark.integration


@pytest.fixture
def app(depth_settings):
    return ThesisLabService(depth_settings, audit=False)


def test_session_horizon_is_used_in_forecast_and_backtest(app, example):
    r = app.run(example("thesislab-NVDA"))
    model = next(f for f in r.signal_families if f.family == "market_model")
    assert model.status == "used" and r.probability
    assert model.inputs[0].provenance.source_timestamp == datetime(2026, 12, 17, 21, tzinfo=UTC)
    assert "5 trading sessions" in model.rationale
    assert "horizon 5 step" in r.walk_forward[0].window
    facts = {x.name: x for x in r.market_context}
    assert facts["revenue quarter"].unit == "USD"
    assert any(x.provenance.document and "sec.gov" in x.provenance.document for x in r.market_context)
    assert "revenue quarter" in app.render_markdown(r)
    assert all(s.status == "fixture" for s in r.sources)


@pytest.mark.parametrize(
    "when", ["2026-12-24T21:00:00Z", "2026-12-25T21:00:00Z", "2026-12-26T21:00:00Z", "2028-02-01T21:00:00Z"]
)
def test_rejects_non_session_targets(app, example, when):
    data = example("thesislab-NVDA")
    data["target"]["resolution_time"] = when
    with pytest.raises(RequestValidationError) as exc:
        app.parse_request(data)
    assert any(i.field == "target.resolution_time" for i in exc.value.issues)


def test_text_stock_early_close_and_crypto_request(app):
    data = app.draft_from_text("Will NVDA close above $140 on 2026-12-24?")
    assert data["target"]["observable"]["source"] == "yahoo"
    assert datetime.fromisoformat(data["target"]["resolution_time"]) == datetime(2026, 12, 24, 18, tzinfo=UTC)
    assert "company" in data["sources"]["families"]
    with pytest.raises(RequestValidationError) as exc:
        app.request_from_text("Will NVDA close above $140 on 2026-12-24 at 21:00 UTC?")
    assert any(i.field == "target.resolution_time" for i in exc.value.issues)
    coin = app.draft_from_text("Will HYPE be above $25 on 2026-12-24 18:00 UTC?")
    assert coin["target"]["observable"]["source"] == "hyperliquid"


def test_options_and_spot_are_context_only(app, example, override_source):
    req = example("thesislab-ETH")
    r = app.run(req)
    model = next(x for x in r.signal_families if x.family == "market_model")
    assert model.inputs[0].provenance.source_timestamp == datetime(2026, 12, 18, 17, 59, 59, 999000, tzinfo=UTC)
    assert any(f.family == "funding_liquidity" and f.status == "used" for f in r.signal_families)
    context = {x.name: x for x in r.market_context}
    assert {"Coinbase ETH spot", "Kraken ETH spot"} <= context.keys()
    ref = context["Deribit risk-neutral reference"]
    assert ref.value == pytest.approx(0.491791187)
    assert "2026-12-25T08:00:00Z" in ref.provenance.note
    override_source("deribit/book_summary_ETH_option_near_2026122418", lambda data: data.update(result=[]))
    override_source("coinbase/ticker_ETH-USD", lambda data: data.update(time="2026-11-01T00:00:00Z"))
    reduced = app.run(req)
    moves = [x for x in reduced.market_context if x.name.startswith("ETH change over")]
    assert [x.name for x in reduced.market_context if x not in moves] == ["Kraken ETH spot"]
    # Recent moves are recorded for the outside Hunch replay, context only, with their endpoints in the note.
    assert [m.name for m in moves] == ["ETH change over 4 h", "ETH change over 24 h"]
    assert all(m.unit == "%" and m.provenance.note and " to " in m.provenance.note for m in moves)
    assert r.probability == reduced.probability


@pytest.mark.parametrize("asset", ["ETH", "NVDA"])
def test_stale_history_cannot_create_a_forecast(app, example, asset):
    req = example(f"thesislab-{asset}")
    req["as_of"] = "2026-12-21T22:00:00Z"
    r = app.run(req)
    assert r.probability is None
    assert all(f.status != "used" for f in r.signal_families if f.role == "estimator")


def test_scoring_requires_the_actual_resolution_bar(app, example, monkeypatch):
    monkeypatch.setattr(cli, "utcnow", lambda: datetime(2026, 12, 28, tzinfo=UTC))
    for asset, when in [("NVDA", "2026-12-17T21:00:00Z"), ("ETH", "2026-12-18T18:00:00Z")]:
        target = example(f"thesislab-{asset}")["target"]
        assert cli._auto_outcome(app, target) is None
        target.update(resolution_time=when, threshold=1)
        assert cli._auto_outcome(app, target) == 1
