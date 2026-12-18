"""The question ThesisLab asks Hunch Backtest (by pickerof, acquired on Crewbase) about a finished dossier.

Hunch Backtest is an outside Fetch.ai agent that replays a trading rule on $1,000 of paper capital and
reports the full history, the first 80% and the final 20% separately (1024EX testnet hourly prices,
0.1% cost per side). After a BTC or ETH price-threshold dossier, the chat layer sends it one exact
rule: "buy after a move like the one that just happened, hold until the question resolves". The
answer is an outside base rate for what followed similar moves. It is quoted under "Asked the other
agents" and never changes ThesisLab's probability, evidence or paper call.

The rule is sent as Hunch's own ``RULE {...}`` JSON, not prose. Live probes on 2026-12-18 showed that
the JSON form is parsed exactly for BTC and ETH, while prose can be reinterpreted and stock symbols
are rejected, so only BTC and ETH dossiers are asked. Hunch echoes the rule it ran; a reply whose
echo differs from what was sent is reported as a mismatch and its numbers are not quoted.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from typing import Any

from thesislab.schemas import ThesisResponse

HUNCH_CREDIT = "Hunch Backtest (by pickerof, acquired on Crewbase)"
HUNCH_NAME = "Hunch Backtest"
# Observable series that Hunch replays on 1024EX testnet hourly prices.
_MARKETS = {
    ("binance", "BTCUSDT"): "BTC",
    ("binance", "ETHUSDT"): "ETH",
    ("hyperliquid", "BTC"): "BTC",
    ("hyperliquid", "ETH"): "ETH",
}
MAX_HOLD_H = 72  # longest hold confirmed live
SIZE_PCT = 10.0  # Hunch's default: 10% of available cash per trade
FIELDS = ("market", "direction", "threshold", "window", "hold")

_ROW = re.compile(
    r"^(All|First 80%|Final 20%)\s*·\s*USD\s*([\d,]+(?:\.\d+)?)\s*·\s*(\d+)\s*closed trades?\s*·\s*"
    r"([\d.]+)%\s*wins\s*·\s*([\d.]+)%\s*max drawdown",
    re.M,
)
_RULE = re.compile(r"^RULE\s+(\{.*\})\s*$", re.M)
_BOILERPLATE = ("simulation only", "overlapping signals", "copy this line", "historical replay")


@dataclass(frozen=True)
class HunchRule:
    market: str
    direction: str  # "drop" or "rise"
    threshold: float  # percent
    window: int  # hours
    hold: int  # hours
    move_pct: float  # the observed move the trigger is based on
    capped: bool  # hold shortened to MAX_HOLD_H

    def payload(self) -> dict[str, Any]:
        return {
            "market": self.market,
            "direction": self.direction,
            "threshold": self.threshold,
            "window": self.window,
            "hold": self.hold,
            "size": SIZE_PCT,
            "name": f"Snowbank {self.market} {self.window}h {self.direction}",
        }

    def prompt(self) -> str:
        return "RULE " + json.dumps(self.payload(), separators=(",", ":"))


@dataclass(frozen=True)
class Sample:
    label: str
    ending_usd: float
    trades: int
    win_pct: float
    max_drawdown_pct: float


@dataclass(frozen=True)
class Replay:
    description: str | None
    data_source: str | None
    samples: dict[str, Sample]
    verdict: str | None
    echoed: dict[str, Any] | None


def _change(resp: ThesisResponse, series: str, hours: int) -> float | None:
    name = f"{series} change over {hours} h"
    item = next((c for c in resp.market_context if c.name == name and c.unit == "%"), None)
    return item.value if item is not None and item.value is not None and math.isfinite(item.value) else None


def build_rule(resp: ThesisResponse) -> HunchRule | None:
    """The replay to ask for, or None when the dossier is not a BTC/ETH price threshold with a recorded move."""
    target = resp.target
    obs = target.observable
    if obs is None or target.comparator is None or target.threshold is None or resp.probability is None:
        return None
    market = _MARKETS.get((obs.source, obs.series.upper()))
    if market is None or obs.transform != "level":
        return None
    horizon = target.horizon_hours
    if not math.isfinite(horizon) or horizon <= 0:
        return None
    window = 4 if horizon <= 24 else 24
    move = _change(resp, obs.series, window)
    if move is None:
        return None
    hold = max(1, round(horizon))
    capped = hold > MAX_HOLD_H
    hold = min(hold, MAX_HOLD_H)
    # Trigger on a move at least as large as the current one, in 0.5-point steps (minimum 0.5%).
    threshold = min(max(math.floor(abs(move) * 2) / 2, 0.5), 20.0)
    return HunchRule(
        market=market,
        direction="drop" if move < 0 else "rise",
        threshold=threshold,
        window=window,
        hold=hold,
        move_pct=move,
        capped=capped,
    )


def check_prompt(resp: ThesisResponse) -> str | None:
    rule = build_rule(resp)
    return rule.prompt() if rule is not None else None


def parse_reply(text: str) -> Replay | None:
    """Hunch's replay report, or None when the reply is not one (an error or help text)."""
    samples = {
        m.group(1): Sample(
            label=m.group(1),
            ending_usd=float(m.group(2).replace(",", "")),
            trades=int(m.group(3)),
            win_pct=float(m.group(4)),
            max_drawdown_pct=float(m.group(5)),
        )
        for m in _ROW.finditer(text)
    }
    if "All" not in samples:
        return None
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    description = next(
        (ln for ln in lines if ln.lower().startswith(("buy ", "sell ", "watch ")) and "·" not in ln), None
    )
    data_source = next((ln for ln in lines if "·" in ln and "USD" in ln and "per sample" in ln), None)
    echoed: dict[str, Any] | None = None
    match = _RULE.search(text)
    if match:
        try:
            parsed = json.loads(match.group(1))
            echoed = parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            echoed = None
    after_rows = False
    verdict = None
    for ln in lines:
        if _ROW.match(ln):
            after_rows = True
            continue
        if after_rows and not ln.startswith("RULE") and not any(b in ln.lower() for b in _BOILERPLATE):
            verdict = ln
            break
    return Replay(description, data_source, samples, verdict, echoed)


def _matches(rule: HunchRule, echoed: dict[str, Any] | None) -> bool:
    if echoed is None:
        return False
    sent = rule.payload()
    for key in FIELDS:
        a, b = sent[key], echoed.get(key)
        if isinstance(a, float | int) and isinstance(b, float | int):
            if not math.isclose(float(a), float(b), abs_tol=1e-9):
                return False
        elif str(a).lower() != str(b).lower():
            return False
    return True


def _usd(value: float) -> str:
    return f"${value:,.2f}"


def _sample(s: Sample) -> str:
    # Hunch's own terms: its ending balance can include a trade still open at the end of the sample,
    # so "wins" (closed trades) and the balance are quoted side by side, not combined.
    return (
        f"{s.trades} closed trade{'s' if s.trades != 1 else ''}, {s.win_pct:.1f}% wins, "
        f"ending balance {_usd(s.ending_usd)} from $1,000, max drawdown {s.max_drawdown_pct:.2f}%"
    )


def _trigger(rule: HunchRule) -> str:
    return f"{rule.market} {'fell' if rule.direction == 'drop' else 'rose'} {abs(rule.move_pct):.2f}% over the last {rule.window} h"


def check_note(resp: ThesisResponse, status: str, text: str | None, timeout_s: float) -> str | None:
    """The line shown under "Asked the other agents", built only from numbers Hunch reported."""
    rule = build_rule(resp)
    if rule is None:
        return None
    if status == "timeout":
        return f"{HUNCH_NAME} did not answer within {timeout_s:g} s; ThesisLab's answer is unchanged."
    if status != "answered" or not text:
        return f"{HUNCH_NAME} couldn't be reached ({status}); ThesisLab's answer is unchanged."
    replay = parse_reply(text)
    if replay is None:
        first = re.sub(r"\s+", " ", text).strip()[:160]
        return f"{HUNCH_CREDIT} could not replay this rule (“{first}”); ThesisLab's answer is unchanged."
    if not _matches(rule, replay.echoed):
        return (
            f"{HUNCH_CREDIT} replayed a different rule from the one sent ({rule.prompt()}), "
            "so its numbers are not quoted; ThesisLab's answer is unchanged."
        )
    hold = f"{rule.hold} h" + (f" (capped from {round(resp.target.horizon_hours)} h)" if rule.capped else "")
    parts = [
        f"Outside replay by {HUNCH_CREDIT}: {_trigger(rule)}, so it replayed buying after every "
        f"≥{rule.threshold:g}% {rule.window} h {rule.direction} and holding {hold}, about the time to resolution.",
        f"All history: {_sample(replay.samples['All'])}.",
    ]
    final = replay.samples.get("Final 20%")
    if final is not None:
        small = " (small sample)" if final.trades < 5 else ""
        parts.append(f"Newest 20%: {_sample(final)}{small}.")
    if replay.data_source:
        venue = " ".join(p.strip() for p in replay.data_source.split("·") if "USD" not in p and "assumed" not in p)
        parts.append(f"Data: {venue} hourly prices, 0.1% cost per side.")
    if replay.verdict:
        parts.append(f"Hunch: “{replay.verdict}”")
    parts.append("Context only; ThesisLab's probability and paper call are unchanged.")
    return " ".join(parts)
