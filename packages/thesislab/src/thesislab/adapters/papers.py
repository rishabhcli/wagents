"""Research-document adapters: arXiv, OpenAlex, Semantic Scholar, NBER (via Crossref), central-bank
research feeds (Federal Reserve FEDS/Notes/IFDP, NY Fed Liberty Street, ECB, BIS) and URLs."""

from __future__ import annotations

import io
import re
import threading
import time
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Any
from urllib.parse import quote_plus

from snowbank_core.errors import SourceFetchError
from snowbank_core.runtime import RunContext
from snowbank_core.sources import LiveFetch, SourcePayload
from snowbank_core.timeutil import parse_timestamp

from thesislab.adapters.common import Document, strip_html

ATOM = "{http://www.w3.org/2005/Atom}"
ARXIV = "{http://arxiv.org/schemas/atom}"
ARXIV_API = "https://export.arxiv.org/api/query"
S2_API = "https://api.semanticscholar.org/graph/v1/paper/search"
S2_FIELDS = "title,abstract,year,authors,citationCount,externalIds,url,venue,publicationDate,tldr"
CROSSREF_API = "https://api.crossref.org/works"
OPENALEX_API = "https://api.openalex.org/works"
# Scholarly search sources that stand in for each other (see scholarly_search).
SCHOLARLY_SOURCES = frozenset({"openalex", "semantic_scholar"})
OPENALEX_SELECT = (
    "id,doi,display_name,publication_year,publication_date,authorships,primary_location,"
    "cited_by_count,abstract_inverted_index,ids"
)

CENTRAL_BANK_FEEDS: dict[str, tuple[str, str]] = {
    "fed_feds": ("Federal Reserve FEDS working papers", "https://www.federalreserve.gov/feeds/feds.xml"),
    "fed_notes": ("Federal Reserve FEDS Notes", "https://www.federalreserve.gov/feeds/feds_notes.xml"),
    "fed_ifdp": ("Federal Reserve IFDP", "https://www.federalreserve.gov/feeds/ifdp.xml"),
    "nyfed_lse": ("NY Fed Liberty Street Economics", "https://libertystreeteconomics.newyorkfed.org/feed/"),
    "ecb_wp": ("ECB working papers", "https://www.ecb.europa.eu/rss/wppub.html"),
    "bis_wp": ("BIS working papers", "https://www.bis.org/doclist/wppubls.rss"),
}

_ARXIV_LOCK = threading.Lock()
_ARXIV_LAST = [0.0]
_ARXIV_ID_RE = re.compile(r"^(\d{4}\.\d{4,5}|[a-z\-]+(\.[A-Z]{2})?/\d{7})(v\d+)?$")
_S2_LOCK = threading.Lock()
_S2_COOLDOWN_UNTIL = [0.0]
_S2_COOLDOWN_S = 300.0
_OA_LOCK = threading.Lock()
_OA_COOLDOWN_UNTIL = [0.0]
# Keyless OpenAlex shares a small daily budget per IP (HTTP 429 when it runs out): back off for an hour.
_OA_COOLDOWN_S = 3600.0


def _arxiv_polite_wait() -> None:
    """arXiv asks API clients to wait ~3 s between requests."""
    with _ARXIV_LOCK:
        wait = 3.0 - (time.monotonic() - _ARXIV_LAST[0])
        if wait > 0:
            time.sleep(wait)
        _ARXIV_LAST[0] = time.monotonic()


def valid_arxiv_id(value: str) -> bool:
    return bool(_ARXIV_ID_RE.match(value.strip()))


# ----------------------------------------------------------------------------------------------
# arXiv
# ----------------------------------------------------------------------------------------------
def parse_arxiv_atom(xml_text: str, payload: SourcePayload) -> list[Document]:
    try:
        root = ET.fromstring(xml_text)  # noqa: S314 - arXiv Atom feed, no DTDs/entities expected
    except ET.ParseError as exc:
        raise ValueError(f"arXiv response is not valid Atom XML: {exc}") from exc
    docs: list[Document] = []
    for entry in root.findall(f"{ATOM}entry"):
        abs_url = (entry.findtext(f"{ATOM}id") or "").strip()
        title = " ".join((entry.findtext(f"{ATOM}title") or "").split())
        summary = " ".join((entry.findtext(f"{ATOM}summary") or "").split())
        if not abs_url or not title or title.lower() == "error":
            continue
        arxiv_id = abs_url.rsplit("/abs/", 1)[-1]
        authors = [(a.findtext(f"{ATOM}name") or "").strip() for a in entry.findall(f"{ATOM}author")]
        published = parse_timestamp(entry.findtext(f"{ATOM}published"))
        doi = entry.findtext(f"{ARXIV}doi")
        category = entry.find(f"{ARXIV}primary_category")
        docs.append(
            Document(
                source_id=f"arxiv:{arxiv_id}",
                source="arxiv",
                title=title,
                text=summary,
                text_basis="abstract" if summary else "metadata_only",
                payload=payload,
                authors=[a for a in authors if a],
                year=published.year if published else None,
                venue=f"arXiv {category.get('term')}" if category is not None else "arXiv",
                url=abs_url.replace("http://", "https://"),
                doi=doi.strip() if doi else None,
                arxiv_id=arxiv_id,
                published=published,
            )
        )
    return docs


STOPWORDS = {
    "the",
    "and",
    "for",
    "with",
    "from",
    "that",
    "this",
    "will",
    "into",
    "over",
    "under",
    "above",
    "below",
    "than",
    "then",
    "what",
    "when",
    "which",
    "while",
    "does",
    "about",
    "their",
    "there",
    "these",
    "those",
    "have",
    "been",
    "being",
    "more",
    "less",
    "most",
    "such",
    "only",
    "also",
    "before",
    "after",
    "through",
    "between",
    "price",
    "prices",
}


def arxiv_query(terms: list[str]) -> str:
    """Each search phrase becomes an AND of its significant words; phrases are OR-ed together."""
    clauses = []
    for term in terms[:4]:
        words = [
            w
            for w in "".join(ch if ch.isalnum() else " " for ch in term.lower()).split()
            if len(w) > 2 and w not in STOPWORDS
        ][:4]
        if words:
            clauses.append("(" + " AND ".join(f"all:{w}" for w in words) + ")")
    return " OR ".join(clauses)


def arxiv_search(ctx: RunContext, terms: list[str], max_results: int = 8) -> tuple[list[Document], SourcePayload]:
    query = arxiv_query(terms) or "all:finance"
    params = {"search_query": query, "start": "0", "max_results": str(max_results), "sortBy": "relevance"}
    resource = f"search:{query}:max={max_results}"

    def live() -> LiveFetch:
        _arxiv_polite_wait()
        text, res = ctx.http.get_text(ARXIV_API, source="arxiv", params=params)
        return LiveFetch(data=text, endpoint=res.url, latency_ms=res.latency_ms)

    payload = ctx.gateway.fetch("arxiv", resource, live)
    if not payload.ok or not isinstance(payload.data, str):
        return [], payload
    return parse_arxiv_atom(payload.data, payload), payload


def arxiv_by_ids(ctx: RunContext, ids: list[str], *, full_text: bool = True) -> list[Document]:
    clean = [i.strip() for i in ids if valid_arxiv_id(i)]
    if not clean:
        return []
    resource = f"ids:{','.join(sorted(clean))}"

    def live() -> LiveFetch:
        _arxiv_polite_wait()
        text, res = ctx.http.get_text(
            ARXIV_API, source="arxiv", params={"id_list": ",".join(clean), "max_results": str(len(clean))}
        )
        return LiveFetch(data=text, endpoint=res.url, latency_ms=res.latency_ms)

    payload = ctx.gateway.fetch("arxiv", resource, live)
    if not payload.ok or not isinstance(payload.data, str):
        return []
    docs = parse_arxiv_atom(payload.data, payload)
    if full_text:
        for doc in docs:
            pdf_doc = arxiv_full_text(ctx, doc)
            if pdf_doc is not None:
                doc.text = pdf_doc.text
                doc.text_basis = "full_text"
                doc.payload = pdf_doc.payload
    return docs


def extract_pdf_text(pdf_bytes: bytes, max_pages: int = 8, max_chars: int = 24_000) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(pdf_bytes))
    chunks: list[str] = []
    for page in reader.pages[:max_pages]:
        try:
            chunks.append(page.extract_text() or "")
        except Exception:  # noqa: S112 - a malformed page is skipped; remaining pages still yield text
            continue
        if sum(len(c) for c in chunks) > max_chars:
            break
    text = re.sub(r"[ \t]+", " ", "\n".join(chunks))
    return text[:max_chars]


def arxiv_full_text(ctx: RunContext, doc: Document) -> Document | None:
    """First pages of the paper PDF as text (stored as text, never as PDF bytes)."""
    if not doc.arxiv_id:
        return None
    url = f"https://arxiv.org/pdf/{doc.arxiv_id}"

    def live() -> LiveFetch:
        _arxiv_polite_wait()
        result = ctx.http.request("GET", url, source="arxiv")
        try:
            text = extract_pdf_text(result.content)
        except Exception as exc:
            raise SourceFetchError(f"PDF text extraction failed: {exc}", source="arxiv", endpoint=url) from exc
        if len(text) < 500:
            raise SourceFetchError("PDF yielded too little text", source="arxiv", endpoint=url)
        return LiveFetch(data={"arxiv_id": doc.arxiv_id, "text": text}, endpoint=url, latency_ms=result.latency_ms)

    payload = ctx.gateway.fetch("arxiv_pdf", f"fulltext:{doc.arxiv_id}", live)
    if not payload.ok or not isinstance(payload.data, dict) or not payload.data.get("text"):
        return None
    return Document(
        source_id=doc.source_id,
        source="arxiv",
        title=doc.title,
        text=str(payload.data["text"]),
        text_basis="full_text",
        payload=payload,
    )


# ----------------------------------------------------------------------------------------------
# OpenAlex (keyless scholarly search, tried before Semantic Scholar)
# ----------------------------------------------------------------------------------------------
def _openalex_abstract(inverted: Any) -> str:
    """Rebuild an abstract from OpenAlex's inverted index (word -> positions)."""
    if not isinstance(inverted, dict):
        return ""
    placed: list[tuple[int, str]] = []
    for word, positions in inverted.items():
        if isinstance(positions, list):
            placed.extend((p, str(word)) for p in positions if isinstance(p, int))
    return " ".join(w for _, w in sorted(placed)).strip()


def _strip_prefix(value: Any, prefix: str) -> str | None:
    if not isinstance(value, str) or not value:
        return None
    return value[len(prefix) :] if value.lower().startswith(prefix) else value


def parse_openalex(data: Any, payload: SourcePayload) -> list[Document]:
    if not isinstance(data, dict):
        raise ValueError("OpenAlex response must be a JSON object")
    docs: list[Document] = []
    for item in data.get("results") or []:
        if not isinstance(item, dict):
            continue
        title = (item.get("display_name") or "").strip()
        work_id = _strip_prefix(item.get("id"), "https://openalex.org/")
        if not title or not work_id:
            continue
        abstract = _openalex_abstract(item.get("abstract_inverted_index"))
        location = item.get("primary_location") or {}
        source = location.get("source") or {}
        ids = item.get("ids") or {}
        arxiv = _strip_prefix(ids.get("arxiv"), "https://arxiv.org/abs/")
        docs.append(
            Document(
                source_id=f"openalex:{work_id}",
                source="openalex",
                title=title,
                text=abstract,
                text_basis="abstract" if abstract else "metadata_only",
                payload=payload,
                authors=[
                    str((a.get("author") or {}).get("display_name"))
                    for a in item.get("authorships") or []
                    if isinstance(a, dict) and (a.get("author") or {}).get("display_name")
                ],
                year=item.get("publication_year"),
                venue=source.get("display_name") or None,
                url=location.get("landing_page_url") or item.get("id"),
                doi=_strip_prefix(item.get("doi"), "https://doi.org/"),
                arxiv_id=arxiv if arxiv and valid_arxiv_id(arxiv) else None,
                published=parse_timestamp(item.get("publication_date")),
                citations=item.get("cited_by_count"),
            )
        )
    return docs


def openalex_search(ctx: RunContext, terms: list[str], limit: int = 8) -> tuple[list[Document], SourcePayload]:
    """Works with abstracts matching the search terms. Keyless by default (no email is sent)."""
    query = " ".join(terms[:4]) or "forecasting"
    resource = f"search:{query}:limit={limit}"
    key = ctx.settings.secret("OPENALEX_API_KEY")

    def live() -> LiveFetch:
        with _OA_LOCK:
            cooldown_until = _OA_COOLDOWN_UNTIL[0]
        if time.monotonic() < cooldown_until:
            raise SourceFetchError(
                "HTTP 429 cooldown (OpenAlex daily budget used up; Semantic Scholar is tried instead)",
                source="openalex",
                endpoint=OPENALEX_API,
                status_code=429,
                retryable=False,
            )
        params = {"search": query, "per-page": str(limit), "filter": "has_abstract:true", "select": OPENALEX_SELECT}
        if key is not None:
            params["api_key"] = key.get_secret_value()
        try:
            data, res = ctx.http.get_json(OPENALEX_API, source="openalex", params=params, max_retries=0)
        except SourceFetchError as exc:
            if exc.status_code in (402, 429) or "429" in exc.message:
                with _OA_LOCK:
                    _OA_COOLDOWN_UNTIL[0] = time.monotonic() + _OA_COOLDOWN_S
            raise
        return LiveFetch(data=data, endpoint=res.url, latency_ms=res.latency_ms)

    payload = ctx.gateway.fetch("openalex", resource, live)
    if not payload.ok:
        return [], payload
    return parse_openalex(payload.data, payload), payload


def scholarly_search(ctx: RunContext, terms: list[str], limit: int = 8) -> tuple[list[Document], list[SourcePayload]]:
    """OpenAlex first; Semantic Scholar only when OpenAlex is unavailable or finds nothing.

    Keyless Semantic Scholar is rate limited across all its anonymous users, so asking it only as a
    fallback keeps most runs from touching it at all.
    """
    docs, first = openalex_search(ctx, terms, limit)
    if first.ok and docs:
        return docs, [first]
    fallback, second = semantic_scholar_search(ctx, terms, limit)
    return docs + fallback, [first, second]


# ----------------------------------------------------------------------------------------------
# Semantic Scholar
# ----------------------------------------------------------------------------------------------
def parse_semantic_scholar(data: Any, payload: SourcePayload) -> list[Document]:
    if not isinstance(data, dict):
        raise ValueError("Semantic Scholar response must be a JSON object")
    docs: list[Document] = []
    for item in data.get("data") or []:
        title = (item.get("title") or "").strip()
        if not title:
            continue
        abstract = (item.get("abstract") or "").strip()
        tldr = ((item.get("tldr") or {}).get("text") or "").strip()
        ext = item.get("externalIds") or {}
        docs.append(
            Document(
                source_id=f"s2:{item.get('paperId')}",
                source="semantic_scholar",
                title=title,
                text=abstract or tldr,
                text_basis="abstract" if abstract else ("summary" if tldr else "metadata_only"),
                payload=payload,
                authors=[a.get("name", "") for a in item.get("authors") or [] if a.get("name")],
                year=item.get("year"),
                venue=item.get("venue") or None,
                url=item.get("url"),
                doi=ext.get("DOI"),
                arxiv_id=ext.get("ArXiv"),
                published=parse_timestamp(item.get("publicationDate")),
                citations=item.get("citationCount"),
            )
        )
    return docs


def semantic_scholar_search(ctx: RunContext, terms: list[str], limit: int = 8) -> tuple[list[Document], SourcePayload]:
    query = " ".join(terms[:4]) or "forecasting"
    resource = f"search:{query}:limit={limit}"
    key = ctx.settings.secret("SEMANTIC_SCHOLAR_API_KEY")

    def live() -> LiveFetch:
        if key is None:
            with _S2_LOCK:
                cooldown_until = _S2_COOLDOWN_UNTIL[0]
            if time.monotonic() < cooldown_until:
                raise SourceFetchError(
                    "HTTP 429 cooldown (keyless Semantic Scholar rate-limited; retry later or set SEMANTIC_SCHOLAR_API_KEY)",
                    source="semantic_scholar",
                    endpoint=S2_API,
                    status_code=429,
                    retryable=False,
                )
        headers = {"x-api-key": key.get_secret_value()} if key else None
        try:
            data, res = ctx.http.get_json(
                S2_API,
                source="semantic_scholar",
                params={"query": query, "limit": str(limit), "fields": S2_FIELDS},
                headers=headers,
                max_retries=0 if key is None else None,
            )
        except SourceFetchError as exc:
            if key is None and (exc.status_code == 429 or "429" in exc.message):
                with _S2_LOCK:
                    _S2_COOLDOWN_UNTIL[0] = time.monotonic() + _S2_COOLDOWN_S
            raise
        return LiveFetch(data=data, endpoint=res.url, latency_ms=res.latency_ms)

    payload = ctx.gateway.fetch("semantic_scholar", resource, live)
    if not payload.ok:
        return [], payload
    return parse_semantic_scholar(payload.data, payload), payload


# ----------------------------------------------------------------------------------------------
# NBER via Crossref (NBER blocks scripted clients; Crossref indexes NBER DOIs 10.3386/*)
# ----------------------------------------------------------------------------------------------
def parse_crossref(data: Any, payload: SourcePayload, *, source: str = "nber") -> list[Document]:
    if not isinstance(data, dict):
        raise ValueError("Crossref response must be a JSON object")
    docs: list[Document] = []
    for item in (data.get("message") or {}).get("items") or []:
        titles = item.get("title") or []
        if not titles:
            continue
        doi = item.get("DOI")
        abstract = strip_html(item.get("abstract"))
        parts = ((item.get("published") or item.get("issued") or {}).get("date-parts") or [[None]])[0]
        year = parts[0] if parts and isinstance(parts[0], int) else None
        number = doi.rsplit("/", 1)[-1] if doi else None
        docs.append(
            Document(
                source_id=f"nber:{number}" if source == "nber" and number else f"doi:{doi}",
                source=source,
                title=" ".join(titles[0].split()),
                text=abstract,
                text_basis="abstract" if abstract else "metadata_only",
                payload=payload,
                authors=[" ".join(p for p in (a.get("given"), a.get("family")) if p) for a in item.get("author") or []],
                year=year,
                venue="NBER Working Paper" if source == "nber" else (item.get("container-title") or [None])[0],
                url=item.get("URL") or (f"https://doi.org/{doi}" if doi else None),
                doi=doi,
            )
        )
    return docs


def nber_search(ctx: RunContext, terms: list[str], rows: int = 6) -> tuple[list[Document], SourcePayload]:
    query = " ".join(terms[:4]) or "forecasting"
    resource = f"search:{query}:rows={rows}"

    def live() -> LiveFetch:
        data, res = ctx.http.get_json(
            CROSSREF_API,
            source="nber",
            params={
                "filter": "prefix:10.3386",
                "query": query,
                "rows": str(rows),
                "select": "DOI,title,abstract,published,issued,author,URL",
            },
        )
        return LiveFetch(data=data, endpoint=res.url, latency_ms=res.latency_ms)

    payload = ctx.gateway.fetch("nber", resource, live)
    if not payload.ok:
        return [], payload
    return parse_crossref(payload.data, payload), payload


def doi_lookup(ctx: RunContext, doi: str) -> Document | None:
    resource = f"doi:{doi.lower()}"

    def live() -> LiveFetch:
        data, res = ctx.http.get_json(f"{CROSSREF_API}/{quote_plus(doi, safe='/')}", source="crossref")
        return LiveFetch(
            data={"message": {"items": [data.get("message", {})]}}, endpoint=res.url, latency_ms=res.latency_ms
        )

    payload = ctx.gateway.fetch("crossref", resource, live)
    if not payload.ok:
        return None
    docs = parse_crossref(payload.data, payload, source="nber" if doi.startswith("10.3386/") else "crossref")
    return docs[0] if docs else None


# ----------------------------------------------------------------------------------------------
# Central-bank research feeds (RSS 2.0 or RSS 1.0/RDF)
# ----------------------------------------------------------------------------------------------
def parse_rss(xml_text: str, payload: SourcePayload, feed_id: str, feed_name: str) -> list[Document]:
    try:
        root = ET.fromstring(xml_text.lstrip("\ufeff"))  # noqa: S314 - public RSS feeds
    except ET.ParseError as exc:
        raise ValueError(f"{feed_name} feed is not valid XML: {exc}") from exc
    items = [el for el in root.iter() if el.tag.rsplit("}", 1)[-1] == "item"]
    docs: list[Document] = []
    for item in items:
        fields: dict[str, str] = {}
        for child in item:
            tag = child.tag.rsplit("}", 1)[-1]
            if tag in {"title", "link", "description", "pubDate", "date", "creator", "encoded"} and child.text:
                fields.setdefault(tag, child.text.strip())
        title = " ".join(fields.get("title", "").split())
        if not title:
            continue
        link = fields.get("link") or item.attrib.get("{http://www.w3.org/1999/02/22-rdf-syntax-ns#}about")
        summary = strip_html(fields.get("description") or fields.get("encoded"))
        published = parse_timestamp(fields.get("date")) or _rfc822(fields.get("pubDate"))
        docs.append(
            Document(
                source_id=f"{feed_id}:{link or title}",
                source="central_bank_research",
                title=title,
                text=summary[:4000],
                text_basis="summary" if summary else "metadata_only",
                payload=payload,
                authors=[fields["creator"]] if fields.get("creator") else [],
                year=published.year if published else None,
                venue=feed_name,
                url=link,
                published=published,
            )
        )
    return docs


def _rfc822(value: str | None) -> datetime | None:
    if not value:
        return None
    from email.utils import parsedate_to_datetime

    try:
        return parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None


def central_bank_feeds(ctx: RunContext) -> tuple[list[Document], list[SourcePayload]]:
    docs: list[Document] = []
    payloads: list[SourcePayload] = []
    for feed_id, (name, url) in CENTRAL_BANK_FEEDS.items():

        def live(url: str = url) -> LiveFetch:
            text, res = ctx.http.get_text(url, source="central_bank_research")
            return LiveFetch(data=text, endpoint=res.url, latency_ms=res.latency_ms)

        payload = ctx.gateway.fetch("central_bank_research", f"feed:{feed_id}", live)
        payloads.append(payload)
        if payload.ok and isinstance(payload.data, str):
            try:
                docs.extend(parse_rss(payload.data, payload, feed_id, name))
            except ValueError as exc:
                ctx.notice("warning", "feed_unparseable", f"{name}: {exc}", [feed_id])
    return docs, payloads


# ----------------------------------------------------------------------------------------------
# Explicit URLs
# ----------------------------------------------------------------------------------------------
def url_document(ctx: RunContext, url: str) -> Document | None:
    def live() -> LiveFetch:
        result = ctx.http.request("GET", url, source="url")
        ctype = result.headers.get("content-type", "")
        text = extract_pdf_text(result.content) if "pdf" in ctype else strip_html(result.text)
        title_match = re.search(r"(?is)<title[^>]*>(.*?)</title>", result.text)
        return LiveFetch(
            data={"url": url, "title": strip_html(title_match.group(1)) if title_match else url, "text": text[:24_000]},
            endpoint=result.url,
            latency_ms=result.latency_ms,
        )

    payload = ctx.gateway.fetch("url", f"url:{url}", live)
    if not payload.ok or not isinstance(payload.data, dict):
        return None
    return Document(
        source_id=f"url:{url}",
        source="url",
        title=str(payload.data.get("title") or url),
        text=str(payload.data.get("text") or ""),
        text_basis="full_text",
        payload=payload,
        url=url,
    )
