"""ThesisLab's outside replay by Hunch Backtest: rule, reply parsing and the quoted note. No network.

The reply texts are verbatim answers Hunch Backtest gave a probe agent on 2026-12-18.
"""

from __future__ import annotations

import json
from typing import Any

import pytest
from snowbank_core.testing import make_settings
from thesislab import hunch
from thesislab.schemas import ThesisResponse
from thesislab.service import ThesisLabService
from tl_helpers import load_output

pytestmark = pytest.mark.unit

ETH_REPLY = """HISTORICAL REPLAY

Buy with 10% of available cash after a 1.5% rise over 4h in Ethereum. Exit after 24h.

1024EX · testnet · USD 1,000 per sample · assumed 0.1% each side

All · USD 988.39 · 22 closed trades · 40.9% wins · 3.19% max drawdown

First 80% · USD 977.37 · 19 closed trades · 36.8% wins · 3.19% max drawdown

Final 20% · USD 1011.28 · 3 closed trades · 66.7% wins · 0.30% max drawdown

Overlapping signals are skipped while holding.

Simulation only. Copy this line to Hunch Paper for a forward preview.

RULE {"market":"ETH","direction":"rise","threshold":1.5,"window":4,"hold":24,"size":10.0,"name":"Snowbank ETH move"}"""

BTC_REPLY = """HISTORICAL REPLAY

Buy with 10% of available cash after a 1% drop over 2h in Bitcoin. Exit after 6h.

1024EX · testnet · USD 1,000 per sample · assumed 0.1% each side

All · USD 979.79 · 53 closed trades · 47.2% wins · 2.66% max drawdown

First 80% · USD 984.25 · 42 closed trades · 50.0% wins · 2.66% max drawdown

Final 20% · USD 997.37 · 10 closed trades · 40.0% wins · 0.54% max drawdown

Overlapping signals are skipped while holding.

Simulation only. Copy this line to Hunch Paper for a forward preview.

RULE {"market":"BTC","direction":"drop","threshold":1.0,"window":2,"hold":6,"size":10.0,"name":"Bitcoin rebound"}"""

NVDA_REPLY = """HISTORICAL REPLAY

Watch for a rise of at least 1% in NVDA over 1 session(s). Buy NVDA with 10% of cash at the following close. Exit 5 sessions later.

Yahoo Finance · daily · USD 1,000 per sample · assumed 0.1% each side

All · USD 1196.09 · 332 closed trades · 56.6% wins · 9.22% max drawdown

First 80% · USD 1183.21 · 267 closed trades · 56.9% wins · 9.22% max drawdown

Final 20% · USD 1011.86 · 64 closed trades · 56.2% wins · 3.49% max drawdown

Profitable on average, but ordinary entries did at least as well.

Simulation only. Copy this line to Hunch Paper for a forward preview.

RULE {"kind":"move","market":"NVDA","name":"NVDA bounce test"}"""

ERROR_REPLY = "I couldn't process this request. Check the rule or try again. Send help for an example."


def _move(series: str, hours: int, value: float) -> dict[str, Any]:
    return {
        "name": f"{series} change over {hours} h",
        "value": value,
        "unit": "%",
        "provenance": {
            **load_output("btc_threshold_kalshi")["signal_families"][0]["inputs"][0]["provenance"],
            "note": "test move",
        },
    }


def response(
    *, series: str = "BTCUSDT", horizon: float = 10.87, moves: dict[int, float] | None = None
) -> ThesisResponse:
    data = json.loads(json.dumps(load_output("btc_threshold_kalshi")))
    data["target"]["observable"]["series"] = series
    data["target"]["horizon_hours"] = horizon
    data["market_context"] = [_move(series, h, v) for h, v in (moves or {}).items()]
    return ThesisResponse.model_validate(data)


# --------------------------------------------------------------------------------------------
# rule
# --------------------------------------------------------------------------------------------
def test_rule_conditions_on_the_recorded_move_and_holds_to_resolution() -> None:
    rule = hunch.build_rule(response(moves={4: -1.234, 24: 2.5}))
    assert rule is not None
    assert (rule.market, rule.direction, rule.threshold, rule.window, rule.hold) == ("BTC", "drop", 1.0, 4, 11)
    assert rule.prompt().startswith('RULE {"market":"BTC","direction":"drop","threshold":1.0,"window":4,"hold":11,')
    assert json.loads(rule.prompt()[5:])["size"] == 10.0


def test_long_horizons_use_the_24h_move_and_cap_the_hold() -> None:
    rule = hunch.build_rule(response(series="ETHUSDT", horizon=100.0, moves={4: -3.0, 24: 0.2}))
    assert rule is not None
    assert (rule.market, rule.direction, rule.threshold, rule.window, rule.hold, rule.capped) == (
        "ETH",
        "rise",
        0.5,  # a 0.2% move still triggers on the 0.5% floor
        24,
        hunch.MAX_HOLD_H,
        True,
    )


def test_no_rule_without_a_recorded_move_or_outside_btc_and_eth() -> None:
    assert hunch.build_rule(response()) is None
    assert hunch.check_prompt(response(series="SOLUSDT", moves={4: 1.0})) is None
    natgas = ThesisResponse.model_validate(load_output("energy_natgas_weather"))
    assert hunch.check_prompt(natgas) is None


# --------------------------------------------------------------------------------------------
# reply
# --------------------------------------------------------------------------------------------
def test_parse_reads_every_sample_the_source_and_the_echoed_rule() -> None:
    replay = hunch.parse_reply(ETH_REPLY)
    assert replay is not None
    assert replay.samples["All"] == hunch.Sample("All", 988.39, 22, 40.9, 3.19)
    assert replay.samples["Final 20%"].trades == 3
    assert replay.description and replay.description.startswith("Buy with 10% of available cash")
    assert replay.data_source and replay.data_source.startswith("1024EX")
    assert replay.echoed and replay.echoed["window"] == 4
    assert replay.verdict is None  # only boilerplate after the samples
    nvda = hunch.parse_reply(NVDA_REPLY)
    assert nvda is not None and nvda.verdict == "Profitable on average, but ordinary entries did at least as well."
    assert hunch.parse_reply(ERROR_REPLY) is None


def test_note_quotes_only_numbers_hunch_reported() -> None:
    resp = response(series="ETHUSDT", horizon=24.0, moves={4: 1.62})
    note = hunch.check_note(resp, "answered", ETH_REPLY, 25)
    assert note is not None
    assert note.startswith("Outside replay by Hunch Backtest (by pickerof, acquired on Crewbase): ETH rose 1.62%")
    assert "≥1.5% 4 h rise and holding 24 h" in note
    assert "All history: 22 closed trades, 40.9% wins, ending balance $988.39 from $1,000, max drawdown 3.19%." in note
    assert "Newest 20%: 3 closed trades, 66.7% wins, ending balance $1,011.28 from $1,000" in note
    assert "(small sample)" in note
    assert "Data: 1024EX testnet hourly prices" in note
    assert note.endswith("ThesisLab's probability and paper call are unchanged.")


def test_a_different_echoed_rule_is_reported_and_not_quoted() -> None:
    resp = response(series="ETHUSDT", horizon=24.0, moves={4: 1.62})
    note = hunch.check_note(resp, "answered", BTC_REPLY, 25)
    assert note is not None and "replayed a different rule" in note
    assert "47.2%" not in note and "979.79" not in note


def test_errors_and_timeouts_become_one_line_notes() -> None:
    resp = response(moves={4: -1.234})
    rejected = hunch.check_note(resp, "answered", ERROR_REPLY, 25)
    assert rejected is not None and "could not replay this rule" in rejected and "unchanged" in rejected
    assert hunch.check_note(resp, "timeout", None, 25) == (
        "Hunch Backtest did not answer within 25 s; ThesisLab's answer is unchanged."
    )
    assert "couldn't be reached (error)" in (hunch.check_note(resp, "error", None, 25) or "")
    assert hunch.check_note(response(), "answered", ETH_REPLY, 25) is None  # nothing was asked


def test_service_asks_hunch(tmp_path: Any) -> None:
    service = ThesisLabService(make_settings(tmp_path), audit=False)
    resp = response(moves={4: -1.234})
    assert service.external_agent == "hunch"
    request = None  # the hooks only read the response
    assert service.external_check_prompt(request, resp) == hunch.check_prompt(resp)  # type: ignore[arg-type]
    assert service.external_check_note(request, resp, "timeout", None, 9) == (  # type: ignore[arg-type]
        "Hunch Backtest did not answer within 9 s; ThesisLab's answer is unchanged."
    )


def test_recorded_btc_dossier_carries_the_moves_and_yields_a_rule(tmp_path: Any) -> None:
    from tl_helpers import load_request

    resp = ThesisLabService(make_settings(tmp_path), audit=False).run(load_request("btc_threshold_kalshi"))
    moves = {c.name: c for c in resp.market_context if " change over " in c.name}
    assert set(moves) == {"BTCUSDT change over 4 h", "BTCUSDT change over 24 h"}
    assert moves["BTCUSDT change over 4 h"].value == pytest.approx(-0.509, abs=1e-3)
    assert "44851.3 at 2026-12-18 06:59Z to 44622.9 at 2026-12-18 10:59Z" in (
        moves["BTCUSDT change over 4 h"].provenance.note or ""
    )
    rule = hunch.build_rule(resp)
    assert rule is not None and (rule.market, rule.direction, rule.threshold, rule.window, rule.hold) == (
        "BTC",
        "drop",
        0.5,
        4,
        11,
    )
