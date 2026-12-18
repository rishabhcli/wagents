"""MarketGrid as a chat agent: text → request, chat summary, ThesisLab handoff, watches, duration estimates.

Everything runs offline in fixture mode. ThesisLab is not imported: its handoff payload is validated against the
``thesislab schema request`` JSON Schema saved as a test fixture and compared with a ThesisLab example request.
"""

from __future__ import annotations

import contextlib
import json
import math
import re
from pathlib import Path
from typing import Any

import pytest
from marketgrid import chat
from marketgrid.schemas import MarketGridRequest, MarketGridResponse
from marketgrid.service import MarketGridService
from snowbank_core.errors import RequestValidationError
from snowbank_core.inference import find_numbers
from snowbank_core.publish import agent_listing
from snowbank_core.testing import make_settings

pytestmark = pytest.mark.integration

PKG = Path(__file__).resolve().parents[1]
OUTPUTS = PKG / "examples" / "outputs"
REQUESTS = PKG / "examples" / "requests"
THESIS_SCHEMA = Path(__file__).parent / "fixtures" / "thesislab_request.schema.json"
THESIS_EXAMPLE = PKG.parent / "thesislab" / "examples" / "requests" / "btc_threshold_kalshi.json"
AS_OF = "2026-12-18T10:34:19Z"
AGENT = "agent1qfemn54tc78w8rml070uyr3w2hmcmgrqp2hez7ghtkeylgh26505xhnudsv"
SUMMARY_FIXTURES = [
    "01_btc_stage_demo",
    "04_prediction_cross_venue",
    "07_nvda_equity_perp_reference",
    "08_agent_insights",
    "scenarios/conflict-okx",
    "scenarios/stale-binance",
]


@pytest.fixture
def service(tmp_path: Path) -> MarketGridService:
    return MarketGridService(make_settings(tmp_path))


def load(name: str) -> MarketGridResponse:
    return MarketGridResponse.model_validate_json((OUTPUTS / f"{name}.json").read_text(encoding="utf-8"))


def run_text(service: MarketGridService, text: str) -> tuple[dict[str, Any], MarketGridResponse]:
    draft = service.draft_from_text(text)
    response = service.run({**draft, "as_of": AS_OF})
    return draft, response


# -- numbers shown must come from the response ---------------------------------------------------------------
_TIMES = re.compile(
    r"\d{4}-\d{2}-\d{2}(?:T[\d:.]+)?Z?"
    r"|\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{1,2}(?:,? \d{4})?(?: \d{2}:\d{2} UTC)?\b"
    r"|\b\d{1,2}:\d{2}(?::\d{2})?(?: ?(?:UTC|ET|EST|EDT|PM|AM)\b|Z)?",
)
_NUMBER = re.compile(r"[-+]?\d{1,3}(?:,\d{3})+(?:\.\d+)?|[-+]?\d+(?:\.\d+)?")


def shown_numbers(text: str) -> list[str]:
    """Number literals a reader sees; dates, times and tokens mixing letters and digits (ids, 1024EX, 60s) are
    not quantities."""
    out: list[str] = []
    for token in _TIMES.sub(" ", text).split():
        if re.search(r"[A-Za-z]", token) and re.search(r"\d", token):
            continue
        out.extend(_NUMBER.findall(token))
    return out


def response_numbers(doc: Any) -> list[float]:
    out: list[float] = []

    def walk(x: Any) -> None:
        if isinstance(x, bool) or x is None:
            return
        if isinstance(x, int | float):
            out.append(float(x))
        elif isinstance(x, str):
            with contextlib.suppress(ValueError):
                out.append(float(x.replace(",", "")))
            out.extend(v for _, v, _ in find_numbers(x))
            out.extend(float(n.replace(",", "")) for n in shown_numbers(x))
        elif isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    walk(doc)
    return out


def unsupported_numbers(text: str, pool: list[float]) -> list[str]:
    """Numbers in ``text`` that match no response value at their displayed precision (or as a percent)."""
    bad = []
    for literal in shown_numbers(text):
        decimals = len(literal.split(".")[1]) if "." in literal else 0
        tol = 0.5001 * 10**-decimals + 1e-9
        target = abs(float(literal.replace(",", "")))
        if not any(abs(target - abs(p)) <= tol or abs(target - abs(p) * 100) <= tol for p in pool):
            bad.append(literal)
    return bad


@pytest.mark.parametrize("name", SUMMARY_FIXTURES)
def test_chat_summary_uses_only_response_numbers_and_no_json(service: MarketGridService, name: str) -> None:
    response = load(name)
    summary = service.chat_summary(response)
    pool = response_numbers(response.model_dump(mode="json"))
    assert summary.headline and len(summary.headline.splitlines()) <= 3
    texts = [summary.headline, *(f"{r.label}: {r.value}" for r in summary.rows)]
    for text in texts:
        assert unsupported_numbers(text, pool) == [], text
    for text in [*texts, summary.verification or "", *summary.caveats]:
        assert "{" not in text and "}" not in text, text
    assert summary.status == response.status.value
    assert summary.verification
    assert any(s.action == "full_report" for s in summary.next_steps)


def test_chat_summary_answers_first_and_credits_sponsors(service: MarketGridService) -> None:
    summary = service.chat_summary(load("scenarios/conflict-okx"))
    first, second, third = summary.headline.splitlines()
    assert first.startswith("Consensus BTC 44,277.53")
    assert second.startswith("Sufficient evidence")
    assert "OKX" in third and "+195.4 bps" in third
    labels = [r.label for r in summary.rows]
    assert labels[0] == "BTC consensus" and "Stale or conflicting feeds" in labels
    assert any(label.startswith("Settlement: Kalshi vs Polymarket") for label in labels)
    assert any("lognormal reference" in r.value for r in summary.rows)
    assert summary.credits == ["Riverbit testnet", "1024EX"]
    assert any("testnet is not mainnet evidence" in c for c in summary.caveats)
    assert any("HTTP 451" in c for c in summary.caveats)
    assert "settlement quotes verified verbatim" in (summary.verification or "")
    steps = {s.action: s for s in summary.next_steps}
    assert steps["handoff"].target == "thesislab" and steps["handoff"].primary
    assert steps["watch"].label == "Watch for re-convergence"
    assert "Glasser" in service.chat_summary(load("07_nvda_equity_perp_reference")).credits
    assert service.chat_summary(load("08_agent_insights")).credits == ["Agentverse insights"]


# -- text → request ------------------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("text", "instruments"),
    [
        (
            "Check December CPI at KXCPI-26DEC-T-0.1.",
            [{"venue": "kalshi", "symbol": "KXCPI-26DEC-T-0.1"}],
        ),
        (
            "Is KXBTCD-26DEC1817-T44999.99 cheap vs spot?",
            [{"venue": "kalshi", "symbol": "KXBTCD-26DEC1817-T44999.99"}],
        ),
        (
            "compare https://kalshi.com/markets/kxbtcd/bitcoin-price-abovebelow/kxbtcd-26dec1817 with binance",
            [{"venue": "kalshi", "symbol": "KXBTCD-26DEC1817"}],
        ),
        (
            "odds on https://polymarket.com/event/bitcoin-above-on-december-19-2026 vs KXBTCD?",
            [
                {"venue": "polymarket", "symbol": "bitcoin-above-on-december-19-2026"},
                {"venue": "kalshi", "symbol": "KXBTCD"},
            ],
        ),
        (
            "https://polymarket.com/event/bitcoin-above-on-december-19-2026/bitcoin-above-44k-on-december-19-2026",
            [
                {
                    "venue": "polymarket",
                    "symbol": "bitcoin-above-on-december-19-2026/bitcoin-above-44k-on-december-19-2026",
                }
            ],
        ),
    ],
)
def test_market_links_become_valid_instruments(
    service: MarketGridService, text: str, instruments: list[dict[str, str]]
) -> None:
    draft = service.draft_from_text(text)
    assert draft["question"] == text
    assert draft["instruments"] == instruments
    assert {"odds", "settlement_rules"} <= set(draft["fields"])
    service.parse_request(draft)


def test_plain_text_and_json_drafts(service: MarketGridService) -> None:
    assert service.draft_from_text("  what's BTC funding on riverbit vs okx?  ") == {
        "question": "what's BTC funding on riverbit vs okx?"
    }
    assert service.draft_from_text('```json\n{"assets": ["eth"]}\n```') == {"assets": ["eth"]}
    with pytest.raises(RequestValidationError) as err:
        service.request_from_text("{}")
    fields = {i.field for i in err.value.issues}
    assert any(f in spec.issue_fields for spec in service.form_fields() for f in fields)


def test_agent_address_becomes_an_agent_check(service: MarketGridService) -> None:
    draft, response = run_text(service, f"check this agent before I hire it: {AGENT}")
    assert draft["instruments"] == [{"venue": "agentverse", "symbol": AGENT}]
    assert draft["fields"] == ["agent_insights"] and draft["source_allowlist"] == ["agentverse"]
    assert [i.id for i in response.instruments] == [f"agent:agentverse:{AGENT}"]
    summary = service.chat_summary(response)
    assert "no recent ASI:One traffic" in summary.headline
    assert summary.credits == ["Agentverse insights"]
    assert not any(s.action == "handoff" for s in summary.next_steps)


def test_normalize_intent_extracts_settlement_terms_for_one_contract(service: MarketGridService) -> None:
    text = "Normalize this contract: https://kalshi.com/markets/kxbtcd/bitcoin-price-abovebelow/kxbtcd-26dec1817"
    draft, response = run_text(service, text)
    assert draft["fields"] == ["settlement_rules"]
    assert draft["max_event_contracts_per_venue"] == 1
    assert draft["source_allowlist"] == ["binance", "kalshi"]  # spot anchors the strike choice
    [terms] = response.settlement
    assert terms.contract_id.startswith("KXBTCD-26DEC1817-")
    assert terms.settlement_source == "CF Benchmarks BRTI" and terms.averaging_window_seconds == 60
    summary = service.chat_summary(response)
    assert summary.headline.startswith(f"Kalshi {terms.contract_id}:")
    assert "CF Benchmarks BRTI" in summary.headline
    labels = [r.label for r in summary.rows]
    assert "Settlement source" in labels and "Ambiguities" in labels and "BTC consensus" not in labels
    assert [s.label for s in summary.next_steps][1] == "Watch for rule changes"
    pool = response_numbers(response.model_dump(mode="json"))
    assert unsupported_numbers(summary.headline, pool) == []


def test_normalize_polymarket_market_link_selects_that_market(service: MarketGridService) -> None:
    text = (
        "normalize this contract: https://polymarket.com/event/bitcoin-above-on-december-19-2026/"
        "bitcoin-above-44k-on-december-19-2026"
    )
    _, response = run_text(service, text)
    assert [t.contract_id for t in response.settlement] == ["7775524"]
    assert response.settlement[0].strike == 44000


def test_kalshi_event_ticker_keeps_to_that_event(service: MarketGridService) -> None:
    response = service.run(
        {
            "instruments": [{"venue": "kalshi", "symbol": "KXBTCD-26DEC1817"}],
            "fields": ["odds", "settlement_rules"],
            "source_allowlist": ["kalshi", "binance"],
            "as_of": AS_OF,
        }
    )
    ids = [t.contract_id for t in response.settlement]
    assert ids and all(i.startswith("KXBTCD-26DEC1817-T") for i in ids)
    assert all(i.status == "resolved" for i in response.instruments if i.venue.value == "kalshi")


def test_starter_prompts_draft_into_valid_requests(service: MarketGridService) -> None:
    prompts = service.starter_prompts
    assert len(prompts) == 4
    drafts = [service.draft_from_text(p) for p in prompts]
    for draft in drafts:
        service.parse_request(draft)
    assert drafts[2]["fields"] == ["settlement_rules"]
    assert prompts[3] in agent_listing("marketgrid").starter_prompts
    assert drafts[3]["instruments"] == [{"venue": "agentverse", "symbol": agent_listing("thesislab").address}]


# -- ThesisLab handoff ---------------------------------------------------------------------------------------
HANDOFF_FIXTURES = ["01_btc_stage_demo", "04_prediction_cross_venue", "06_messy_natural_language"]


@pytest.mark.parametrize("name", HANDOFF_FIXTURES)
def test_thesislab_handoff_is_a_valid_thesislab_request(name: str) -> None:
    jsonschema = pytest.importorskip("jsonschema")
    response = load(name)
    payload = chat.thesislab_handoff(response)
    assert payload is not None
    jsonschema.validate(payload, json.loads(THESIS_SCHEMA.read_text(encoding="utf-8")))
    example = json.loads(THESIS_EXAMPLE.read_text(encoding="utf-8"))
    for key in ("question", "target", "decision_deadline", "sources", "context"):
        assert key in example and key in payload
    assert set(payload["target"]) <= set(example["target"])
    assert set(payload["target"]["observable"]) <= set(example["target"]["observable"])
    # every number and time comes from one Kalshi contract in the snapshot
    [terms] = [t for t in response.settlement if t.contract_id == payload["sources"]["markets"][0]["market_id"]]
    assert terms.venue.value == "kalshi"
    assert payload["target"]["threshold"] == terms.strike
    assert payload["target"]["resolution_time"] == terms.settlement_time.isoformat().replace("+00:00", "Z")
    assert payload["decision_deadline"] <= payload["target"]["resolution_time"]
    assert payload["target"]["comparator"] == ">" and terms.comparison == "above"
    assert "decision" not in payload  # capital is the buyer's, not the snapshot's


def test_thesislab_handoff_targets_the_strike_the_buyer_named() -> None:
    payload = chat.thesislab_handoff(load("06_messy_natural_language"))  # "above 45k today"
    assert payload is not None and payload["target"]["threshold"] == 44999.99


def test_no_handoff_without_a_threshold_contract() -> None:
    for name in ("05_eth_funding_comparison", "07_nvda_equity_perp_reference", "08_agent_insights"):
        assert chat.thesislab_handoff(load(name)) is None


# -- watches -------------------------------------------------------------------------------------------------
_CMP = {
    ">": lambda a, b: a > b,
    ">=": lambda a, b: a >= b,
    "<": lambda a, b: a < b,
    "<=": lambda a, b: a <= b,
    "==": lambda a, b: a == b,
    "!=": lambda a, b: a != b,
}


def test_watch_spec_is_well_formed_and_stable_across_runs(service: MarketGridService) -> None:
    request = (REQUESTS / "04_prediction_cross_venue.json").read_text(encoding="utf-8")
    first, second = service.run(request), service.run(request)
    assert first.metadata.request_id != second.metadata.request_id
    spec_a, spec_b = service.watch_spec(first), service.watch_spec(second)
    assert spec_a is not None and spec_b is not None
    assert spec_a.conditions == spec_b.conditions
    ids = [c.id for c in spec_a.conditions]
    assert len(ids) == len(set(ids)) and 1 <= len(ids) <= 10
    assert "inv:BTC:consensus_band:below" in ids and "inv:BTC:consensus_band:above" in ids
    assert any(i.endswith(":mid_band:above") for i in ids) and any(i.endswith(":rules") for i in ids)
    for c in spec_a.conditions:
        assert math.isfinite(c.threshold) and c.current is not None and math.isfinite(c.current)
        assert not _CMP[c.comparator](c.current, c.threshold), f"{c.id} fires on its own snapshot"
    assert 120 <= spec_a.period_seconds <= 300
    recheck = spec_a.recheck_request
    assert recheck["compare_to"] == first.metadata.request_id and recheck["detail"] == "summary"
    assert "as_of" not in recheck
    # the series spec is replaced by the watched contracts; Polymarket stays pinned to its event
    assert {"venue": "kalshi", "symbol": "KXBTCD-26DEC1817-T44999.99"} in recheck["instruments"]
    assert not any(i.get("symbol") == "KXBTCD" for i in recheck["instruments"])
    service.parse_request(recheck)
    assert {k: v for k, v in spec_b.recheck_request.items() if k != "compare_to"} == {
        k: v for k, v in recheck.items() if k != "compare_to"
    }


def test_watch_spec_rebuilds_the_recheck_without_an_audit_record() -> None:
    response = load("scenarios/conflict-okx")
    spec = chat.watch_spec(response)
    assert spec is not None
    by_id = {c.id: c for c in spec.conditions}
    convergence = by_id["watch:cmp:BTC:price_usd:max_deviation"]
    assert convergence.comparator == "<=" and convergence.current == 195.41 and convergence.threshold == 50
    assert by_id["inv:BTC-USDC:perp:1024ex-mainnet:funding_sign"].comparator == "<"
    MarketGridRequest.model_validate(spec.recheck_request)
    assert chat.watch_spec(load("08_agent_insights")) is None


# -- duration estimate and chat defaults ---------------------------------------------------------------------
def test_estimate_seconds_grows_with_the_work_requested(service: MarketGridService) -> None:
    def est(**payload: Any) -> int:
        return service.estimate_seconds(service.parse_request(payload))

    prices = est(assets=["BTC"], fields=["price"])
    with_question = est(question="BTC on Riverbit vs Binance", assets=["BTC"], fields=["price"])
    with_events = est(question="BTC on Riverbit vs Binance", assets=["BTC"], fields=["price", "odds"])
    two_assets = est(question="BTC and ETH on Riverbit vs Binance", assets=["BTC", "ETH"], fields=["price", "odds"])
    full = est(
        question="BTC and ETH on Riverbit vs Binance", assets=["BTC", "ETH"], fields=["price", "odds"], detail="full"
    )
    assert prices < with_question < with_events < two_assets < full
    agent = est(instruments=[{"venue": "agentverse", "symbol": AGENT}], fields=["agent_insights"])
    assert prices >= 5 and agent < with_events and full <= 180
    # a question-only request is estimated from its wording (odds and settlement imply contract extraction)
    assert est(question="kalshi odds btc closes above 45k today") > est(question="btc funding on okx")


def test_chat_defaults_only_trim_the_provenance_listing(service: MarketGridService) -> None:
    full = service.parse_request({"question": "BTC?", "detail": "full", "max_event_contracts_per_venue": 5})
    trimmed = service.chat_defaults(full)
    assert trimmed.detail == "standard"
    assert trimmed.model_dump(exclude={"detail"}) == full.model_dump(exclude={"detail"})
    summary = service.parse_request({"question": "BTC?", "detail": "summary"})
    assert service.chat_defaults(summary) == summary
    assert service.plan_consultations(summary) == []


def test_mixed_equity_and_crypto_quote_query_resolves_crcl_fet_sol_in_chat(tmp_path: Path) -> None:
    import asyncio

    from marketgrid.schemas import Venue
    from snowbank_core.chat.controller import ChatController
    from snowbank_core.chat.session import MemorySessionStore
    from snowbank_core.config import DataMode, InferenceMode
    from snowbank_core.testing import fixed_clock, mock_transport
    from uagents_core.contrib.protocols.chat import ChatMessage, TextContent

    yahoo_crcl = {
        "chart": {
            "result": [
                {
                    "meta": {
                        "currency": "USD",
                        "symbol": "CRCL",
                        "exchangeName": "NYQ",
                        "instrumentType": "EQUITY",
                        "exchangeTimezoneName": "America/New_York",
                        "shortName": "Circle Internet Group",
                        "regularMarketPrice": 45.56,
                        "regularMarketTime": 1797627600,  # 2026-12-18T21:00:00Z (Fri close)
                        "regularMarketDayHigh": 46.10,
                        "regularMarketDayLow": 44.20,
                        "regularMarketVolume": 1850000,
                        "fiftyTwoWeekHigh": 82.00,
                        "fiftyTwoWeekLow": 29.00,
                    },
                    "timestamp": [1797517800, 1797604200],  # Thu & Fri opens
                    "indicators": {
                        "quote": [
                            {
                                "open": [44.0, 44.9],
                                "high": [45.0, 46.1],
                                "low": [43.5, 44.2],
                                "close": [44.86, 45.56],
                                "volume": [1500000, 1850000],
                            }
                        ]
                    },
                }
            ]
        }
    }
    routes = {
        "https://query1.finance.yahoo.com/v8/finance/chart/CRCL": yahoo_crcl,
        "https://api.exchange.coinbase.com/products/FET-USD/ticker": {
            "price": "0.08948",
            "bid": "0.0894",
            "ask": "0.0895",
            "volume": "12602313.4",
            "time": "2026-12-18T21:59:30Z",
        },
        "https://api.exchange.coinbase.com/products/FET-USD/stats": {
            "open": "0.09241",
            "high": "0.0933",
            "low": "0.08781",
            "last": "0.08948",
            "volume": "12602313.4",
        },
        "https://api.exchange.coinbase.com/products/SOL-USD/ticker": {
            "price": "57.68",
            "bid": "57.67",
            "ask": "57.69",
            "volume": "1525217.85",
            "time": "2026-12-18T21:59:45Z",
        },
        "https://api.exchange.coinbase.com/products/SOL-USD/stats": {
            "open": "57.66",
            "high": "58.09",
            "low": "54.61",
            "last": "57.68",
            "volume": "1525217.85",
        },
        "https://api.exchange.coinbase.com/": RuntimeError("unexpected endpoint"),
        "": (404, {"error": "not found"}),
    }
    clock = fixed_clock("2026-12-18T22:00:00Z")  # US equity closed, Coinbase live
    service = MarketGridService(
        make_settings(tmp_path, data_mode=DataMode.LIVE, inference_mode=InferenceMode.OFF),
        clock=clock,
        transport=mock_transport(routes),
        audit=False,
    )
    controller = ChatController(service, MemorySessionStore(), clock=clock)
    q = (
        "Compare CRCL, FET, and SOL: latest prices, 24h changes, day ranges, 52-week ranges, "
        "and volume from Coinbase and Yahoo with sources and timestamps"
    )

    async def ask() -> list[ChatMessage]:
        return [m async for m in controller.handle("u1", ChatMessage(content=[TextContent(text=q)]))]

    loop = asyncio.new_event_loop()
    try:
        replies = loop.run_until_complete(ask())
    finally:
        loop.close()
    text = replies[-1].text()
    assert "{" not in text and "}" not in text
    assert "CRCL" in text and "FET" in text and "SOL" in text
    assert "**Sources**" in text
    assert "query1.finance.yahoo.com/v8/finance/chart/CRCL" in text
    assert "api.exchange.coinbase.com/products/FET-USD" in text
    assert "1,850,000" in text and "29.00" in text and "82.00" in text
    assert "0.08945" in text and "57.68" in text
    # Direct run in chat mode confirms closed equity doesn't cause INSUFFICIENT_EVIDENCE or event bloat.
    resp = service.run(service.chat_defaults(service.request_from_text(q)), chat=True)
    assert resp.intent.assets == ["CRCL", "FET", "SOL"]
    assert resp.evidence.sufficient is True
    assert {s.source for s in resp.sources} == {Venue.COINBASE.value, Venue.YAHOO.value}
    summary = service.chat_summary(resp)
    pool = response_numbers(resp.model_dump(mode="json"))
    for chunk in [summary.headline, *(f"{r.label}: {r.value}" for r in summary.rows)]:
        assert unsupported_numbers(chunk, pool) == [], chunk
    assert summary.references and any("CRCL" in ref for ref in summary.references)


def test_unknown_ticker_is_reported_not_silently_ignored(tmp_path: Path) -> None:
    from snowbank_core.config import DataMode, InferenceMode
    from snowbank_core.testing import fixed_clock, mock_transport

    routes = {
        "https://query1.finance.yahoo.com/v8/finance/chart/ZZZNOPE": (
            404,
            {"chart": {"result": None, "error": {"code": "Not Found"}}},
        ),
    }
    clock = fixed_clock("2026-12-18T16:00:00Z")
    service = MarketGridService(
        make_settings(tmp_path, data_mode=DataMode.LIVE, inference_mode=InferenceMode.OFF),
        clock=clock,
        transport=mock_transport(routes),
        audit=False,
    )
    resp = service.run({"question": "Quote $ZZZNOPE from Yahoo"}, chat=True)
    assert "ZZZNOPE" in resp.intent.assets
    assert not resp.evidence.sufficient
    assert any("ZZZNOPE" in m for m in resp.evidence.missing)
    assert any("ZZZNOPE" in ref for ref in service.chat_summary(resp).references)


def test_watch_never_rebuys_glasser_quotes_or_changes_consensus(service: MarketGridService) -> None:
    response = load("07_nvda_equity_perp_reference")
    original = json.loads((REQUESTS / "07_nvda_equity_perp_reference.json").read_text())
    spec = chat.watch_spec(response, original)
    assert spec and set(spec.recheck_request["source_allowlist"]) == {"riverbit", "1024ex"}
    price = next(g for g in response.comparisons if g.id.endswith("price_usd"))
    next(e for e in price.entries if e.venue.value == "glasser").included_in_consensus = True
    assert chat.watch_spec(response, original) is None
