"""Checks that keep model text honest.

- :func:`quote_in_source` verifies that an extracted passage really occurs in the source text.
- :func:`ungrounded_numbers` lists numbers in model prose that match no computed fact, so a
  narrative cannot slip in an invented price, probability or P&L figure.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections.abc import Iterable

_QUOTE_MAP = str.maketrans(
    {
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2013": "-",
        "\u2014": "-",
        "\u2212": "-",
        "\u00a0": " ",
    }
)


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).translate(_QUOTE_MAP).lower()
    text = re.sub(r"[\u200b-\u200d\ufeff]", "", text)
    text = re.sub(r"-\s*\n\s*", "", text)  # de-hyphenate line breaks from PDFs
    return re.sub(r"\s+", " ", text).strip()


def quote_in_source(quote: str, source_text: str, *, min_chars: int = 12) -> bool:
    """True when ``quote`` (normalised) occurs verbatim in ``source_text`` (normalised).

    An ellipsis in the quote is treated as a gap: every segment must occur, in order.
    """
    q = normalize_text(quote).strip(" \"'")
    if len(q) < min_chars:
        return False
    src = normalize_text(source_text)
    segments = [s.strip(" .\"'") for s in re.split(r"\.\.\.|…", q) if s.strip(" .\"'")]
    if not segments:
        return False
    pos = 0
    for seg in segments:
        if len(seg) < 4:
            continue
        idx = src.find(seg, pos)
        if idx < 0:
            return False
        pos = idx + len(seg)
    return True


_DATE_PATTERNS = [
    re.compile(r"\b\d{4}-\d{2}-\d{2}(?:[t ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:z|[+-]\d{2}:?\d{2})?)?\b", re.I),
    re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?(?:z\b|\s*(?:am|pm|utc|et|est|edt|pt|pst|pdt|gmt)\b)?", re.I),
    re.compile(r"\b\d{1,2}\s?(?:am|pm)\b", re.I),
    re.compile(
        r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+\d{1,2}(?:st|nd|rd|th)?"
        r"(?:,?\s+\d{4})?\b",
        re.I,
    ),
    re.compile(r"\b\d{1,2}\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?(?:\s+\d{4})?\b", re.I),
    re.compile(r"\bq[1-4]\s*\d{4}\b", re.I),
]
_NUMBER_RE = re.compile(
    r"(?<![A-Za-z_])(?P<sign>[-+])?\$?(?P<num>(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:e[+-]?\d+)?)"
    r"(?P<suffix>\s?(?:%|bps|bp|k|m|bn|b|x)\b|%)?",
    re.I,
)
# Identifiers such as BTCUSDT-PERP, KXBTC-26DEC31-T120000, H1, arXiv 2401.01234 are not numbers.
_IDENT_RE = re.compile(
    r"\b[A-Za-z]+[A-Za-z0-9]*[-_.:/][A-Za-z0-9_.:/-]*\d[A-Za-z0-9_.:/-]*\b|\b[A-Za-z]+\d+[A-Za-z0-9]*\b"
)


def find_numbers(text: str) -> list[tuple[str, float, str]]:
    """Return (literal, value, suffix) for each number in ``text``, ignoring dates and ids."""
    cleaned = text
    for pattern in [*_DATE_PATTERNS, _IDENT_RE]:
        cleaned = pattern.sub(" ", cleaned)
    out: list[tuple[str, float, str]] = []
    for m in _NUMBER_RE.finditer(cleaned):
        raw = m.group("num").replace(",", "")
        try:
            value = float(raw)
        except ValueError:
            continue
        if m.group("sign") == "-":
            value = -value
        suffix = (m.group("suffix") or "").strip().lower()
        out.append((m.group(0).strip(), value, suffix))
    return out


def _decimals(literal: str) -> int:
    # A displayed 2.5e-05 rounds to six decimal places, not one.
    mantissa, _, exponent = literal.lower().partition("e")
    digits = re.sub(r"[^0-9.]", "", mantissa)
    decimals = len(digits.partition(".")[2])
    if exponent:
        power = re.match(r"[+-]?\d+", exponent)
        if power:
            decimals -= int(max(-324, min(308, float(power[0]))))
    return max(0, decimals)


def _candidates(value: float, suffix: str) -> list[float]:
    scale = {"k": 1e3, "m": 1e6, "bn": 1e9, "b": 1e9}.get(suffix, 1.0)
    base = value * scale
    if suffix == "%":
        return [base, base / 100.0]
    if suffix in {"bps", "bp"}:
        return [base, base / 10_000.0, base / 100.0]
    return [base, base / 100.0, base * 100.0]


def ungrounded_numbers(
    text: str,
    facts: Iterable[float],
    *,
    rel_tol: float = 0.006,
    small_int_limit: int = 12,
    allow_years: bool = True,
) -> list[str]:
    """Numbers in ``text`` that do not match any value in ``facts``.

    Matching is tolerant of formatting: percentages vs fractions, thousands separators,
    k/m/bn suffixes, and rounding to the number of decimals written.
    """
    fact_list = [float(f) for f in facts if f is not None and math.isfinite(float(f))]
    problems: list[str] = []
    for literal, value, suffix in find_numbers(text):
        if not math.isfinite(value):
            problems.append(literal)
            continue
        magnitude = abs(value)
        if not suffix and value.is_integer() and magnitude <= small_int_limit:
            continue
        if allow_years and not suffix and value.is_integer() and 1990 <= value <= 2100 and "$" not in literal:
            continue
        decimals = _decimals(literal)
        grounded = False
        for cand in _candidates(value, suffix):
            for fact in fact_list:
                for f in (fact, abs(fact)):
                    tol = max(abs(f) * rel_tol, 0.5 * 10 ** (-decimals) * (abs(cand) / max(abs(value), 1e-12)))
                    if math.isclose(cand, f, abs_tol=tol + 1e-12) or math.isclose(abs(cand), f, abs_tol=tol + 1e-12):
                        grounded = True
                        break
                if grounded:
                    break
            if grounded:
                break
        if not grounded:
            problems.append(literal)
    return problems
