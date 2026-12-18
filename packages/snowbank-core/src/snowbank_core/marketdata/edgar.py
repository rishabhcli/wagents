"""SEC EDGAR (keyless; the SEC asks for a descriptive User-Agent and at most 10 requests a second).

* ``https://www.sec.gov/files/company_tickers.json``: ticker -> CIK map
* ``https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json``: XBRL facts (megabytes; projected
  to the concepts read here)
* ``https://data.sec.gov/submissions/CIK##########.json``: filing history (projected to recent filings)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from snowbank_core.marketdata.base import MarketRequest, ParseError, num, projection_marker, require

SOURCE = "sec_edgar"
TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
DATA = "https://data.sec.gov"
RECENT_FILINGS = 40
QUARTER_DAYS = (80, 100)
YEAR_DAYS = (350, 380)
# metric -> candidate (taxonomy, concept, unit) in order of preference
CONCEPTS: dict[str, list[tuple[str, str, str]]] = {
    "shares_outstanding": [("dei", "EntityCommonStockSharesOutstanding", "shares")],
    "revenue": [
        ("us-gaap", "Revenues", "USD"),
        ("us-gaap", "RevenueFromContractWithCustomerExcludingAssessedTax", "USD"),
        ("us-gaap", "SalesRevenueNet", "USD"),
    ],
    "net_income": [("us-gaap", "NetIncomeLoss", "USD")],
    "eps_diluted": [("us-gaap", "EarningsPerShareDiluted", "USD/shares")],
    "eps_basic": [("us-gaap", "EarningsPerShareBasic", "USD/shares")],
}
INSTANT = {"shares_outstanding"}


def cik10(cik: int | str) -> str:
    return f"{int(cik):010d}"


def company_tickers() -> MarketRequest:
    return MarketRequest(SOURCE, "company_tickers", "GET", TICKERS_URL)


def company_facts(cik: int | str) -> MarketRequest:
    return MarketRequest(
        SOURCE,
        f"companyfacts:CIK{cik10(cik)}",
        "GET",
        f"{DATA}/api/xbrl/companyfacts/CIK{cik10(cik)}.json",
        project=project_company_facts,
    )


def submissions(cik: int | str, keep: int = RECENT_FILINGS) -> MarketRequest:
    def project(data: Any) -> Any:
        return project_submissions(data, keep)

    return MarketRequest(
        SOURCE, f"submissions:CIK{cik10(cik)}", "GET", f"{DATA}/submissions/CIK{cik10(cik)}.json", project=project
    )


# -- projections ---------------------------------------------------------------------------------
def project_company_facts(data: Any) -> Any:
    if not isinstance(data, dict) or not isinstance(data.get("facts"), dict):
        return data
    facts: dict[str, dict[str, Any]] = {}
    kept: list[str] = []
    for candidates in CONCEPTS.values():
        for taxonomy, concept, _unit in candidates:
            block = (data["facts"].get(taxonomy) or {}).get(concept)
            if block is not None:
                facts.setdefault(taxonomy, {})[concept] = block
                kept.append(f"{taxonomy}:{concept}")
    return {
        "cik": data.get("cik"),
        "entityName": data.get("entityName"),
        "facts": facts,
        **projection_marker(f"concepts {kept} only; the full companyfacts document has every XBRL concept"),
    }


def project_submissions(data: Any, keep: int) -> Any:
    if not isinstance(data, dict):
        return data
    header = ("cik", "name", "tickers", "exchanges", "sic", "sicDescription", "fiscalYearEnd", "entityType")
    recent = ((data.get("filings") or {}).get("recent")) or {}
    arrays = (
        "accessionNumber",
        "filingDate",
        "reportDate",
        "acceptanceDateTime",
        "form",
        "primaryDocument",
        "primaryDocDescription",
        "items",
    )
    return {
        **{k: data.get(k) for k in header},
        "filings": {"recent": {k: list(recent.get(k) or [])[:keep] for k in arrays}},
        **projection_marker(
            f"company header and the {keep} most recent filings; older filings and other fields dropped"
        ),
    }


# -- parsers -------------------------------------------------------------------------------------
@dataclass(frozen=True)
class CompanyRef:
    cik: int
    ticker: str
    title: str


def parse_company_tickers(data: Any) -> dict[str, CompanyRef]:
    require(isinstance(data, dict), "company_tickers is not an object")
    out: dict[str, CompanyRef] = {}
    for row in data.values():
        if isinstance(row, dict) and row.get("ticker") and row.get("cik_str") is not None:
            ticker = str(row["ticker"]).upper()
            out.setdefault(ticker, CompanyRef(int(row["cik_str"]), ticker, str(row.get("title", ""))))
    return out


@dataclass(frozen=True)
class FactValue:
    metric: str
    concept: str  # taxonomy:concept
    unit: str
    value: float
    period_start: date | None
    period_end: date
    filed: date | None
    form: str | None
    fiscal_year: int | None
    fiscal_period: str | None
    accession: str | None
    raw_path: str

    @property
    def duration_days(self) -> int | None:
        return (self.period_end - self.period_start).days if self.period_start else None


@dataclass(frozen=True)
class CompanyFacts:
    cik: int | None
    name: str | None
    latest: dict[str, FactValue]  # metric (instants) or metric_quarter / metric_annual (durations)
    prior_year: dict[str, FactValue] = field(default_factory=dict)


def _d(raw: Any) -> date | None:
    try:
        return date.fromisoformat(str(raw)) if raw else None
    except ValueError:
        return None


def _newest(vals: list[FactValue]) -> FactValue:
    """Latest period; for the same period prefer the periodic report (10-Q/10-K) over proxies and other forms
    that repeat it, then the most recent filing."""
    return max(vals, key=lambda v: (v.period_end, (v.form or "").startswith("10-"), v.filed or date.min))


def parse_company_facts(data: Any, *, through: date | None = None) -> CompanyFacts:
    """Latest value per metric: instants by period end; durations split into the latest quarter (80-100 days)
    and the latest fiscal year (350-380 days); ties go to 10-Q/10-K reports, then the most recent filing."""
    if not isinstance(data, dict) or not isinstance(data.get("facts"), dict):
        raise ParseError("companyfacts has no facts object")
    latest: dict[str, FactValue] = {}
    prior_year: dict[str, FactValue] = {}
    for metric, candidates in CONCEPTS.items():
        for taxonomy, concept, unit in candidates:
            rows = (((data["facts"].get(taxonomy) or {}).get(concept) or {}).get("units") or {}).get(unit)
            if not isinstance(rows, list):
                continue
            values: list[FactValue] = []
            for i, r in enumerate(rows):
                end, v = _d(r.get("end")), num(r.get("val"))
                if through and ((_d(r.get("filed")) or date.max) > through or (end or date.max) > through):
                    continue
                if end is None or v is None:
                    continue
                fy = r.get("fy")
                values.append(
                    FactValue(
                        metric,
                        f"{taxonomy}:{concept}",
                        unit,
                        v,
                        _d(r.get("start")),
                        end,
                        _d(r.get("filed")),
                        r.get("form"),
                        int(fy) if isinstance(fy, int) else None,
                        r.get("fp"),
                        r.get("accn"),
                        f"facts.{taxonomy}.{concept}.units.{unit}[{i}].val",
                    )
                )
            if not values:
                continue

            if metric in INSTANT:
                latest.setdefault(metric, _newest(values))
                continue
            quarters = [
                f
                for f in values
                if f.duration_days is not None and QUARTER_DAYS[0] <= f.duration_days <= QUARTER_DAYS[1]
            ]
            years = [
                f for f in values if f.duration_days is not None and YEAR_DAYS[0] <= f.duration_days <= YEAR_DAYS[1]
            ]
            for period, candidates_for_period in (("quarter", quarters), ("annual", years)):
                key = f"{metric}_{period}"
                if candidates_for_period:
                    # Issuers may switch revenue concepts between reporting periods.
                    current = _newest(([latest[key]] if key in latest else []) + candidates_for_period)
                    if current is latest.get(key):
                        continue
                    latest[key] = current
                    # Prefer the issuer's own comparative column. Same concept, duration band and
                    # accession avoid comparing a revised metric to a different accounting basis.
                    prior_year.pop(key, None)
                    comparables = [
                        row
                        for row in candidates_for_period
                        if current.accession
                        and row.accession == current.accession
                        and 355 <= (current.period_end - row.period_end).days <= 375
                        and row.period_start
                        and current.period_start
                        and 355 <= (current.period_start - row.period_start).days <= 375
                    ]
                    if comparables:
                        prior_year[key] = _newest(comparables)
    cik = data.get("cik")
    return CompanyFacts(
        int(cik) if isinstance(cik, int | str) and str(cik).isdigit() else None,
        data.get("entityName"),
        latest,
        prior_year,
    )


@dataclass(frozen=True)
class Filing:
    form: str
    filing_date: date | None
    report_date: date | None
    accession: str
    primary_document: str | None
    description: str | None
    url: str | None
    position: int


@dataclass(frozen=True)
class CompanyFilings:
    cik: int | None
    name: str | None
    tickers: list[str]
    exchanges: list[str]
    sic_description: str | None
    fiscal_year_end: str | None  # MMDD
    filings: list[Filing]


def filing_url(cik: int, accession: str, document: str | None) -> str:
    folder = f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}"
    return f"{folder}/{document}" if document else f"{folder}/"


def parse_submissions(
    data: Any, forms: set[str] | None = None, limit: int = 10, *, through: date | None = None
) -> CompanyFilings:
    if not isinstance(data, dict):
        raise ParseError("submissions is not an object")
    recent = ((data.get("filings") or {}).get("recent")) or {}
    require(isinstance(recent.get("form"), list), "submissions has no filings.recent.form list")
    cik_raw = data.get("cik")
    cik = int(cik_raw) if cik_raw is not None and str(cik_raw).isdigit() else None
    out: list[Filing] = []
    for i, form in enumerate(recent["form"]):
        if forms and form not in forms:
            continue

        def at(key: str, i: int = i) -> Any:
            values = recent.get(key) or []
            return values[i] if i < len(values) else None

        if through and (_d(at("filingDate")) or date.max) > through:
            continue
        accession = str(at("accessionNumber") or "")
        doc = at("primaryDocument") or None
        out.append(
            Filing(
                str(form),
                _d(at("filingDate")),
                _d(at("reportDate")),
                accession,
                doc,
                at("primaryDocDescription") or None,
                filing_url(cik, accession, doc) if cik and accession else None,
                i,
            )
        )
        if len(out) >= limit:
            break
    return CompanyFilings(
        cik,
        data.get("name"),
        [str(t) for t in data.get("tickers") or []],
        [str(e) for e in data.get("exchanges") or []],
        data.get("sicDescription"),
        data.get("fiscalYearEnd"),
        out,
    )
