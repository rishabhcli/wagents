"""Small, pure statistics shared by the products: returns, realised volatility, beta and correlation.

Conventions: closes are positive floats; annualisation factors are periods per year (252 trading
days for equities, 365 for 24/7 crypto daily bars, 8760 for hourly bars).
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from itertools import pairwise

TRADING_DAYS = 252.0
CALENDAR_DAYS = 365.0


def log_returns(closes: Sequence[float]) -> list[float]:
    return [math.log(b / a) for a, b in pairwise(closes) if a > 0 and b > 0]


def realized_vol(closes: Sequence[float], periods_per_year: float) -> float | None:
    """Annualised sample standard deviation of log returns; needs at least three closes."""
    rets = log_returns(closes)
    if len(rets) < 2:
        return None
    return statistics.stdev(rets) * math.sqrt(periods_per_year)


def aligned_returns(a: Mapping[date, float], b: Mapping[date, float]) -> tuple[list[date], list[float], list[float]]:
    """Log returns of two daily close series over the dates both have, from one common date to the next.

    A 24/7 asset (crypto) aligned with an equity therefore earns its weekend move on Monday, as the
    equity does.
    """
    common = sorted(set(a) & set(b))
    days: list[date] = []
    ra: list[float] = []
    rb: list[float] = []
    for d0, d1 in pairwise(common):
        if a[d0] > 0 and a[d1] > 0 and b[d0] > 0 and b[d1] > 0:
            days.append(d1)
            ra.append(math.log(a[d1] / a[d0]))
            rb.append(math.log(b[d1] / b[d0]))
    return days, ra, rb


@dataclass(frozen=True)
class BetaCorrelation:
    beta: float | None  # cov(asset, benchmark) / var(benchmark)
    correlation: float | None
    n: int  # number of paired returns


def beta_correlation(asset: Sequence[float], benchmark: Sequence[float]) -> BetaCorrelation:
    n = min(len(asset), len(benchmark))
    if n < 3:
        return BetaCorrelation(None, None, n)
    x, y = list(benchmark[:n]), list(asset[:n])
    mx, my = sum(x) / n, sum(y) / n
    cov = sum((xi - mx) * (yi - my) for xi, yi in zip(x, y, strict=True)) / (n - 1)
    vx = sum((xi - mx) ** 2 for xi in x) / (n - 1)
    vy = sum((yi - my) ** 2 for yi in y) / (n - 1)
    beta = cov / vx if vx > 0 else None
    corr = cov / math.sqrt(vx * vy) if vx > 0 and vy > 0 else None
    return BetaCorrelation(beta, corr, n)


def percentile_rank(value: float, history: Sequence[float]) -> float | None:
    """Share of ``history`` at or below ``value`` (0..1)."""
    clean = [h for h in history if math.isfinite(h)]
    if not clean:
        return None
    return sum(1 for h in clean if h <= value) / len(clean)
