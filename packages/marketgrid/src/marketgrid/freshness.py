"""Timestamp alignment, staleness and confidence scoring (deterministic and documented).

Confidence starts from how the data was obtained and is reduced for staleness, missing source
timestamps, testnet venues, synthetic fixtures and conflicts:

==========================  =====================
live                        0.95
cached (decays 10%/h)       0.85 → floor 0.40
fixture (recorded)          0.80
fixture (synthetic)         0.25
stale                       × 0.45
retrieval-time proxy        × 0.85
testnet venue               × 0.60  (as evidence about mainnet prices)
conflict with consensus     × 0.50
==========================  =====================
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time
from zoneinfo import ZoneInfo

from snowbank_core.schemas import DataStatus, Freshness
from snowbank_core.timeutil import ensure_utc

FUTURE_SKEW_TOLERANCE_S = 120.0


@dataclass(frozen=True)
class FreshnessAssessment:
    age_seconds: float | None
    freshness: Freshness
    basis: str  # "source" | "retrieval_proxy"
    future_skew_seconds: float | None


def assess(
    source_ts: datetime | None,
    retrieved_at: datetime | None,
    as_of: datetime,
    tolerance_s: float,
) -> FreshnessAssessment:
    """Age of a value at ``as_of``. Uses the source timestamp, else the retrieval time as a proxy."""
    as_of = ensure_utc(as_of)
    basis = "source" if source_ts is not None else "retrieval_proxy"
    ref = source_ts if source_ts is not None else retrieved_at
    if ref is None:
        return FreshnessAssessment(None, Freshness.UNKNOWN, basis, None)
    age = (as_of - ensure_utc(ref)).total_seconds()
    future = None
    if age < 0:
        future = -age
        age = 0.0
    if future is not None and future > FUTURE_SKEW_TOLERANCE_S and basis == "source":
        return FreshnessAssessment(age, Freshness.UNKNOWN, basis, future)
    return FreshnessAssessment(age, Freshness.STALE if age > tolerance_s else Freshness.FRESH, basis, future)


def confidence(
    status: DataStatus,
    *,
    synthetic: bool,
    freshness: Freshness,
    basis: str,
    testnet: bool,
    cache_age_s: float | None = None,
    conflict: bool = False,
) -> tuple[float, list[str]]:
    factors: list[str] = []
    if status is DataStatus.UNAVAILABLE:
        return 0.0, ["unavailable"]
    if status is DataStatus.LIVE:
        score = 0.95
        factors.append("live fetch")
    elif status is DataStatus.CACHED:
        hours = (cache_age_s or 0.0) / 3600.0
        score = max(0.40, 0.85 * (0.9**hours))
        factors.append(f"cached snapshot ({hours:.1f} h old)")
    elif synthetic:
        score = 0.25
        factors.append("synthetic fixture")
    else:
        score = 0.80
        factors.append("recorded fixture")
    if freshness is Freshness.STALE:
        score *= 0.45
        factors.append("stale")
    elif freshness is Freshness.UNKNOWN:
        score *= 0.70
        factors.append("freshness unknown")
    if basis == "retrieval_proxy":
        score *= 0.85
        factors.append("no source timestamp")
    if testnet:
        score *= 0.60
        factors.append("testnet venue")
    if conflict:
        score *= 0.50
        factors.append("conflicts with consensus")
    return round(score, 4), factors


_NEW_YORK = ZoneInfo("America/New_York")


def equity_session_open(at: datetime) -> bool:
    """True during the US equity regular session (Mon-Fri 09:30-16:00 America/New_York).

    Exchange holidays and half days are not modelled; callers say so in their assumptions.
    """
    local = ensure_utc(at).astimezone(_NEW_YORK)
    return local.weekday() < 5 and time(9, 30) <= local.time() < time(16, 0)
