"""OpenAlex scholarly search and its Semantic Scholar fallback. No network: mock transports only.

WORKS is a trimmed copy of a real OpenAlex /works response recorded on 2026-12-18 (first result,
abstract shortened).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx
import pytest
from snowbank_core.sources import DataMode, DataStatus
from snowbank_core.testing import make_settings
from thesislab import adapters as ad
from thesislab.adapters import papers
from thesislab.service import ThesisLabService

pytestmark = pytest.mark.unit

WORKS: dict[str, Any] = {
    "results": [
        {
            "id": "https://openalex.org/W4393063071",
            "doi": "https://doi.org/10.57017/jorit.v3.1(5).01",
            "display_name": "Evaluating Bitcoin Price Volatility Forecasting Models: A Comparative Analysis",
            "publication_year": 2024,
            "publication_date": "2024-03-01",
            "authorships": [
                {"author": {"display_name": "Cristina Chinazzo"}},
                {"author": {"display_name": "Vahidin Jeleskovic"}},
            ],
            "primary_location": {
                "landing_page_url": "https://doi.org/10.57017/jorit.v3.1(5).01",
                "source": {"display_name": "Journal of Research Innovation and Technologies"},
            },
            "cited_by_count": 6,
            "abstract_inverted_index": {
                "This": [0],
                "paper": [1],
                "conducts": [2],
                "an": [3],
                "extensive": [4],
                "analysis": [5],
                "of": [6],
                "Bitcoin": [7],
                "return": [8],
                "series,": [9],
                "with": [10],
                "a": [11],
                "primary": [12],
                "focus": [13],
                "on": [14],
                "three": [15],
                "volatility": [16, 19],
                "metrics:": [17],
                "historical": [18],
                "(calculated": [20],
                "as": [21],
                "the": [22],
                "sample": [23],
            },
            "ids": {
                "openalex": "https://openalex.org/W4393063071",
                "doi": "https://doi.org/10.57017/jorit.v3.1(5).01",
                "arxiv": "https://arxiv.org/abs/2401.02049",
            },
        }
    ]
}
S2: dict[str, Any] = {"data": [{"paperId": "abc", "title": "A fallback paper", "abstract": "Text.", "authors": []}]}


class Recorder(httpx.BaseTransport):
    """Answers OpenAlex and Semantic Scholar with scripted responses and records every request."""

    def __init__(self, openalex: httpx.Response | None = None, s2: httpx.Response | None = None) -> None:
        self.openalex = openalex if openalex is not None else httpx.Response(200, json=WORKS)
        self.s2 = s2 if s2 is not None else httpx.Response(200, json=S2)
        self.requests: list[httpx.Request] = []

    def hosts(self) -> list[str]:
        return [r.url.host for r in self.requests]

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.url.host == "api.openalex.org":
            return self.openalex
        if request.url.host == "api.semanticscholar.org":
            return self.s2
        return httpx.Response(404)


@pytest.fixture(autouse=True)
def no_cooldowns(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(papers, "_OA_COOLDOWN_UNTIL", [0.0])
    monkeypatch.setattr(papers, "_S2_COOLDOWN_UNTIL", [0.0])


def live_ctx(tmp_path: Path, transport: Recorder, **settings: Any) -> Any:
    service = ThesisLabService(
        make_settings(tmp_path, data_mode=DataMode.LIVE, **settings), transport=transport, audit=False
    )
    return service.new_context(None)


def test_parse_openalex_rebuilds_the_abstract_and_ids(tmp_path: Path) -> None:
    ctx = live_ctx(tmp_path, Recorder())
    docs, payload = ad.openalex_search(ctx, ["bitcoin volatility"], 6)
    assert payload.status is DataStatus.LIVE
    (doc,) = docs
    assert doc.source == "openalex" and doc.source_id == "openalex:W4393063071"
    assert doc.text.startswith("This paper conducts an extensive analysis of Bitcoin return series,")
    assert doc.text.endswith("historical volatility (calculated as the sample")
    assert doc.text_basis == "abstract"
    assert doc.doi == "10.57017/jorit.v3.1(5).01" and doc.arxiv_id == "2401.02049"
    assert doc.authors == ["Cristina Chinazzo", "Vahidin Jeleskovic"]
    assert doc.venue == "Journal of Research Innovation and Technologies" and doc.citations == 6
    assert doc.year == 2024 and doc.published is not None


def test_request_is_keyless_without_an_email_and_selects_few_fields(tmp_path: Path) -> None:
    transport = Recorder()
    ad.openalex_search(live_ctx(tmp_path, transport), ["bitcoin volatility"], 6)
    (req,) = transport.requests
    params = dict(req.url.params)
    assert params["search"] == "bitcoin volatility" and params["per-page"] == "6"
    assert params["filter"] == "has_abstract:true" and "abstract_inverted_index" in params["select"]
    assert "mailto" not in params and "api_key" not in params
    assert "@" not in req.headers.get("user-agent", "")


def test_an_api_key_is_sent_but_never_recorded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENALEX_API_KEY", "secret-openalex-key")
    transport = Recorder()
    _, payload = ad.openalex_search(live_ctx(tmp_path, transport), ["bitcoin volatility"], 6)
    assert dict(transport.requests[0].url.params)["api_key"] == "secret-openalex-key"
    assert "secret-openalex-key" not in (payload.endpoint or "")


def test_scholarly_search_skips_semantic_scholar_when_openalex_answers(tmp_path: Path) -> None:
    transport = Recorder()
    docs, payloads = ad.scholarly_search(live_ctx(tmp_path, transport), ["bitcoin volatility"], 6)
    assert transport.hosts() == ["api.openalex.org"]
    assert [p.source for p in payloads] == ["openalex"] and docs[0].source == "openalex"


def test_openalex_429_falls_back_once_then_cools_down(tmp_path: Path) -> None:
    transport = Recorder(openalex=httpx.Response(429, json={"error": "budget"}))
    docs, payloads = ad.scholarly_search(live_ctx(tmp_path, transport), ["bitcoin volatility"], 6)
    assert transport.hosts() == ["api.openalex.org", "api.semanticscholar.org"]  # one attempt each
    assert [p.status for p in payloads] == [DataStatus.UNAVAILABLE, DataStatus.LIVE]
    assert docs[0].source == "semantic_scholar"
    transport.requests.clear()
    ad.scholarly_search(live_ctx(tmp_path / "again", transport), ["bitcoin volatility"], 6)
    assert transport.hosts() == ["api.semanticscholar.org"]  # OpenAlex skipped during its cooldown


def test_empty_openalex_results_also_fall_back(tmp_path: Path) -> None:
    transport = Recorder(openalex=httpx.Response(200, json={"results": []}))
    docs, _ = ad.scholarly_search(live_ctx(tmp_path, transport), ["bitcoin volatility"], 6)
    assert transport.hosts() == ["api.openalex.org", "api.semanticscholar.org"]
    assert [d.source for d in docs] == ["semantic_scholar"]


def test_semantic_scholar_429_is_one_attempt(tmp_path: Path) -> None:
    transport = Recorder(
        openalex=httpx.Response(503, json={}), s2=httpx.Response(429, json={"message": "Too Many Requests"})
    )
    docs, payloads = ad.scholarly_search(live_ctx(tmp_path, transport, http_max_retries=3), ["x"], 6)
    assert docs == [] and all(p.status is DataStatus.UNAVAILABLE for p in payloads)
    assert transport.hosts() == ["api.openalex.org", "api.semanticscholar.org"]  # no retries on either


def test_a_replaced_scholarly_source_is_not_reported_missing() -> None:
    from thesislab.chat import _caveats
    from thesislab.schemas import ThesisResponse
    from tl_helpers import load_output

    data = load_output("btc_threshold_kalshi")
    template = data["sources"][0]
    data["sources"] = [
        {**template, "source": "openalex", "status": "unavailable", "error": "HTTP 429"},
        {**template, "source": "semantic_scholar", "status": "live"},
    ]
    caveats = " ".join(_caveats(ThesisResponse.model_validate(data)))
    assert "openalex" not in caveats
    data["sources"] = [{**template, "source": "openalex", "status": "unavailable", "error": "HTTP 429"}]
    assert "openalex" in " ".join(_caveats(ThesisResponse.model_validate(data)))
