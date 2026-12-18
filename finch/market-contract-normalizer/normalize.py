#!/usr/bin/env python3
"""Market Contract Normalizer: fetch, extract and verify prediction-market settlement terms.

Standard library only (Python 3.10+). No API keys. Public read-only endpoints:
  Kalshi      https://api.elections.kalshi.com/trade-api/v2
  Polymarket  https://gamma-api.polymarket.com

Commands
  fetch    TARGET                       -> contract JSON (rules text + structured fields)
  baseline TARGET | --contract FILE     -> deterministic extraction (no model), with verbatim quotes
  compare  LEFT.json RIGHT.json          -> contrast two single-contract baselines and verify their quotes
  verify   --contract FILE --extraction FILE
                                        -> checks every quote occurs verbatim in the rules and that
                                           strike / time agree with the venue's structured fields

TARGET is a Kalshi URL or ticker (series KXBTCD, event KXBTCD-26DEC1817, market
KXBTCD-26DEC1817-T44999.99) or a Polymarket URL / slug (polymarket:<slug>).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from typing import Any

KALSHI = "https://api.elections.kalshi.com/trade-api/v2"
GAMMA = "https://gamma-api.polymarket.com"
USER_AGENT = "market-contract-normalizer/1.0"
FIELDS = ("settlement_source", "settlement_time", "averaging_window", "strike", "outcome_condition")

# ------------------------------------------------------------------------------------------------
# targets
# ------------------------------------------------------------------------------------------------
_KALSHI_TICKER = re.compile(r"^[A-Z][A-Z0-9]{2,}(-[0-9]{2}[A-Z]{3}[0-9]{2,6}[A-Z0-9]*)?(-[A-Z]?[0-9][0-9.]*)?$")


def parse_target(raw: str) -> tuple[str, str]:
    """Return (venue, id). Venue is 'kalshi' or 'polymarket'."""
    raw = raw.strip()
    if raw.lower().startswith("polymarket:"):
        return "polymarket", raw.split(":", 1)[1]
    if raw.lower().startswith(("http://", "https://")):
        url = urllib.parse.urlparse(raw)
        host = (url.hostname or "").lower()
        parts = [p for p in url.path.split("/") if p]
        if host.endswith("kalshi.com") and len(parts) >= 2 and parts[0] == "markets":
            tickers = [p.upper() for p in parts[1:] if re.search(r"-\d{2}[a-z]{3}\d", p, re.I)]
            return "kalshi", (tickers[-1] if tickers else parts[1].upper())
        if host.endswith("polymarket.com") and len(parts) >= 2 and parts[0] in ("event", "market"):
            return "polymarket", parts[-1]
        raise SystemExit(f"unsupported URL: {raw}")
    if _KALSHI_TICKER.match(raw.upper()):
        return "kalshi", raw.upper()
    return "polymarket", raw


def _get(url: str) -> Any:
    if not url.startswith((KALSHI, GAMMA)):
        raise SystemExit(f"refusing to fetch an unexpected URL: {url}")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})  # noqa: S310
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:  # noqa: S310 (fixed https hosts)
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"{url} -> HTTP {exc.code}") from None
    except urllib.error.URLError as exc:
        raise SystemExit(f"{url} -> {exc.reason}") from None


# ------------------------------------------------------------------------------------------------
# fetch
# ------------------------------------------------------------------------------------------------
def _kalshi_contract(m: dict[str, Any], event: dict[str, Any]) -> dict[str, Any]:
    rules = "\n\n".join(p for p in (m.get("rules_primary"), m.get("rules_secondary")) if p)
    return {
        "venue": "kalshi",
        "id": m.get("ticker"),
        "title": " — ".join(p for p in (m.get("title"), m.get("yes_sub_title") or m.get("subtitle")) if p),
        "url": f"https://kalshi.com/markets/{str(m.get('ticker', '')).split('-')[0].lower()}",
        "rules_text": rules,
        "structured": {
            "strike_type": m.get("strike_type"),
            "floor_strike": m.get("floor_strike"),
            "cap_strike": m.get("cap_strike"),
            "close_time": m.get("close_time"),
            "expected_expiration_time": m.get("expected_expiration_time"),
            "can_close_early": m.get("can_close_early"),
            "event_ticker": m.get("event_ticker"),
            "settlement_sources": event.get("settlement_sources") or [],
        },
    }


def _polymarket_contract(m: dict[str, Any], ev: dict[str, Any]) -> dict[str, Any]:
    return {
        "venue": "polymarket",
        "id": m.get("slug"),
        "title": m.get("question") or ev.get("title"),
        "url": f"https://polymarket.com/event/{ev.get('slug') or m.get('slug')}",
        "rules_text": m.get("description") or ev.get("description") or "",
        "structured": {
            "end_date": m.get("endDate") or ev.get("endDate"),
            "resolution_source": m.get("resolutionSource") or ev.get("resolutionSource") or None,
            "group_item_title": m.get("groupItemTitle"),
            "event_slug": ev.get("slug"),
        },
    }


def fetch(target: str) -> list[dict[str, Any]]:
    venue, ident = parse_target(target)
    if venue == "kalshi":
        parts = ident.split("-")
        if len(parts) >= 3:
            m = _get(f"{KALSHI}/markets/{ident}").get("market") or {}
            ev = _get(f"{KALSHI}/events/{m['event_ticker']}").get("event", {}) if m.get("event_ticker") else {}
            return [_kalshi_contract(m, ev)]
        if len(parts) == 2:
            data = _get(f"{KALSHI}/events/{ident}")
            return [_kalshi_contract(m, data.get("event", {})) for m in data.get("markets", [])]
        data = _get(f"{KALSHI}/markets?series_ticker={ident}&status=open&limit=200")
        markets = data.get("markets", [])
        if not markets:
            raise SystemExit(f"no open markets in series {ident}")
        first_event = min(markets, key=lambda m: m.get("close_time") or "")["event_ticker"]
        ev = _get(f"{KALSHI}/events/{first_event}")
        return [_kalshi_contract(m, ev.get("event", {})) for m in ev.get("markets", [])]
    markets = _get(f"{GAMMA}/markets?slug={urllib.parse.quote(ident)}")
    if markets:
        m = markets[0]
        events = m.get("events") or []
        return [_polymarket_contract(m, events[0] if events else {})]
    events = _get(f"{GAMMA}/events?slug={urllib.parse.quote(ident)}")
    if not events:
        raise SystemExit(f"no Polymarket market or event with slug {ident}")
    ev = events[0]
    return [_polymarket_contract(m, ev) for m in ev.get("markets", [])]


# ------------------------------------------------------------------------------------------------
# text helpers
# ------------------------------------------------------------------------------------------------
_QUOTE_MAP = str.maketrans(
    {"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-", "\u00a0": " "}
)


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).translate(_QUOTE_MAP).lower()
    return re.sub(r"\s+", " ", text).strip()


def quote_in_source(quote: str, source: str, min_chars: int = 12) -> bool:
    """True when the quote occurs verbatim (after whitespace/quote normalisation); '...' marks a gap."""
    q = normalize_text(quote).strip(" \"'")
    if len(q) < min_chars:
        return False
    src = normalize_text(source)
    pos = 0
    for seg in (s.strip(" .\"'") for s in re.split(r"\.\.\.|…", q)):
        if len(seg) < 4:
            continue
        idx = src.find(seg, pos)
        if idx < 0:
            return False
        pos = idx + len(seg)
    return pos > 0


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


_NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "five": 5, "ten": 10, "fifteen": 15, "twenty": 20, "thirty": 30,
    "sixty": 60, "ninety": 90,
}  # fmt: skip
_UNIT_SECONDS = {"second": 1, "minute": 60, "hour": 3600}


def _as_float(value: Any) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


# ------------------------------------------------------------------------------------------------
# baseline extraction (deterministic)
# ------------------------------------------------------------------------------------------------
def baseline(contract: dict[str, Any]) -> dict[str, Any]:
    rules = contract.get("rules_text") or ""
    s = contract.get("structured") or {}
    sentences = _sentences(rules)
    quotes: list[dict[str, str]] = []
    ambiguities: list[str] = []

    def quote(field: str, pattern: str) -> str | None:
        for sent in sentences:
            if re.search(pattern, sent, re.I):
                quotes.append({"field": field, "text": sent})
                return sent
        return None

    floor, cap = _as_float(s.get("floor_strike")), _as_float(s.get("cap_strike"))
    strike_type = (s.get("strike_type") or "").lower()
    comparison = {"greater": "above", "greater_or_equal": "above", "less": "below", "less_or_equal": "below",
                  "between": "between"}.get(strike_type)  # fmt: skip
    strike = floor if floor is not None else cap
    if strike is None:
        m = re.search(
            r"\b(?:above|below|over|under|at least|greater than|less than)\s+\$?([\d,]+(?:\.\d+)?)", rules, re.I
        )
        strike = _as_float(m.group(1).replace(",", "")) if m else None
    if strike is None and re.search(r"higher than the price specified in the title", rules, re.I):
        stated = re.search(r"\babove\s+\$([\d,]+(?:\.\d+)?)", contract.get("title") or "", re.I)
        group = _as_float(str(s.get("group_item_title")).replace(",", ""))
        if stated and group is not None and group == _as_float(stated.group(1).replace(",", "")):
            strike, comparison = group, "above"
    if comparison is None:
        if re.search(r"\b(above|greater than|over|at least)\b", rules, re.I):
            comparison = "above"
        elif re.search(r"\b(below|less than|under)\b", rules, re.I):
            comparison = "below"
        elif re.search(r"\bup or down\b", rules, re.I):
            comparison = "up_or_down"
        else:
            comparison = "event"
    if strike is not None:
        strike_txt = f"{strike:,.2f}".rstrip("0").rstrip(".")
        plain = strike_txt.replace(",", "")
        if not (quote("strike", re.escape(strike_txt)) or quote("strike", re.escape(plain))):
            ambiguities.append(f"strike {strike_txt} comes from structured fields; not found verbatim in the rules")
    outcome = quote("outcome_condition", r"resolves? to\s+\"?yes|will resolve to\s+\"?yes|then the market resolves")

    sources = [x.get("name") for x in s.get("settlement_sources") or [] if isinstance(x, dict) and x.get("name")]
    source = (sources[0] if sources else None) or s.get("resolution_source")
    if source:
        token = re.escape(str(source).split()[0])
        if token is None or not quote("settlement_source", token):
            ambiguities.append(f"settlement source '{source}' is from structured fields; not named verbatim in rules")
    elif quote("settlement_source", r"\b(according to|as reported by|source|index|benchmark)\b"):
        source = None
        ambiguities.append("rules mention a source but the deterministic baseline cannot name it reliably")
    else:
        ambiguities.append("no settlement source stated")

    window = None
    m = re.search(r"(?:average|mean|twap)[^.]{0,80}?\b(\d+|" + "|".join(_NUMBER_WORDS) + r")\s+(second|minute|hour)s?",
                  rules, re.I)  # fmt: skip
    if m:
        n = int(m.group(1)) if m.group(1).isdigit() else _NUMBER_WORDS[m.group(1).lower()]
        window = n * _UNIT_SECONDS[m.group(2).lower()]
        quote("averaging_window", re.escape(m.group(0)[:40]))
    time_iso = s.get("close_time") or s.get("end_date")
    time_text = None
    times = list(
        re.finditer(
            r"\b\d{1,2}(?::\d{2})?\s*(?:AM|PM)(?:\s*(?:E[SD]?T|ET|UTC|PT))?\b"
            r"(?:\s+on\s+[A-Z][a-z]{2,8}\.?\s+\d{1,2},?\s+\d{4})?",
            rules,
            re.I,
        )
    )
    if times:
        tm = max(times, key=lambda x: len(x.group(0)))  # prefer "5 PM EST on Dec 18, 2026" over "5 PM EST"
        time_text = tm.group(0).strip()
        quote("settlement_time", re.escape(time_text))
    elif tm24 := re.search(r"\b\d{1,2}:\d{2} in the (?:ET|UTC) timezone(?: \(noon\))?", rules, re.I):
        time_text = tm24.group(0)
        quote("settlement_time", re.escape(time_text))
    if s.get("can_close_early"):
        ambiguities.append("venue flags that the market can close early")
    if not time_iso:
        ambiguities.append("no settlement time in structured fields")
    return {
        "method": "deterministic baseline",
        "venue": contract.get("venue"),
        "id": contract.get("id"),
        "comparison": comparison,
        "strike": strike,
        "strike_upper": cap if strike_type == "between" else None,
        "outcome_condition": outcome,
        "settlement_source": source,
        "settlement_time_text": time_text,
        "settlement_time_iso": time_iso,
        "averaging_window_seconds": window,
        "quotes": quotes,
        "ambiguities": ambiguities,
    }


# ------------------------------------------------------------------------------------------------
# verify
# ------------------------------------------------------------------------------------------------
def verify(contract: dict[str, Any], extraction: dict[str, Any]) -> dict[str, Any]:
    rules = contract.get("rules_text") or ""
    s = contract.get("structured") or {}
    problems: list[str] = []
    checked = 0
    for q in extraction.get("quotes") or []:
        checked += 1
        if q.get("field") not in FIELDS:
            problems.append(f"quote has unknown field {q.get('field')!r}")
        if not quote_in_source(str(q.get("text", "")), rules):
            problems.append(f"quote for {q.get('field')} is not verbatim in the rules: {str(q.get('text'))[:80]!r}")
    floor, cap = _as_float(s.get("floor_strike")), _as_float(s.get("cap_strike"))
    strike = _as_float(extraction.get("strike"))
    if strike is not None and floor is not None and cap is None and abs(strike - floor) > 1e-6:
        problems.append(f"strike {strike} disagrees with the venue's floor_strike {floor}")
    venue_time = s.get("close_time") or s.get("end_date")
    claimed = extraction.get("settlement_time_iso")
    if claimed and venue_time:
        try:
            a = datetime.fromisoformat(str(claimed).replace("Z", "+00:00"))
            b = datetime.fromisoformat(str(venue_time).replace("Z", "+00:00"))
            if a.tzinfo is None or b.tzinfo is None:
                raise ValueError("missing time zone")
            if abs((a - b).total_seconds()) > 3600:
                problems.append(f"settlement_time_iso {claimed} is more than 1 h from the venue time {venue_time}")
        except ValueError:
            problems.append(f"settlement_time_iso {claimed!r} is not ISO-8601")
    if not checked:
        problems.append("no supporting quotes supplied")
    if not extraction.get("outcome_condition"):
        problems.append("missing outcome_condition")
    return {"ok": not problems, "quotes_checked": checked, "problems": problems}


def compare(left: dict[str, Any], right: dict[str, Any]) -> dict[str, Any]:
    """Compare recorded terms, never infer hedge equivalence from a lexical match."""
    terms = [baseline(left), baseline(right)]
    checks = [verify(contract, item) for contract, item in zip((left, right), terms, strict=True)]
    differences, unknown = {}, []
    for key in (
        "settlement_source",
        "settlement_time_iso",
        "averaging_window_seconds",
        "comparison",
        "strike",
        "strike_upper",
    ):
        if key == "strike_upper" and all(t["comparison"] != "between" for t in terms):
            continue
        a, b = (t.get(key) for t in terms)
        if a is None or b is None:
            unknown.append(key)
            continue
        if key == "settlement_time_iso":
            try:
                times = [datetime.fromisoformat(str(x).replace("Z", "+00:00")) for x in (a, b)]
                if any(t.tzinfo is None for t in times):
                    unknown.append(key)
                    continue
                if times[0] == times[1]:
                    continue
            except ValueError:
                unknown.append(key)
                continue
        if a != b:
            differences[key] = {"left": a, "right": b}
    valid = all(check["ok"] for check in checks)
    return {
        "verdict": "verification_failed" if not valid else "differences_found" if differences else "needs_review",
        "differences": differences,
        "unknown_fields": unknown,
        "checks": checks,
        "terms": terms,
    }


# ------------------------------------------------------------------------------------------------
# cli
# ------------------------------------------------------------------------------------------------
def _load(path: str) -> Any:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_fetch = sub.add_parser("fetch")
    p_fetch.add_argument("target")
    p_base = sub.add_parser("baseline")
    p_base.add_argument("target", nargs="?")
    p_base.add_argument("--contract")
    p_compare = sub.add_parser("compare")
    p_compare.add_argument("left")
    p_compare.add_argument("right")
    p_ver = sub.add_parser("verify")
    p_ver.add_argument("--contract", required=True)
    p_ver.add_argument("--extraction", required=True)
    args = ap.parse_args(argv)

    if args.cmd == "fetch":
        out: Any = fetch(args.target)
    elif args.cmd == "compare":
        pair = []
        for path in (args.left, args.right):
            item = _load(path)
            if isinstance(item, list) and len(item) == 1:
                item = item[0]
            if not isinstance(item, dict) or not item.get("rules_text"):
                ap.error("compare requires one contract with rules_text per file. Select a market from each event.")
            pair.append(item)
        out = compare(pair[0], pair[1])
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 1 if out["verdict"] == "verification_failed" else 0
    elif args.cmd == "baseline":
        if args.contract:
            loaded = _load(args.contract)
            contracts = loaded if isinstance(loaded, list) else [loaded]
        elif args.target:
            contracts = fetch(args.target)
        else:
            ap.error("baseline needs TARGET or --contract")
        out = [baseline(c) for c in contracts]
    else:
        loaded = _load(args.contract)
        contract = loaded[0] if isinstance(loaded, list) else loaded
        extraction = _load(args.extraction)
        extraction = extraction[0] if isinstance(extraction, list) else extraction
        out = verify(contract, extraction)
        print(json.dumps(out, indent=2))
        return 0 if out["ok"] else 1
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
