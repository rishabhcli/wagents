"""Chat contract: text drafts, form fields, review before execution, summaries, consultations, watches.

Everything runs offline: the chat parses replay recorded model outputs (fixtures/inference/
positionforge.parse_request, recorded at 2026-12-18T15:00Z), venue data replays recorded fixtures, and
the sibling payloads are checked against the siblings' schema *source* (parsed, never imported).
"""

from __future__ import annotations

import ast
import copy
import json
import math
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
from positionforge import chat
from positionforge.ledger import list_ledgers
from positionforge.model_inputs import effective_rules
from positionforge.pipeline import fact_numbers
from positionforge.schemas import PositionForgeRequest, PositionForgeResponse
from positionforge.service import PositionForgeService
from snowbank_core.chat.types import ConsultResult
from snowbank_core.config import DataMode, InferenceMode
from snowbank_core.errors import ExecutionForbidden, RequestValidationError
from snowbank_core.inference.grounding import find_numbers
from snowbank_core.testing import ScriptedProvider, fixed_clock, make_settings, mock_transport

pytestmark = pytest.mark.contract

PKG = Path(__file__).resolve().parents[1]
PACKAGES = PKG.parent
REQUESTS = PKG / "examples" / "requests"
SOURCES = PKG / "fixtures" / "sources"
PARSED_AT = "2026-12-18T15:00:00Z"
LINK_PROMPT = (
    "Long BTC on the Riverbit testnet perp into 5pm ET today, hedged with "
    "https://kalshi.com/markets/kxbtcd/bitcoin-price-abovebelow/KXBTCD-26DEC1817-T44499.99 . Max 8% drawdown, paper."
)


@pytest.fixture
def service(tmp_path: Path) -> PositionForgeService:
    return PositionForgeService(make_settings(tmp_path), clock=fixed_clock(PARSED_AT), audit=False)


def merge(base: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    """What the chat layer does on approve: deep-merge the step payload into the last request."""
    out = copy.deepcopy(base)
    for key, value in patch.items():
        out[key] = merge(out[key], value) if isinstance(value, dict) and isinstance(out.get(key), dict) else value
    return out


def example(stem: str) -> dict[str, Any]:
    payload: dict[str, Any] = json.loads((REQUESTS / f"{stem}.json").read_text(encoding="utf-8"))
    return payload


def ledgers(service: PositionForgeService) -> list[Path]:
    return list_ledgers(service.settings.home / "positionforge" / "ledgers")


def plan_only(
    service: PositionForgeService, payload: dict[str, Any]
) -> tuple[PositionForgeRequest, PositionForgeResponse]:
    req = service.chat_defaults(service.parse_request(payload))
    return req, service.run(req)


# ---------------------------------------------------------------------------------------------
# chat text -> draft -> form
# ---------------------------------------------------------------------------------------------
def test_starter_prompts_parse_from_recorded_drafts(service: PositionForgeService) -> None:
    drafts = [service.draft_from_text(p) for p in chat.STARTER_PROMPTS]
    first, poly, no_capital, events = drafts
    kalshi = next(i for i in first["instruments"] if i["venue"] == "kalshi")
    assert kalshi["symbol"] == "KXBTCD-26DEC1817@44500"
    assert first["capital"] == 5000 and first["limits"]["max_drawdown_pct"] == pytest.approx(0.08)
    assert first["rules"]["hedges"][0] == {"primary": "btc_perp", "hedge": kalshi["id"], "relation": "protective"}
    # the model read "Riverbit testnet" as testnet execution; without a 1024EX testnet leg that is paper
    assert first["execution"]["mode"] == "paper"
    assert {i["symbol"] for i in poly["instruments"]} == {"BTC", "bitcoin-above-44k-on-december-19-2026"}
    assert poly["horizon"]["horizon_end"].startswith("2026-12-19T17:00")
    assert "capital" not in no_capital and "capital" in no_capital[chat.MISSING_KEY]
    assert events["probability_views"][0]["probability"] == 0.6
    for draft in (first, poly, events):
        req = service.parse_request(draft)  # complete drafts validate; missing_information is consumed
        assert req.execution.mode == "paper"


def test_missing_capital_becomes_form_fields_and_the_answer_resumes(service: PositionForgeService) -> None:
    draft = service.draft_from_text(chat.STARTER_PROMPTS[2])
    with pytest.raises(RequestValidationError) as exc:
        service.parse_request(draft)
    issues = exc.value.issues
    fields = service.form_fields()

    def asked(spec: Any) -> bool:
        by_issue = any(i.field == f or i.field.startswith(f + ".") for i in issues for f in spec.issue_fields)
        by_phrase = any(
            i.field == chat.MISSING_KEY and any(k in i.problem.lower() for k in spec.missing_keys) for i in issues
        )
        return by_issue or by_phrase

    names = {f.name for f in fields if asked(f)}
    assert {"capital", "event_probability", "max_position_pct"} <= names
    assert not any("decision deadline" in i.problem for i in issues)  # no form field can answer it: not asked
    capital = next(f for f in fields if f.name == "capital")
    assert capital.kind == "number" and capital.path == "capital"
    dd = next(f for f in fields if f.name == "max_drawdown_pct")
    assert dd.scale == 0.01 and dd.path == "limits.max_drawdown_pct"
    # the form answers are written into the draft at each field's path, then parsed again
    answered = {**draft, "capital": 4000, chat.EVENT_PROBABILITY_KEY: 55}
    req = service.parse_request(answered)
    assert req.capital == 4000
    (view,) = req.probability_views
    assert view.instrument_id == "kalshi_btc" and view.probability == pytest.approx(0.55)
    assert view.source == "your answer in chat"


def test_pasted_links_become_instruments_even_if_the_model_misses_them() -> None:
    draft: dict[str, Any] = {"instruments": [{"id": "btc_perp", "venue": "riverbit_testnet", "symbol": "BTC"}]}
    missing: list[str] = []
    chat.apply_market_links(
        draft, LINK_PROMPT + " https://polymarket.com/event/bitcoin-above-on-december-19-2026", missing
    )
    kalshi = draft["instruments"][1]
    assert kalshi == {
        "id": "kalshi_kxbtcd_26dec1817_t44499_99",
        "venue": "kalshi",
        "symbol": "KXBTCD-26DEC1817-T44499.99",
    }
    assert any("bitcoin-above-on-december-19-2026" in m for m in missing)  # an event without a strike: ask
    url_symbol = {"instruments": [{"id": "k", "venue": "kalshi", "symbol": LINK_PROMPT.split()[-6]}]}
    chat.apply_market_links(url_symbol, "", [])
    assert url_symbol["instruments"][0]["symbol"] == "KXBTCD-26DEC1817-T44499.99"


def test_link_prompt_runs_end_to_end_plan_only(service: PositionForgeService) -> None:
    draft = service.draft_from_text(LINK_PROMPT)
    assert any(i["symbol"] == "KXBTCD-26DEC1817-T44499.99" for i in draft["instruments"])
    with pytest.raises(RequestValidationError):
        service.parse_request(draft)  # capital missing
    req, resp = plan_only(service, {**draft, "capital": 5000})
    assert req.execution.submit is False
    assert resp.execution_mode.value == "plan_only" and not resp.fills and resp.ledger is None
    assert all(o.status in ("planned", "rejected") and o.submission is None for o in resp.orders)
    assert ledgers(service) == []


# ---------------------------------------------------------------------------------------------
# review before execution
# ---------------------------------------------------------------------------------------------
def test_plan_instruction_is_already_enforced_by_chat(service: PositionForgeService) -> None:
    payload = example("btc_perp_hedged_kalshi")
    payload["rules"]["constraints_text"] = "Plan only. Do not submit orders."
    req, plan = plan_only(service, payload)
    assert not req.execution.submit and plan.orders and not plan.fills
    assert not plan.ledger and not ledgers(service)
    assert not any(c.task == "positionforge.parse_constraints" for c in plan.metadata.inference.calls)
    assert not any(n.code in {"constraint_unmapped", "constraints_not_parsed"} for n in plan.notices)


def test_plan_instruction_preserves_other_constraints(tmp_path: Path) -> None:
    payload = example("btc_perp_hedged_kalshi")
    payload["rules"]["constraints_text"] = "Plan only. Max drawdown 3%. Avoid news."
    provider = ScriptedProvider(
        {
            "ConstraintDraft": {
                "max_loss_per_position_pct": None,
                "max_position_pct": None,
                "max_drawdown_pct": 0.03,
                "close_all_by_utc": None,
                "stop_loss_pct": None,
                "excluded_venues": [],
                "quotes": [{"field": "max_drawdown_pct", "quote": "Max drawdown 3%"}],
                "unparsed": ["Plan only.", "Avoid news."],
            }
        }
    )
    service = PositionForgeService(
        make_settings(tmp_path, inference_mode=InferenceMode.LIVE),
        provider_factory=lambda _: provider,
        clock=fixed_clock(PARSED_AT),
    )
    req = service.chat_defaults(service.parse_request(payload))
    ctx = service.new_context()
    try:
        effective = effective_rules(req, ctx, ctx.clock.now())
        assert effective.limits.max_drawdown_pct == 0.03
        assert [n.message for n in ctx.notices if n.code == "constraint_unmapped"] == [
            "constraint not mapped to a rule: Avoid news."
        ]
    finally:
        ctx.close()


def test_plan_only_then_approve_executes_the_reviewed_plan_once(service: PositionForgeService) -> None:
    req, plan = plan_only(service, example("btc_perp_hedged_kalshi"))
    assert plan.decision == "positions" and plan.execution_mode.value == "plan_only"
    assert plan.orders and not plan.fills and not plan.positions and plan.results is None and plan.ledger is None
    assert all(o.execution_mode.value == "plan_only" and o.status == "planned" for o in plan.orders)
    assert ledgers(service) == []
    summary = service.chat_summary(plan)
    (approve,) = [s for s in summary.next_steps if s.action == "execute"]
    assert approve.primary and approve.label == "Paper-execute this plan"
    assert approve.payload == {
        "execution": {"submit": True, "mode": "paper", "approved_plan": plan.metadata.input_sha256}
    }

    approved = merge(req.model_dump(mode="json"), approve.payload)
    executed_req = service.chat_defaults(service.parse_request(approved))  # applying defaults again is harmless
    assert executed_req.execution.submit is True
    done = service.run(executed_req)
    assert done.execution_mode.value == "paper" and done.fills and done.ledger is not None
    assert [(o.instrument_id, o.size) for o in done.orders] == [(o.instrument_id, o.size) for o in plan.orders]
    assert done.metrics is not None and plan.metrics is not None
    assert done.metrics.pnl.cvar == pytest.approx(plan.metrics.pnl.cvar)  # same seed, same data: same plan
    assert len(ledgers(service)) == 1
    after = service.chat_summary(done)
    assert [s.label for s in after.next_steps][:2] == ["Mark to market", "Watch stops"]
    assert done.ledger.portfolio_id in json.dumps(after.model_dump())

    # the approval is single-use: chat defaults fall back to a plan, and the pipeline refuses a replay
    assert service.chat_defaults(service.parse_request(approved)).execution.submit is False
    again = service.run(service.parse_request(approved))
    assert again.decision == "rejected" and "already executed" in again.rejection_reasons[0]
    assert not again.fills and len(ledgers(service)) == 1
    # a request that differs from the approved plan never executes under that approval
    changed = merge(approved, {"capital": 20000})
    refused = service.run(service.parse_request(changed))
    assert refused.decision == "rejected" and "differs from the plan" in refused.rejection_reasons[0]
    assert not refused.fills and len(ledgers(service)) == 1


@pytest.mark.failure
@pytest.mark.parametrize("mode", ["live", "mainnet"])
def test_plan_only_does_not_open_other_modes(service: PositionForgeService, mode: str) -> None:
    payload = example("btc_perp_hedged_kalshi")
    payload["execution"] = {**payload["execution"], "mode": mode, "submit": False}
    with pytest.raises(ExecutionForbidden):
        service.parse_request(payload)


class Recording(httpx.BaseTransport):
    def __init__(self, routes: dict[str, Any]) -> None:
        self.inner = mock_transport(routes)
        self.requests: list[httpx.Request] = []

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self.inner.handle_request(request)


def _recorded(*venues: str) -> dict[str, Any]:
    routes: dict[str, Any] = {}
    for venue in venues:
        for path in (SOURCES / venue).glob("*.json"):
            rec = json.loads(path.read_text(encoding="utf-8"))
            if rec.get("endpoint", "").startswith("https://") and " " not in rec["endpoint"]:
                routes[rec["endpoint"]] = rec["data"]
    return dict(sorted(routes.items(), key=lambda kv: -len(kv[0])))


@pytest.mark.failure
def test_testnet_plan_only_sends_nothing_and_approval_sends_one_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("EX1024_TESTNET_API_KEY", "test-key-not-real")
    monkeypatch.setenv("EX1024_TESTNET_API_SECRET", "test-secret-not-real")
    reply = {
        "success": True,
        "data": {"orderId": "t-1", "status": "filled", "filledSize": "0.0003", "avgFillPrice": "44700.5"},
    }
    transport = Recording(
        {"https://api-testnet-stable.1024ex.com/api/v1/perp/orders": reply, **_recorded("1024ex_testnet", "binance")}
    )
    settings = make_settings(tmp_path, data_mode=DataMode.LIVE, inference_mode=InferenceMode.OFF)
    service = PositionForgeService(settings, transport=transport, audit=False)
    captured = json.loads((SOURCES / "1024ex_testnet" / "perp_BTC-USDC_orderbook.json").read_text())["captured_at"]
    payload = {**example("testnet_order"), "as_of": captured}
    req, plan = plan_only(service, payload)
    assert plan.decision == "positions" and plan.execution_mode.value == "plan_only"
    assert all(r.method == "GET" for r in transport.requests)  # no order, no signed request
    assert not plan.fills and plan.ledger is None and ledgers(service) == []
    approve = chat.execute_step(plan)
    assert approve is not None and approve.label == "Send to 1024EX testnet"
    assert approve.payload["execution"]["mode"] == "testnet"
    done = service.run(
        service.chat_defaults(service.parse_request(merge(req.model_dump(mode="json"), approve.payload)))
    )
    posts = [r for r in transport.requests if r.method != "GET"]
    assert [(p.url.host, p.url.path) for p in posts] == [("api-testnet-stable.1024ex.com", "/api/v1/perp/orders")]
    assert done.execution_mode.value == "testnet" and done.ledger is not None


# ---------------------------------------------------------------------------------------------
# summary
# ---------------------------------------------------------------------------------------------
def test_chat_summary_numbers_come_from_the_response(service: PositionForgeService) -> None:
    _, plan = plan_only(service, example("btc_perp_hedged_kalshi"))
    summary = service.chat_summary(plan)
    assert summary.headline.startswith("Plan for review, not executed (paper on approval)")
    assert plan.metrics is not None
    assert f"{plan.metrics.pnl.cvar:,.2f}".lstrip("-") in summary.headline
    assert "proxy" in summary.headline
    labels = [r.label for r in summary.rows]
    assert labels[:2] == ["Order 1: Riverbit testnet BTC", "Order 2: Kalshi KXBTCD-26DEC1817-T44499.99"]
    assert {"Expected P&L", "Worst case / CVaR", "Max drawdown vs limit", "Binding constraint"} <= set(labels)
    assert "Riverbit testnet" in summary.credits
    assert any(c.startswith("Paper fills assume") for c in summary.caveats)
    facts = fact_numbers(plan.model_dump(mode="json"))
    text = "\n".join([summary.headline, *(f"{r.label} {r.value}" for r in summary.rows)])
    for raw, value, _ in find_numbers(text):
        assert any(math.isclose(value, f, rel_tol=6e-3, abs_tol=0.006) for f in facts), raw


def test_rejected_and_no_position_summaries_offer_no_execution(service: PositionForgeService) -> None:
    rejected = PositionForgeResponse.model_validate_json(
        (PKG / "examples" / "outputs" / "mismatched_hedge_rejected.json").read_text(encoding="utf-8")
    )
    summary = service.chat_summary(rejected)
    assert summary.headline.startswith("Rejected:")
    assert not any(s.action == "execute" for s in summary.next_steps)


# ---------------------------------------------------------------------------------------------
# consultations
# ---------------------------------------------------------------------------------------------
def _schema_classes(path: Path) -> tuple[dict[str, dict[str, tuple[str, bool]]], dict[str, set[str]]]:
    """Field name -> (annotation source, required) per class, plus module-level Literal aliases."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    classes: dict[str, dict[str, tuple[str, bool]]] = {}
    literals: dict[str, set[str]] = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Subscript):
            src = ast.unparse(node.value)
            if src.startswith("Literal["):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        literals[target.id] = set(ast.literal_eval(f"[{src[8:-1]}]"))
        if isinstance(node, ast.ClassDef):
            fields: dict[str, tuple[str, bool]] = {}
            for item in node.body:
                if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
                    required = item.value is None
                    if isinstance(item.value, ast.Call) and getattr(item.value.func, "id", "") == "Field":
                        has = bool(item.value.args) or any(
                            k.arg in ("default", "default_factory") for k in item.value.keywords
                        )
                        required = not has
                    fields[item.target.id] = (ast.unparse(item.annotation), required)
            classes[node.name] = fields
    return classes, literals


def assert_matches_schema(payload: Any, cls: str, path: Path, where: str = "$") -> None:
    classes, literals = _schema_classes(path)

    def check(value: Any, annotation: str, at: str) -> None:
        if annotation.startswith("Literal[") and isinstance(value, str):
            assert value in set(ast.literal_eval(f"[{annotation[8:-1]}]")), f"{at}: {value!r} not in {annotation}"
            return
        names = [n for n in classes if n in annotation.replace("[", " ").replace("]", " ").replace("|", " ").split()]
        lits = [n for n in literals if n in annotation]
        if isinstance(value, dict) and names:
            walk(value, names[0], at)
        elif isinstance(value, list):
            for i, item in enumerate(value):
                check(item, annotation.removeprefix("list[").removesuffix("]"), f"{at}[{i}]")
        elif isinstance(value, str) and lits:
            assert value in literals[lits[0]], f"{at}: {value!r} not in {lits[0]}"

    def walk(obj: dict[str, Any], name: str, at: str) -> None:
        fields = classes[name]
        unknown = set(obj) - set(fields)
        assert not unknown, f"{at}: unknown fields {sorted(unknown)} for {name}"
        missing = {f for f, (_, req) in fields.items() if req} - set(obj)
        assert not missing, f"{at}: missing required {sorted(missing)} for {name}"
        for key, value in obj.items():
            check(value, fields[key][0], f"{at}.{key}")

    walk(payload, cls, where)


def _hedged_request(**changes: Any) -> PositionForgeRequest:
    payload = example("btc_perp_hedged_kalshi")
    payload["probability_views"] = []
    payload.update(changes)
    return PositionForgeRequest.model_validate(payload)


def test_consultation_payloads_match_the_sibling_schemas(service: PositionForgeService) -> None:
    req = _hedged_request()
    consults = {c.id: c for c in service.plan_consultations(req)}
    tl = consults["thesislab:kalshi_btc_44500_5pm"]
    assert tl.target == "thesislab" and consults["marketgrid:pretrade"].target == "marketgrid"
    assert_matches_schema(tl.payload, "ThesisRequest", PACKAGES / "thesislab" / "src" / "thesislab" / "schemas.py")
    target = tl.payload["target"]
    assert target["observable"] == {
        "source": "binance",
        "series": "BTCUSDT",
        "transform": "level",
        "frequency": "hourly",
    }
    assert (target["comparator"], target["threshold"], target["resolution_time"]) == (
        ">",
        44499.99,
        "2026-12-18T22:00:00Z",
    )
    assert tl.payload["decision"]["market"] == {"venue": "kalshi", "market_id": "KXBTCD-26DEC1817-T44499.99"}
    sample = json.loads((PACKAGES / "thesislab" / "examples" / "requests" / "btc_threshold_kalshi.json").read_text())
    assert set(tl.payload) - {"schema_version"} <= set(sample) | {"options"}
    mg = consults["marketgrid:pretrade"].payload
    assert_matches_schema(mg, "MarketGridRequest", PACKAGES / "marketgrid" / "src" / "marketgrid" / "schemas.py")
    assert {(i["venue"], i["symbol"]) for i in mg["instruments"]} == {
        ("riverbit", "BTC"),
        ("kalshi", "KXBTCD-26DEC1817-T44499.99"),
    }
    assert mg["assets"] == ["BTC"]
    # EVENT@STRIKE and Polymarket slugs give threshold targets too; a view already given is not re-asked
    selector = _hedged_request(
        instruments=[
            {"id": "btc_perp", "venue": "riverbit_testnet", "symbol": "BTC", "allowed_sides": ["long"]},
            {"id": "k", "venue": "kalshi", "symbol": "KXBTCD-26DEC1817@44500"},
            {"id": "p", "venue": "polymarket", "symbol": "bitcoin-above-44k-on-december-19-2026"},
            {"id": "e", "venue": "1024ex_testnet", "symbol": "990160426"},
        ],
        rules={"hedges": []},
        probability_views=[{"instrument_id": "e", "probability": 0.1, "source": "me", "as_of": "2026-12-18T09:00:00Z"}],
        horizon={"horizon_end": "2026-12-20T00:00:00Z"},
    )
    by_id = {c.id: c.payload for c in service.plan_consultations(selector)}
    assert "decision" not in by_id["thesislab:k"] and by_id["thesislab:k"]["target"]["threshold"] == 44500
    poly = by_id["thesislab:p"]
    assert poly["target"]["resolution_time"] == "2026-12-19T17:00:00Z" and poly["target"]["threshold"] == 44000
    assert "thesislab:e" not in by_id
    for payload in (by_id["thesislab:k"], poly):
        assert_matches_schema(payload, "ThesisRequest", PACKAGES / "thesislab" / "src" / "thesislab" / "schemas.py")


def _thesislab_answer() -> dict[str, Any]:
    out: dict[str, Any] = json.loads(
        (PACKAGES / "thesislab" / "examples" / "outputs" / "btc_threshold_kalshi.json").read_text(encoding="utf-8")
    )
    return out


def _marketgrid_answer(flag: bool) -> dict[str, Any]:
    out: dict[str, Any] = json.loads(
        (PACKAGES / "marketgrid" / "examples" / "outputs" / "01_btc_stage_demo.json").read_text(encoding="utf-8")
    )
    if flag:
        out["flags"].append(
            {
                "id": "flag-test",
                "kind": "stale",
                "severity": "warning",
                "subject_ids": ["obs:event:kalshi:KXBTCD-26DEC1817-T44499.99:yes_ask"],
                "message": "event:kalshi:KXBTCD-26DEC1817-T44499.99: yes_ask older than tolerance (412s > 300s)",
            }
        )
    return out


def test_apply_consultations_uses_the_conservative_bound_and_flags_the_review(service: PositionForgeService) -> None:
    req = _hedged_request()
    results = [
        ConsultResult(
            id="thesislab:kalshi_btc_44500_5pm",
            target="thesislab",
            ok=True,
            status="complete",
            payload=_thesislab_answer(),
        ),
        ConsultResult(
            id="marketgrid:pretrade", target="marketgrid", ok=True, status="partial", payload=_marketgrid_answer(True)
        ),
    ]
    updated, lines = service.apply_consultations(req, results)
    (view,) = updated.probability_views
    # hedge leg of a long BTC perp: the thesis is the YES side of 'above 44,499.99', so the LOWER bound
    assert view.probability == pytest.approx(0.4892)
    assert view.source == "ThesisLab forecast tl-ce495268dd7e34c87b28"
    assert lines[0].startswith("Asked ThesisLab about KXBTCD-26DEC1817-T44499.99: 0.4892-0.5773 (90% range)")
    (check,) = updated.pretrade_checks
    assert check.severity == "warning" and check.instrument_ids == ["kalshi_btc_44500_5pm"]
    assert check.message.startswith("stale feed: kalshi_btc_44500_5pm")
    assert any(line.startswith("MarketGrid flagged 1 issue") for line in lines)
    assert service.apply_consultations(updated, results)[0] == updated  # idempotent
    assert not any(c.target == "marketgrid" for c in service.plan_consultations(updated))  # already checked

    _, plan = plan_only(service, updated.model_dump(mode="json"))
    summary = service.chat_summary(plan)
    approve = next(s for s in summary.next_steps if s.action == "execute")
    assert approve.label == "Review: MarketGrid flagged stale feed"
    assert summary.caveats[0].startswith("MarketGrid: stale feed")
    assert "ThesisLab forecast tl-ce495268dd7e34c87b28" in summary.credits
    assert "MarketGrid pre-trade check" in summary.credits

    clean, clean_lines = service.apply_consultations(
        req,
        [
            ConsultResult(
                id="marketgrid:pretrade",
                target="marketgrid",
                ok=True,
                status="partial",
                payload=_marketgrid_answer(False),
            )
        ],
    )
    assert [c.severity for c in clean.pretrade_checks] == ["info"]
    assert any("no stale or conflicting feed" in line for line in clean_lines)


def test_failed_consultations_leave_the_request_unchanged(service: PositionForgeService) -> None:
    req = _hedged_request()
    results = [
        ConsultResult(
            id="thesislab:kalshi_btc_44500_5pm",
            target="thesislab",
            ok=False,
            status="timeout",
            error="no reply in 150 s",
        ),
        ConsultResult(
            id="marketgrid:pretrade", target="marketgrid", ok=False, status="error", error="agent unreachable"
        ),
    ]
    updated, lines = service.apply_consultations(req, results)
    assert updated == req
    assert lines[0].startswith("ThesisLab skipped for KXBTCD-26DEC1817-T44499.99 (timeout: no reply in 150 s)")
    assert "reply with a probability" in lines[0]
    assert lines[1].startswith("MarketGrid pre-trade check skipped (error: agent unreachable)")
    untouched, none_lines = service.apply_consultations(req, [])
    assert untouched == req and "was not consulted" in none_lines[0]


# ---------------------------------------------------------------------------------------------
# watches and timing
# ---------------------------------------------------------------------------------------------
def test_watch_spec_is_stable_and_its_recheck_cannot_trade(service: PositionForgeService) -> None:
    _, first = plan_only(service, example("btc_perp_hedged_kalshi"))
    _, second = plan_only(service, example("btc_perp_hedged_kalshi"))
    a, b = service.watch_spec(first), service.watch_spec(second)
    assert a is not None and b is not None
    assert [(c.id, c.comparator, c.threshold) for c in a.conditions] == [
        (c.id, c.comparator, c.threshold) for c in b.conditions
    ]
    ids = [c.id for c in a.conditions]
    assert ids == ["stop-btc_perp", "drawdown-p95", "hedge-btc_perp-kalshi_btc_44500_5pm"]
    stop = a.conditions[0]
    assert stop.comparator == "<=" and stop.current is not None and stop.current > stop.threshold  # not fired yet
    assert 120 <= a.period_seconds <= 300
    recheck = a.recheck_request
    assert recheck["execution"]["submit"] is False and recheck["execution"]["approved_plan"] is None
    assert {fp["instrument_id"] for fp in recheck["fixed_positions"]} == {"btc_perp", "kalshi_btc_44500_5pm"}
    again = service.run(service.parse_request({**recheck, "as_of": PARSED_AT}))
    assert not again.fills and again.ledger is None and ledgers(service) == []
    spec = service.watch_spec(again)
    assert spec is not None and [c.id for c in spec.conditions] == ids


def test_estimate_seconds_tracks_the_live_audit_timings(tmp_path: Path) -> None:
    live = PositionForgeService(make_settings(tmp_path, inference_mode=InferenceMode.LIVE), audit=False)
    replay = PositionForgeService(make_settings(tmp_path), audit=False)
    req = PositionForgeRequest.model_validate(example("btc_perp_hedged_kalshi"))
    assert 25 <= live.estimate_seconds(req) <= 45
    assert 5 <= replay.estimate_seconds(req) < live.estimate_seconds(req)
    perp_only = PositionForgeRequest.model_validate(example("testnet_order"))
    assert live.estimate_seconds(perp_only) < live.estimate_seconds(req)


def test_chat_view_timestamps_are_utc() -> None:
    draft = {
        "instruments": [{"id": "k", "venue": "kalshi", "symbol": "KXBTCD-26DEC1817-T44499.99"}],
        chat.EVENT_PROBABILITY_KEY: "0.4",
    }
    out, missing = chat.split_draft_extras(draft, datetime.fromisoformat("2026-12-18T15:00:00+00:00"))
    assert out["probability_views"][0]["probability"] == pytest.approx(0.4) and missing == []


def test_chat_summary_includes_references_and_chat_eta_omits_narrative(
    service: PositionForgeService, tmp_path: Path
) -> None:
    live = PositionForgeService(make_settings(tmp_path, inference_mode=InferenceMode.LIVE), audit=False)
    req_obj = PositionForgeRequest.model_validate(example("btc_perp_hedged_kalshi"))
    assert live.estimate_chat_seconds(req_obj) < live.estimate_seconds(req_obj)
    _req, plan = plan_only(service, example("btc_perp_hedged_kalshi"))
    summary = service.chat_summary(plan)
    assert summary.references
    assert any("Riverbit testnet BTC" in ref for ref in summary.references)
    assert any("Kalshi KXBTCD-26DEC1817-T44499.99" in ref for ref in summary.references)
