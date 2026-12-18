"""ThesisLab source adapters. All fetches go through the core source gateway."""

from thesislab.adapters.exchange import binance_klines, ex1024_funding, okx_funding, riverbit_funding
from thesislab.adapters.glasser import glasser_research
from thesislab.adapters.markets import ex1024_market, fetch_market, kalshi_market, polymarket_market
from thesislab.adapters.official import bea_table, bls_series, eia_series, eia_storage, fred_series
from thesislab.adapters.papers import (
    SCHOLARLY_SOURCES,
    STOPWORDS,
    arxiv_by_ids,
    arxiv_search,
    central_bank_feeds,
    doi_lookup,
    nber_search,
    openalex_search,
    scholarly_search,
    semantic_scholar_search,
    url_document,
)
from thesislab.adapters.weather import cdo_observed, ncei_normals, nws_forecast

__all__ = [
    "SCHOLARLY_SOURCES",
    "STOPWORDS",
    "arxiv_by_ids",
    "arxiv_search",
    "bea_table",
    "binance_klines",
    "bls_series",
    "cdo_observed",
    "central_bank_feeds",
    "doi_lookup",
    "eia_series",
    "eia_storage",
    "ex1024_funding",
    "ex1024_market",
    "fetch_market",
    "fred_series",
    "glasser_research",
    "kalshi_market",
    "nber_search",
    "ncei_normals",
    "nws_forecast",
    "okx_funding",
    "openalex_search",
    "polymarket_market",
    "riverbit_funding",
    "scholarly_search",
    "semantic_scholar_search",
    "url_document",
]
