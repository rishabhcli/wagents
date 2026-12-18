"""The standalone Finch skill (finch/market-contract-normalizer) works offline on a recorded Kalshi contract."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest

SKILL = Path(__file__).resolve().parents[3] / "finch" / "market-contract-normalizer"
EXAMPLE = SKILL / "examples" / "kalshi_KXBTCD-26DEC1817-T44999.99.contract.json"


@pytest.fixture(scope="module")
def normalizer() -> ModuleType:
    spec = importlib.util.spec_from_file_location("finch_normalize", SKILL / "normalize.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_targets_parse(normalizer: ModuleType) -> None:
    assert normalizer.parse_target("KXBTCD-26DEC1817-T44999.99") == ("kalshi", "KXBTCD-26DEC1817-T44999.99")
    assert normalizer.parse_target("https://kalshi.com/markets/kxbtcd/bitcoin-price/kxbtcd-26dec1817") == (
        "kalshi",
        "KXBTCD-26DEC1817",
    )
    assert normalizer.parse_target("https://polymarket.com/event/bitcoin-above-on-december-18-2026") == (
        "polymarket",
        "bitcoin-above-on-december-18-2026",
    )


def test_baseline_extracts_brti_terms_and_verifies(normalizer: ModuleType) -> None:
    contract = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    out = normalizer.baseline(contract)
    assert out["comparison"] == "above"
    assert out["strike"] == pytest.approx(44999.99)
    assert out["averaging_window_seconds"] == 60
    assert out["settlement_source"] == "CF Benchmarks"
    assert out["settlement_time_iso"] == "2026-12-18T22:00:00Z"
    assert out["settlement_time_text"] == "5 PM EST on Dec 18, 2026"
    report = normalizer.verify(contract, out)
    assert report["ok"], report


def test_verify_rejects_paraphrase_and_wrong_strike(normalizer: ModuleType) -> None:
    contract = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    bad = normalizer.baseline(contract)
    bad["strike"] = 45000.0
    bad["quotes"] = [{"field": "outcome_condition", "text": "Bitcoin closes above forty-five thousand dollars today"}]
    report = normalizer.verify(contract, bad)
    assert not report["ok"]
    assert any("not verbatim" in p for p in report["problems"])
    assert any("floor_strike" in p for p in report["problems"])


def test_compare_highlights_rule_differences_without_asserting_equivalence(normalizer: ModuleType) -> None:
    left = json.loads(EXAMPLE.read_text())
    right = json.loads((SKILL / "examples/polymarket_BTC_44k.contract.json").read_text())
    report = normalizer.compare(left, right)
    assert report["verdict"] == "differences_found"
    assert all(c["ok"] and c["quotes_checked"] > 0 for c in report["checks"])
    assert set(report["differences"]) == {"settlement_source", "settlement_time_iso", "strike"}
    assert report["differences"]["strike"]["right"] == 44000
    assert report["unknown_fields"] == ["averaging_window_seconds"]
    assert normalizer.compare(left, left)["verdict"] == "needs_review"
    assert normalizer.compare(left, {"rules_text": "No usable terms."})["verdict"] == "verification_failed"
    assert not normalizer.quote_in_source("... ... ... ...", left["rules_text"])
