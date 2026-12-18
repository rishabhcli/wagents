"""ThesisLab pipeline: frame → fetch → extract → signal families → walk-forward → posterior →
ablation/sensitivity/scenarios → market comparison → paper decision → dossier."""

from __future__ import annotations

import math
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

import numpy as np
from snowbank_core.hashing import content_hash, short_hash
from snowbank_core.inference import quote_in_source
from snowbank_core.inference.engine import InferenceEngine
from snowbank_core.marketdata import calendar, stats, yahoo
from snowbank_core.runtime import RunContext, collect_numbers, run_grounded
from snowbank_core.schemas import DataStatus, InferenceSource, Narrative, ResultStatus

from thesislab import adapters as ad
from thesislab.adapters import public
from thesislab.adapters.common import Document, FundingSnapshot, MarketSnapshot, Series, StorageReport
from thesislab.model import families as fam
from thesislab.model.combine import (
    Posterior,
    ablate,
    most_influential,
    scenario_branches,
    simulate,
    skill_adjusted_weights,
)
from thesislab.model.decision import (
    certainty_equivalent_gain,
    fee_per_contract,
    kalshi_fee,
    size_position,
)
from thesislab.model.stats import compare, effective_threshold, mean_scores, sigmoid
from thesislab.model.walkforward import WalkForwardResult, paired_brier_se, walk_forward_macro, walk_forward_market
from thesislab.prompts import (
    ExtractionOutput,
    FrameOutput,
    NarrativeOutput,
    extraction_task,
    frame_task,
    narrative_task,
)
from thesislab.schemas import (
    AblationRow,
    Assumption,
    Citation,
    ConstraintCheck,
    Equation,
    EvidenceItem,
    ForecastRecord,
    InvalidationCondition,
    MarketComparison,
    MarketQuote,
    MonitoringTrigger,
    ObservedInput,
    PaperDecision,
    ProbabilityRange,
    ResolvedTarget,
    ScenarioNode,
    SensitivityRow,
    SignalFamilyResult,
    ThesisRequest,
    ThesisResponse,
    WalkForwardSummary,
)

MODEL_VERSION = "thesislab-model-2026.12.18"
ESTIMATOR_FAMILIES = {"market_model", "macro_model", "prediction_market", "historical_analogues", "prior"}
SCHOLARLY = ad.SCHOLARLY_SOURCES
_RECENT_MOVE = re.compile(r" change over \d+ h$")
GAS_KEYWORDS = ("natural gas", "natgas", "henry hub", "mmbtu", "dhhngsp", "gas storage")


@dataclass
class Gathered:
    context: list[ObservedInput] = field(default_factory=list)
    observable: Series | None = None
    observable_hourly: Series | None = None
    extra_series: list[Series] = field(default_factory=list)
    markets: list[MarketSnapshot] = field(default_factory=list)
    documents: list[Document] = field(default_factory=list)
    company_docs: list[Document] = field(default_factory=list)
    storage: StorageReport | None = None
    forecasts: list[Any] = field(default_factory=list)
    normals: dict[str, Any] = field(default_factory=dict)
    funding: list[FundingSnapshot] = field(default_factory=list)
    observed: dict[str, Any] = field(default_factory=dict)


class Pipeline:
    def __init__(self, request: ThesisRequest, ctx: RunContext, *, input_sha: str) -> None:
        self.req = request
        self.ctx = ctx
        self.engine: InferenceEngine = ctx.engine
        self.input_sha = input_sha
        self.as_of: datetime = request.as_of or ctx.clock.now()
        self.seed = request.rng_seed if request.rng_seed is not None else int(input_sha[:8], 16)
        self.rng = np.random.default_rng(self.seed)
        self.allowed = set(request.sources.families)
        self.disabled = set(request.disabled_families)
        self.horizon_hours = max((request.target.resolution_time - self.as_of).total_seconds() / 3600.0, 0.0)
        self.g = Gathered()
        self.frame: FrameOutput | None = None
        self.families: list[fam.EstimatorResult | fam.AdjustmentResult] = []
        self.family_rows: dict[str, dict[str, Any]] = {}
        self.walk_forward: dict[str, WalkForwardResult] = {}
        self.evidence: list[EvidenceItem] = []
        self.equations: list[Equation] = []
        self.assumptions: list[Assumption] = []
        self.limitations: list[str] = []
        self.filled_by_model: list[str] = []
        self.ambiguities: list[str] = []
        self.comparator = request.target.comparator
        self.threshold = request.target.threshold
        self.market_alignment: dict[str, Any] = {}
        self._pm_snapshot: MarketSnapshot | None = None
        self._market_horizon: float = self.horizon_hours

    # ------------------------------------------------------------------------------------------
    def run(self) -> ThesisResponse:
        if self.req.context.notes:
            # Context supplied with the request (e.g. a chat parse note or a MarketGrid consultation) is shown in
            # the dossier; it reaches the framing model as context but never the probability arithmetic.
            self.ctx.notice("info", "request_context", f"Context supplied with the request: {self.req.context.notes}")
        self._fetch_primary()
        self._frame()
        self._fetch_documents()
        if self._estimator_possible():
            self._extract_evidence()
        else:
            self.limitations.append(
                "evidence extraction skipped: no observable, market or prior is available to the allowed source "
                "families, so literature alone cannot form a probability"
            )
        estimators, adjustments = self._compute_families()
        posterior: Posterior | None = None
        alt: Posterior | None = None
        ablation_rows: list[AblationRow] = []
        sensitivity_rows: list[SensitivityRow] = []
        scenario_nodes: list[ScenarioNode] = []
        weights: dict[str, float] = {}
        level = float(self.req.options.interval_level)
        n_sims = self.req.options.n_simulations
        if estimators:
            skills = {k: v.skill for k, v in self.walk_forward.items()}
            pm_scale = self._prediction_market_scale()
            weights = skill_adjusted_weights(estimators, skills, pm_scale)
            posterior = simulate(estimators, adjustments, weights, level=level, n=n_sims, seed=self.seed)
            alt = simulate(estimators, adjustments, weights, level=level, n=n_sims, seed=self.seed, pool="linear")
            for name, w in weights.items():
                self.family_rows[name]["weight"] = w
        prob_range = (
            self._range(posterior, "log-pool + Bayesian LR update; Monte Carlo credible interval")
            if posterior
            else None
        )
        comparison = self._market_comparison(posterior)
        decision = self._decide(posterior, comparison)
        if posterior is not None:
            ablation_rows = self._ablation(estimators, adjustments, weights, posterior, decision, comparison)
            sensitivity_rows = self._sensitivity(estimators, adjustments, weights)
            scenario_nodes = self._scenarios(posterior)
        self._model_assumptions_and_equations()
        invalidation = self._invalidation(posterior, comparison, decision)
        triggers = self._triggers(comparison)
        status = self._status(posterior)
        opposing = self._opposing(adjustments, posterior)
        response_core = {
            "prob_range": prob_range,
            "comparison": comparison,
            "decision": decision,
            "scenarios": scenario_nodes,
            "ablation": ablation_rows,
            "invalidation": invalidation,
            "opposing": opposing,
        }
        narrative = Narrative.for_chat() if self.ctx.chat else self._narrative(response_core, posterior)
        if (
            not self.ctx.chat
            and narrative.text is None
            and narrative.grounding == "not_applicable"
            and status is ResultStatus.COMPLETE
        ):
            status = ResultStatus.PARTIAL
        record = self._forecast_record(prob_range, comparison) if prob_range else None
        self.ctx.engine.calls.sort(key=lambda c: (c.task, c.input_sha256))
        sources = sorted(self.ctx.gateway.reports, key=lambda r: (r.source, r.resource))
        return ThesisResponse(
            status=status,
            metadata=self.ctx.metadata(as_of=self.as_of, input_sha256=self.input_sha, rng_seed=self.seed),
            question=self.req.question,
            hypothesis=self.req.hypothesis,
            target=self._resolved_target(),
            competing_hypotheses=self._competing(),
            probability=prob_range,
            combination_method=(
                "Weighted logarithmic pooling of estimator families (weights = declared base × walk-forward skill, "
                "Dirichlet-perturbed), then Bayesian log-likelihood-ratio updates from adjustment families; "
                f"{n_sims} seeded Monte Carlo draws (seed {self.seed})."
            ),
            model_averaging_alternative=self._range(alt, "linear pool (model averaging) + same LR updates")
            if alt
            else None,
            market_context=self.g.context,
            signal_families=self._family_results(),
            evidence=self.evidence,
            strongest_opposing_evidence=opposing,
            assumptions=self.assumptions,
            equations=self.equations,
            scenario_tree=scenario_nodes,
            ablation=ablation_rows,
            sensitivity=sensitivity_rows,
            walk_forward=[self._wf_summary(w) for w in self.walk_forward.values()],
            market_comparison=comparison,
            decision=decision,
            limitations=self.limitations,
            invalidation_conditions=invalidation,
            monitoring_triggers=triggers,
            forecast_record=record,
            narrative=narrative,
            sources=sources,
            notices=self.ctx.notices,
        )

    # ------------------------------------------------------------------------------------------
    # fetching
    # ------------------------------------------------------------------------------------------
    def _market_refs(self) -> list[tuple[str, str, str | None]]:
        refs: list[tuple[str, str, str | None]] = [(m.venue, m.market_id, m.outcome) for m in self.req.sources.markets]
        if self.req.decision is not None:
            d = self.req.decision.market
            if (d.venue, d.market_id, d.outcome) not in refs:
                refs.append((d.venue, d.market_id, d.outcome))
        return refs

    def _fetch_primary(self) -> None:
        req, ctx = self.req, self.ctx
        jobs: dict[str, Any] = {}
        with ThreadPoolExecutor(max_workers=8) as pool:
            if "prediction_markets" in self.allowed:
                for venue, mid, outcome in self._market_refs():
                    jobs[f"market:{venue}:{mid}"] = pool.submit(ad.fetch_market, ctx, venue, mid, outcome)
            obs = req.target.observable
            if obs is not None and ({"exchange", "official_data", "historical_analogues"} & self.allowed):
                if obs.source == "yahoo" and {"exchange", "historical_analogues"} & self.allowed:
                    jobs["observable"] = pool.submit(public.yahoo_closes, ctx, obs.series.upper(), self.as_of)
                elif obs.source == "hyperliquid" and {"exchange", "historical_analogues"} & self.allowed:
                    jobs["observable"] = pool.submit(
                        public.perp_closes, ctx, obs.series.upper(), self.as_of, obs.frequency
                    )
                elif obs.source == "binance":
                    jobs["observable"] = pool.submit(ad.binance_klines, ctx, obs.series, "1d", 1000)
                    if self.horizon_hours <= 24 * 10:
                        jobs["observable_hourly"] = pool.submit(ad.binance_klines, ctx, obs.series, "1h", 1000)
                elif obs.source == "fred":
                    jobs["observable"] = pool.submit(ad.fred_series, ctx, obs.series)
                elif obs.source == "eia":
                    jobs["observable"] = pool.submit(ad.eia_series, ctx, obs.series)
                elif obs.source == "bls":
                    jobs["observable"] = pool.submit(
                        ad.bls_series, ctx, obs.series, self.as_of.year - 9, self.as_of.year
                    )
            if "official_data" in self.allowed:
                for sid in req.sources.fred_series:
                    jobs[f"fred:{sid}"] = pool.submit(ad.fred_series, ctx, sid)
                for sid in req.sources.bls_series:
                    jobs[f"bls:{sid}"] = pool.submit(ad.bls_series, ctx, sid, self.as_of.year - 9, self.as_of.year)
                for table in req.sources.bea_tables:
                    jobs[f"bea:{table}"] = pool.submit(ad.bea_table, ctx, table, [self.as_of.year - 1, self.as_of.year])
            if {"physical", "official_data"} & self.allowed and req.sources.eia_storage:
                jobs["eia"] = pool.submit(ad.eia_storage, ctx)
            if "physical" in self.allowed:
                obs_start = (self.as_of - timedelta(days=10)).strftime("%Y-%m-%d")
                obs_end = (self.as_of - timedelta(days=1)).strftime("%Y-%m-%d")
                for pt in req.sources.noaa_points:
                    jobs[f"noaa:{pt.name}"] = pool.submit(ad.nws_forecast, ctx, pt.name, pt.lat, pt.lon)
                    jobs[f"ncei:{pt.ncei_station}"] = pool.submit(ad.ncei_normals, ctx, pt.ncei_station)
                    jobs[f"cdo:{pt.ncei_station}"] = pool.submit(
                        ad.cdo_observed, ctx, pt.ncei_station, obs_start, obs_end
                    )
            if obs and obs.source == "yahoo" and "company" in self.allowed and obs.series.upper() not in yahoo.US_FUNDS:
                jobs["context:company"] = pool.submit(public.company, ctx, obs.series.upper(), self.as_of)
            if "exchange" in self.allowed:
                for sym in req.sources.exchange_symbols:
                    if sym.venue in ("hyperliquid", "deribit", "coinbase", "kraken"):
                        asset = re.sub(r"[-_/]?(USDT|USDC|USD|PERP)$", "", sym.symbol.upper()).replace("XBT", "BTC")
                        if (
                            not obs
                            or not re.fullmatch(r"[A-Z0-9]{1,15}", asset)
                            or obs.source not in {"binance", "hyperliquid"}
                            or asset != re.sub(r"[-_/]?(USDT|USDC|USD)$", "", obs.series.upper())
                        ):
                            ctx.notice(
                                "warning",
                                "unrelated_exchange",
                                f"Skipped {sym.venue} {sym.symbol} because it does not match the target asset",
                            )
                            continue
                        if sym.venue == "hyperliquid":
                            jobs[f"funding:hyperliquid:{asset}"] = pool.submit(public.funding, ctx, asset, self.as_of)
                        else:
                            jobs[f"context:{sym.venue}:{asset}"] = pool.submit(
                                public.cross_check, ctx, sym.venue, asset, self.as_of, req.target
                            )
                    elif sym.venue == "riverbit":
                        jobs[f"funding:riverbit:{sym.symbol}"] = pool.submit(
                            ad.riverbit_funding, ctx, sym.symbol, self.as_of
                        )
                    elif sym.venue == "ex1024":
                        jobs[f"funding:ex1024:{sym.symbol}"] = pool.submit(ad.ex1024_funding, ctx, sym.symbol)
                    elif sym.venue == "okx":
                        jobs[f"funding:okx:{sym.symbol}"] = pool.submit(ad.okx_funding, ctx, sym.symbol)
            results = {k: f.result() for k, f in jobs.items()}
        for key, value in sorted(results.items()):
            if key.startswith("market:"):
                self.g.markets.append(value)
            elif key.startswith("context:"):
                self.g.context.extend(value)
            elif key == "observable":
                self.g.observable = value
            elif key == "observable_hourly":
                self.g.observable_hourly = value
            elif key.startswith(("fred:", "bls:", "bea:")):
                self.g.extra_series.append(value)
            elif key == "eia":
                self.g.storage = value
            elif key.startswith("noaa:"):
                self.g.forecasts.append(value)
            elif key.startswith("ncei:"):
                self.g.normals[value.station] = value
            elif key.startswith("funding:"):
                self.g.funding.append(value)
            elif key.startswith("cdo:"):
                self.g.observed[key.split(":", 1)[1]] = value

    def _estimator_possible(self) -> bool:
        obs_ok = self.req.target.observable is not None and bool(
            {"exchange", "official_data", "historical_analogues"} & self.allowed
        )
        markets_ok = "prediction_markets" in self.allowed and any(
            m.payload.status is not DataStatus.UNAVAILABLE for m in self.g.markets
        )
        return obs_ok or markets_ok or self.req.prior is not None

    def _search_terms(self) -> list[str]:
        terms = list(self.req.sources.search_terms)
        if not terms and self.frame is not None:
            terms = [t for t in self.frame.search_terms if t.strip()][:4]
        return terms

    def _fetch_documents(self) -> None:
        req, ctx = self.req, self.ctx
        terms = self._search_terms()
        jobs: dict[str, Any] = {}
        with ThreadPoolExecutor(max_workers=6) as pool:
            if "papers" in self.allowed:
                if req.sources.arxiv_ids:
                    jobs["arxiv_ids"] = pool.submit(ad.arxiv_by_ids, ctx, req.sources.arxiv_ids)
                for doi in req.sources.dois:
                    jobs[f"doi:{doi}"] = pool.submit(ad.doi_lookup, ctx, doi)
                for url in req.sources.urls:
                    jobs[f"url:{url}"] = pool.submit(ad.url_document, ctx, str(url))
                if terms:
                    jobs["arxiv_search"] = pool.submit(ad.arxiv_search, ctx, terms, 6)
                    jobs["scholarly_search"] = pool.submit(ad.scholarly_search, ctx, terms, 6)
                    jobs["nber_search"] = pool.submit(ad.nber_search, ctx, terms, 5)
            if "central_bank_research" in self.allowed:
                jobs["central_banks"] = pool.submit(ad.central_bank_feeds, ctx)
            if "company" in self.allowed:
                for q in req.sources.glasser_queries:
                    jobs[f"glasser:{q}"] = pool.submit(ad.glasser_research, ctx, q)
            results = {k: f.result() for k, f in jobs.items()}
        docs: list[Document] = []
        for key in sorted(results):
            value = results[key]
            if key == "arxiv_ids":
                docs.extend(value)
            elif key.startswith(("doi:", "url:")):
                if value is not None:
                    docs.append(value)
            elif key in {"arxiv_search", "scholarly_search", "nber_search"}:
                docs.extend(value[0])
            elif key == "central_banks":
                cb_docs = value[0]
                docs.extend(self._rank(cb_docs, terms, limit=3, require_overlap=True))
            elif key.startswith("glasser:"):
                self.g.company_docs.extend(value[0])
        seen: set[str] = set()
        unique = []
        for d in docs:
            key = (d.doi or d.arxiv_id or d.title).lower()
            if key not in seen:
                seen.add(key)
                unique.append(d)
        self.g.documents = unique

    def _keywords(self, terms: list[str]) -> set[str]:
        words: set[str] = set()
        for text in [*terms, self.req.question, self.req.target.description]:
            for w in text.lower().replace("/", " ").split():
                w = "".join(ch for ch in w if ch.isalnum())
                if len(w) > 3 and w not in ad.STOPWORDS and not w.isdigit():
                    words.add(w)
        return words

    def _rank(
        self, docs: list[Document], terms: list[str], *, limit: int, require_overlap: bool = False
    ) -> list[Document]:
        kw = self._keywords(terms)

        def score(d: Document) -> tuple[float, str]:
            text = f"{d.title} {d.text}".lower()
            overlap = sum(1 for w in kw if w in text)
            basis = {"full_text": 3, "abstract": 2, "summary": 1, "metadata_only": 0}[d.text_basis]
            cites = math.log1p(d.citations or 0)
            explicit = 5 if d.arxiv_id and d.arxiv_id in self.req.sources.arxiv_ids else 0
            return (overlap * 2 + basis + cites * 0.3 + explicit, d.source_id)

        ranked = sorted(docs, key=score, reverse=True)
        if require_overlap:
            # feeds are broad: keep only items whose title+summary hit at least two distinct question keywords
            ranked = [d for d in ranked if sum(1 for w in kw if w in f"{d.title} {d.text}".lower()) >= 2]
        return ranked[:limit]

    # ------------------------------------------------------------------------------------------
    # framing
    # ------------------------------------------------------------------------------------------
    def _resolution_source(self) -> str:
        """Use the same validated session for model inputs and the reader's dossier."""
        target = self.req.target
        source = target.resolution_source
        if target.observable and target.observable.source == "yahoo":
            local = target.resolution_time.astimezone(calendar.NEW_YORK)
            label = "early close" if calendar.is_early_close(local.date()) else "close"
            source += f" ({local:%Y-%m-%d} {label} at {local:%H:%M} ET / {target.resolution_time:%H:%M} UTC)"
        return source

    def _target_payload(self) -> dict[str, Any]:
        t = self.req.target
        return {
            "kind": t.kind,
            "description": t.description,
            "observable": t.observable.model_dump(mode="json") if t.observable else None,
            "comparator": self.comparator,
            "threshold": self.threshold,
            "unit": t.unit,
            "resolution_time": t.resolution_time.isoformat(),
            "resolution_source": self._resolution_source(),
        }

    def _frame(self) -> None:
        markets = [
            {
                "market_id": m.market_id,
                "venue": m.venue,
                "title": m.title,
                "rules_text": (m.settlement_text or "")[:3000],
                "settlement_sources": m.settlement_sources,
                "close_time": m.close_time.isoformat() if m.close_time else None,
            }
            for m in self.g.markets
            if m.title or m.settlement_text
        ]
        payload = {
            "as_of": self.as_of.isoformat(),
            "question": self.req.question,
            "hypothesis": self.req.hypothesis,
            "target": self._target_payload(),
            "context": self.req.context.model_dump(mode="json"),
            "competing_hypotheses": self.req.competing_hypotheses,
            "markets": markets,
        }
        result = self.engine.run(frame_task(payload))
        if result.output is None:
            self.ctx.notice(
                "warning",
                "inference_unavailable",
                f"question framing unavailable ({result.record.error}); using request fields only",
            )
            return
        frame = result.output
        self.frame = frame
        text = f"{self.req.question}\n{self.req.target.description}"
        if (
            self.threshold is None
            and frame.threshold is not None
            and frame.threshold_quote
            and quote_in_source(frame.threshold_quote, text, min_chars=3)
            and _number_in(frame.threshold, frame.threshold_quote)
        ):
            self.threshold = frame.threshold
            self.filled_by_model.append("threshold")
        if self.comparator is None and frame.comparator is not None and self.threshold is not None:
            self.comparator = frame.comparator
            self.filled_by_model.append("comparator")
        self.ambiguities.extend(frame.ambiguities[:6])
        for align in frame.market_alignment:
            snap = next((m for m in self.g.markets if m.market_id == align.market_id), None)
            verified = bool(snap and align.rule_quote and quote_in_source(align.rule_quote, snap.settlement_text or ""))
            self.market_alignment[align.market_id] = (align, verified)

    # ------------------------------------------------------------------------------------------
    # evidence extraction
    # ------------------------------------------------------------------------------------------
    def _extract_evidence(self) -> None:
        k = self.req.options.max_documents
        terms = self._search_terms()
        readable = [d for d in self.g.documents if d.text_basis != "metadata_only" and len(d.text) >= 80]
        unread = [d for d in self.g.documents if d not in readable]
        selected = self._rank(readable, terms, limit=k)
        company = [d for d in self.g.company_docs if d.text_basis != "metadata_only"][:3]
        if unread:
            self.limitations.append(
                f"{len(unread)} document(s) had metadata only (no abstract or text) and were not used as evidence: "
                + "; ".join(d.title[:80] for d in unread[:3])
            )
        target = self._target_payload()
        tasks = [(d, "literature") for d in selected] + [(d, "company_industry") for d in company]
        if not tasks:
            return
        # two concurrent extraction calls: Bedrock throttles bursts of large requests (429) on modest quotas
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [
                (d, fam_name, pool.submit(self.engine.run, extraction_task(_doc_payload(d), target)))
                for d, fam_name in tasks
            ]
            results = [(d, fam_name, f.result()) for d, fam_name, f in futures]
        for d, fam_name, res in results:
            if res.output is None:
                self.ctx.notice(
                    "warning",
                    "extraction_unavailable",
                    f"evidence extraction unavailable for {d.source_id}",
                    [d.source_id],
                )
                continue
            self._add_evidence(d, fam_name, res.output, res.source)

    def _add_evidence(self, doc: Document, family: str, out: ExtractionOutput, source: InferenceSource) -> None:
        if not out.document_relevant:
            return
        citation = Citation(
            source_id=doc.source_id,
            title=doc.title,
            authors=doc.authors[:6],
            year=doc.year,
            venue=doc.venue,
            url=doc.url,
            doi=doc.doi,
            arxiv_id=doc.arxiv_id,
            text_basis=doc.text_basis,  # type: ignore[arg-type]
        )
        for i, claim in enumerate(out.claims):
            verified = quote_in_source(claim.passage, doc.text)
            grade = fam.grade_evidence(
                claim.evidence_type, claim.identification, claim.out_of_sample, verified, doc.text_basis
            )
            eid = f"E{len(self.evidence) + 1}"
            caveat = None
            added = _years(claim.claim) - _years(claim.passage) - _years(doc.title)
            if verified and added:
                # a claim must not date its finding more precisely than its quoted passage does
                grade = "D"
                caveat = (
                    f"the claim states {', '.join(sorted(added))}, which the quoted passage does not; "
                    "graded D (no weight) because the period it describes is not established by the source text"
                )
                self.ctx.notice("info", "claim_period_unsupported", f"{eid}: {caveat}", [eid])
            llr = fam.evidence_log_lr(grade, claim.direction, claim.relevance)
            self.evidence.append(
                EvidenceItem(
                    evidence_id=eid,
                    family=family,  # type: ignore[arg-type]
                    citation=citation,
                    claim=claim.claim,
                    passage=claim.passage if verified else None,
                    passage_verified=verified,
                    evidence_type=claim.evidence_type,
                    identification=claim.identification,
                    direction=claim.direction,
                    grade=grade,  # type: ignore[arg-type]
                    log_likelihood_ratio=round(llr, 4),
                    sample=claim.sample,
                    assumptions=claim.assumptions[:4],
                    limitations=claim.limitations[:4],
                    interpretation=claim.interpretation,
                    caveat=caveat,
                    provenance=doc.provenance(note=f"claim {i + 1} extracted by model; passage verified={verified}"),
                    inference_source=source,
                )
            )
            if not verified:
                self.ctx.notice(
                    "info",
                    "passage_unverified",
                    f"{eid}: the model's quoted passage was not found verbatim in {doc.source_id}; graded D and not "
                    "presented as sourced fact",
                    [eid],
                )
            for a in claim.assumptions[:2]:
                self.assumptions.append(
                    Assumption(
                        assumption_id=f"A{len(self.assumptions) + 1}", text=a, kind="extracted", source_id=doc.source_id
                    )
                )
        for eq in out.equations:
            verified = quote_in_source(eq.passage, doc.text, min_chars=8) or _loose_in_source(eq.passage, doc.text)
            self.equations.append(
                Equation(
                    equation_id=f"Q{len(self.equations) + 1}",
                    expression=eq.expression,
                    meaning=eq.meaning,
                    kind="extracted",
                    citation_id=doc.source_id,
                    passage_verified=verified,
                )
            )

    # ------------------------------------------------------------------------------------------
    # signal families
    # ------------------------------------------------------------------------------------------
    def _row(
        self,
        family: str,
        role: str,
        status: str,
        method: str,
        rationale: str,
        reason: str | None = None,
        inputs: list[ObservedInput] | None = None,
    ) -> dict[str, Any]:
        row = {
            "family": family,
            "role": role,
            "status": status,
            "method": method,
            "rationale": rationale,
            "reason": reason,
            "inputs": inputs or [],
            "weight": 0.0,
            "probability": None,
            "log_likelihood_ratio": None,
            "log_lr_range": None,
            "walk_forward": None,
        }
        self.family_rows[family] = row
        return row

    def _skip(self, family: str, role: str, status: str, reason: str) -> None:
        self._row(family, role, status, "—", "", reason=reason)

    def _compute_families(self) -> tuple[list[fam.EstimatorResult], list[fam.AdjustmentResult]]:
        estimators: list[fam.EstimatorResult] = []
        adjustments: list[fam.AdjustmentResult] = []

        def add_est(fn: Any, family: str) -> None:
            if family in self.disabled:
                self._skip(family, "estimator", "disabled", "removed by request (disabled_families)")
                return
            try:
                result = fn()
            except ValueError as exc:
                self._skip(family, "estimator", "unavailable", str(exc))
                return
            if result is None:
                return
            estimators.append(result)

        def add_adj(fn: Any, family: str) -> None:
            if family in self.disabled:
                self._skip(family, "adjustment", "disabled", "removed by request (disabled_families)")
                return
            try:
                result = fn()
            except ValueError as exc:
                self._skip(family, "adjustment", "unavailable", str(exc))
                return
            if result is None:
                return
            adjustments.append(result)

        add_est(self._market_family, "market_model")
        add_est(self._analogue_family, "historical_analogues")
        add_est(self._macro_family, "macro_model")
        add_est(self._prediction_family, "prediction_market")
        add_est(self._prior_family, "prior")
        add_adj(self._funding_family, "funding_liquidity")
        add_adj(self._physical_family, "physical_constraints")
        add_adj(lambda: self._evidence_family("literature"), "literature")
        add_adj(lambda: self._evidence_family("company_industry"), "company_industry")
        return estimators, adjustments

    def _price_series(self) -> tuple[Series | None, str]:
        obs = self.req.target.observable
        if obs is None:
            return None, ""
        if self.g.observable_hourly is not None and self.g.observable_hourly.ok and self.horizon_hours <= 24 * 10:
            return self.g.observable_hourly, "hourly"
        if self.g.observable is not None and self.g.observable.ok:
            return self.g.observable, "daily" if obs.source in ("binance", "fred", "eia", "yahoo") else obs.frequency
        return None, ""

    def _level_target(self) -> bool:
        obs = self.req.target.observable
        return (
            obs is not None
            and obs.transform == "level"
            and obs.source in ("binance", "fred", "eia", "yahoo", "hyperliquid")
        )

    def _price_clock(self, series: Series, times: list[datetime], freq: str) -> tuple[float, float]:
        end = self.req.target.resolution_time
        last = times[-1]
        if series.source == "yahoo":
            if last != calendar.last_close(self.as_of):
                raise ValueError("Latest completed US session close is unavailable")
            steps = calendar.close_count(last, end)
            if steps < 1:
                raise ValueError("No regular session closes before resolution")
            return stats.TRADING_DAYS, steps * fam.HOURS_PER_YEAR / stats.TRADING_DAYS
        if series.source == "hyperliquid" and self.as_of - last > timedelta(hours=2 if freq == "hourly" else 26):
            raise ValueError("Hyperliquid history ends before the last completed interval")
        return fam.observations_per_year(times, fam.periods_per_year(freq)), max(
            (end - last).total_seconds() / 3600.0, 0.0
        )

    def _narrative_context(self) -> list[ObservedInput]:
        """Context items the narrative may cite: the recent-move items exist only for the outside replay."""
        return [i for i in self.g.context if not _RECENT_MOVE.search(i.name)]

    def _recent_moves(self, series: Series, pts: list[tuple[datetime, float]]) -> None:
        """Context-only percentage changes over the last 4 h and 24 h of hourly prints (never pooled).

        The outside Hunch Backtest replay asks what history did after a move like the current one, so
        the move it conditions on is recorded here with its own provenance.
        """
        last_t, last_v = pts[-1]
        by_time = dict(pts)
        obs = self.req.target.observable
        label = obs.series if obs is not None else series.series_id
        for hours in (4, 24):
            name = f"{label} change over {hours} h"
            then = by_time.get(last_t - timedelta(hours=hours))
            if then is None or then <= 0 or any(c.name == name for c in self.g.context):
                continue
            change = round((last_v / then - 1.0) * 100.0, 3)
            note = f"{then:.6g} at {last_t - timedelta(hours=hours):%Y-%m-%d %H:%MZ} to {last_v:.6g} at {last_t:%Y-%m-%d %H:%MZ}"
            self.g.context.append(
                ObservedInput(name=name, value=change, unit="%", provenance=series.provenance_at(last_t, change, note))
            )

    def _market_family(self) -> fam.EstimatorResult | None:
        if not self._level_target():
            self._skip(
                "market_model", "estimator", "not_applicable", "target is not a price level observed on Binance or FRED"
            )
            return None
        if not ({"exchange", "official_data"} & self.allowed):
            self._skip("market_model", "estimator", "not_applicable", "exchange and official_data families not allowed")
            return None
        if self.comparator is None or self.threshold is None:
            raise ValueError("target has no comparator/threshold")
        series, freq = self._price_series()
        if series is None:
            raise ValueError("price history unavailable")
        pts = series.upto(self.as_of)
        if len(pts) < 25:
            raise ValueError(f"only {len(pts)} observations at or before as_of")
        prices = [v for _, v in pts]
        strike = effective_threshold(self.threshold, self.comparator, self.req.target.rounding_decimals)
        last_t, last_v = pts[-1]
        # the diffusion runs from the last observed print, not from as_of (official series publish with a lag)
        times = [t for t, _ in pts]
        ppy, horizon_eff = self._price_clock(series, times, freq)
        self._market_horizon = horizon_eff
        result = fam.market_model(prices, freq, strike, self.comparator, horizon_eff, self.rng, obs_per_year=ppy)
        age_h = (self.as_of - last_t).total_seconds() / 3600
        inputs = [
            ObservedInput(name="spot", value=last_v, unit=series.unit, provenance=series.provenance_at(last_t, last_v))
        ]
        if freq == "hourly" and series.source in ("binance", "hyperliquid"):
            self._recent_moves(series, pts)
        result.rationale = (
            f"spot {last_v:.6g} at the last print ({last_t:%Y-%m-%d %H:%MZ}) vs strike {strike:.6g}; "
            f"{horizon_eff:.1f} h from that print to resolution ({self.horizon_hours:.1f} h from as_of); "
            f"annualised vol {result.details['sigma_annual']:.3f}"
        )
        if series.source == "yahoo":
            steps = calendar.close_count(last_t, self.req.target.resolution_time)
            result.details["sessions_to_resolution"] = float(steps)
            result.rationale = (
                f"{series.series_id} last completed close {last_v:.6g} at {last_t:%Y-%m-%d %H:%MZ} vs strike {strike:.6g}. "
                f"{steps} trading sessions to resolution, annualised volatility {result.details['sigma_annual']:.3f} using 252 sessions per year."
            )
        row = self._row("market_model", "estimator", "used", result.method, result.rationale, inputs=inputs)
        row["details"] = result.details
        if series.source != "yahoo" and age_h > (2 if freq == "hourly" else 48):
            self.ctx.notice(
                "warning",
                "stale_price",
                f"latest {series.series_id} observation is {age_h:.1f} h old at as_of",
                [series.series_id],
            )
        try:
            steps = max(1, round(horizon_eff * ppy / fam.HOURS_PER_YEAR))
            wf = walk_forward_market(
                times,
                prices,
                freq,
                strike / last_v,
                self.comparator,
                steps,
                horizon_eff,
                cases=self.req.options.walk_forward_cases,
                obs_per_year=ppy,
            )
            self.walk_forward["market_model"] = wf
            row["walk_forward"] = wf
        except ValueError as exc:
            self.limitations.append(f"market model walk-forward unavailable: {exc}")
        self._set_estimator(row, result)
        return result

    def _analogue_family(self) -> fam.EstimatorResult | None:
        if "historical_analogues" not in self.allowed:
            self._skip("historical_analogues", "estimator", "not_applicable", "historical_analogues family not allowed")
            return None
        obs = self.req.target.observable
        if obs is None or self.comparator is None or self.threshold is None:
            self._skip("historical_analogues", "estimator", "not_applicable", "no observable threshold target")
            return None
        if self._level_target():
            # the same series as the market model (hourly for short horizons), so both start from the same print
            series, freq = self._price_series()
            if series is None:
                raise ValueError("price history unavailable for analogues")
            pts = series.upto(self.as_of)
            if len(pts) < 25:
                raise ValueError(f"only {len(pts)} observations at or before as_of")
            prices = [v for _, v in pts]
            times = [t for t, _ in pts]
            strike = effective_threshold(self.threshold, self.comparator, self.req.target.rounding_decimals)
            ratio = strike / prices[-1]
            ppy, hours = self._price_clock(series, times, freq)
            steps = max(1, round(hours * ppy / fam.HOURS_PER_YEAR))
            months = None
            if obs.source in ("fred", "eia"):
                start_month = self.as_of.month
                end_month = self.req.target.resolution_time.month
                months = {start_month, end_month}
            result = fam.historical_analogues(
                times, prices, ratio, self.comparator, steps, self.rng, seasonal_months=months
            )
            inputs = [
                ObservedInput(
                    name="history_points",
                    value=float(len(prices)),
                    unit="observations",
                    provenance=series.provenance_at(times[-1], prices[-1], note="full history used"),
                )
            ]
        else:
            changes, times, series = self._macro_changes()
            thr = effective_threshold(self.threshold, self.comparator, self.req.target.rounding_decimals)
            hits = [1 if compare(c, self.comparator, thr) else 0 for c in changes]
            if len(hits) < 12:
                raise ValueError("fewer than 12 historical prints")
            n, k = len(hits), sum(hits)
            p = self.rng.beta(k + 0.5, n - k + 0.5, 4000)
            z = np.log(np.clip(p, 1e-6, 1 - 1e-6) / np.clip(1 - p, 1e-6, 1))
            result = fam.EstimatorResult(
                family="historical_analogues",
                logit_mean=float(z.mean()),
                logit_sd=float(max(z.std(), 0.05)),
                method="Beta-Jeffreys posterior on the historical frequency of prints meeting the condition",
                rationale=f"{k} of {n} historical prints met the condition",
                details={"windows": float(n), "hits": float(k)},
            )
            inputs = [
                ObservedInput(
                    name="history_prints",
                    value=float(n),
                    unit="prints",
                    provenance=series.provenance_at(times[-1], changes[-1]),
                )
            ]
        row = self._row("historical_analogues", "estimator", "used", result.method, result.rationale, inputs=inputs)
        self._set_estimator(row, result)
        return result

    def _macro_changes(self) -> tuple[list[float], list[datetime], Series]:
        obs = self.req.target.observable
        series = self.g.observable
        if obs is None or series is None or not series.ok:
            raise ValueError("macro series unavailable")
        pts = series.upto(self.as_of)
        values = [v for _, v in pts]
        times = [t for t, _ in pts]
        if obs.transform == "pct_change_mom":
            changes = fam.pct_changes(values, 1)
            times = times[1:]
        elif obs.transform == "pct_change_yoy":
            changes = fam.pct_changes(values, 12)
            times = times[12:]
        elif obs.transform == "change":
            changes = [values[i] - values[i - 1] for i in range(1, len(values))]
            times = times[1:]
        else:
            changes = values
        if not changes:
            raise ValueError("no transformed observations")
        return changes, times, series

    def _macro_family(self) -> fam.EstimatorResult | None:
        obs = self.req.target.observable
        if obs is None or obs.transform == "level" or obs.source not in ("bls", "fred"):
            self._skip("macro_model", "estimator", "not_applicable", "target is not a transformed macro print")
            return None
        if "official_data" not in self.allowed:
            self._skip("macro_model", "estimator", "not_applicable", "official_data family not allowed")
            return None
        if self.comparator is None or self.threshold is None:
            raise ValueError("target has no comparator/threshold")
        changes, times, series = self._macro_changes()
        thr = effective_threshold(self.threshold, self.comparator, self.req.target.rounding_decimals)
        steps = self._steps_ahead(times[-1])
        result = fam.macro_model(changes, self.comparator, thr, steps, self.rng)
        inputs = [
            ObservedInput(
                name=f"latest {obs.transform}",
                value=round(changes[-1], 4),
                unit="percent" if obs.transform.startswith("pct") else series.unit,
                provenance=series.provenance_at(
                    times[-1], changes[-1], note=f"{obs.transform} computed from {series.series_id}"
                ),
            )
        ]
        wf: WalkForwardResult | None = None
        try:
            wf = walk_forward_macro(
                times, changes, self.comparator, thr, cases=min(self.req.options.walk_forward_cases, 60)
            )
        except ValueError as exc:
            self.limitations.append(f"macro trend walk-forward unavailable: {exc}")
        chosen, chosen_wf, driver_inputs = self._best_nowcast(changes, times, thr, result, wf)
        row = self._row(
            "macro_model", "estimator", "used", chosen.method, chosen.rationale, inputs=inputs + driver_inputs
        )
        row["details"] = chosen.details
        if chosen_wf is not None:
            self.walk_forward["macro_model"] = chosen_wf
            row["walk_forward"] = chosen_wf
        self._set_estimator(row, chosen)
        return chosen

    def _best_nowcast(
        self,
        changes: list[float],
        times: list[datetime],
        thr: float,
        trend: fam.EstimatorResult,
        trend_wf: WalkForwardResult | None,
    ) -> tuple[fam.EstimatorResult, WalkForwardResult | None, list[ObservedInput]]:
        """Use a driver-series nowcast only if it beats the trend model out of sample."""
        if self.comparator is None:
            return trend, trend_wf, []
        target = {(t.year, t.month): c for t, c in zip(times, changes, strict=True)}
        ref_steps = self._steps_ahead(times[-1])
        y, m = times[-1].year, times[-1].month
        for _ in range(ref_steps):
            y, m = (y, m + 1) if m < 12 else (y + 1, 1)
        ref = (y, m)
        best, best_wf, best_inputs = trend, trend_wf, []
        for series in self.g.extra_series:
            if not series.ok or series.frequency not in ("daily", "weekly"):
                continue
            pts = series.upto(self.as_of)
            k = sum(1 for t, _ in pts if (t.year, t.month) == ref)
            try:
                drivers = fam.driver_changes_first_k(pts, k)
                est, triples = fam.macro_nowcast(target, drivers, ref, self.comparator, thr, self.rng)
            except ValueError as exc:
                self.limitations.append(f"nowcast with {series.series_id} unavailable: {exc}")
                continue
            if len(triples) < 12:
                self.limitations.append(
                    f"nowcast with {series.series_id} has only {len(triples)} walk-forward case(s); not used"
                )
                continue
            probs = [min(max(p, 1e-4), 1 - 1e-4) for p, _, _ in triples]
            base = [b for _, b, _ in triples]
            outs = [o for _, _, o in triples]
            b, ll = mean_scores(probs, outs)
            bb, bll = mean_scores(base, outs)
            se, n_eff = paired_brier_se(probs, base, outs, 1)
            cases = sorted(m for m in target if m < ref)[-len(triples) :]
            nowcast_wf = WalkForwardResult(
                family="macro_model",
                n_cases=len(outs),
                window=f"{cases[0][0]}-{cases[0][1]:02d} → {cases[-1][0]}-{cases[-1][1]:02d} (monthly prints; rolling "
                f"60-month refit; driver {series.series_id} limited to the first {k} observation(s) of each month, "
                "as at as_of)",
                brier=b,
                log_loss=ll,
                baseline="expanding-window base rate",
                baseline_brier=bb,
                baseline_log_loss=bll,
                positives=sum(outs),
                brier_diff_se=se,
                effective_cases=n_eff,
            )
            if best_wf is None or nowcast_wf.skill > best_wf.skill:
                last_t, last_v = pts[-1]
                best, best_wf = est, nowcast_wf
                best_inputs = [
                    ObservedInput(
                        name=f"{series.series_id} change in {ref[0]}-{ref[1]:02d} (first {k} observation(s))",
                        value=round(est.details["driver_change"], 4),
                        unit="percent",
                        provenance=series.provenance_at(
                            last_t,
                            last_v,
                            note=f"average of the month's first {k} observation(s) vs prior month average",
                        ),
                    )
                ]
            else:
                self.limitations.append(
                    f"nowcast with {series.series_id} did not beat the trend model out of sample "
                    f"(Brier skill {nowcast_wf.skill:+.3f} vs {best_wf.skill:+.3f}); trend model kept"
                )
        return best, best_wf, best_inputs

    def _steps_ahead(self, last_period: datetime) -> int:
        obs = self.req.target.observable
        if obs is not None and obs.reference_period:
            y, m = (int(x) for x in obs.reference_period.split("-"))
        else:
            res = self.req.target.resolution_time
            y, m = (res.year, res.month - 1) if res.month > 1 else (res.year - 1, 12)
        steps = (y - last_period.year) * 12 + (m - last_period.month)
        if steps < 1:
            raise ValueError(f"reference period {y}-{m:02d} is already published (latest {last_period:%Y-%m})")
        return steps

    def _market_rows(self) -> list[MarketSnapshot]:
        return [m for m in self.g.markets if m.payload.status is not DataStatus.UNAVAILABLE]

    def _same_event(self, snap: MarketSnapshot) -> tuple[bool, str]:
        reasons = []
        ok = True
        t = self.req.target
        if snap.close_time is None:
            ok = False
            reasons.append("market close time unknown")
        elif abs((snap.close_time - t.resolution_time).total_seconds()) > 36 * 3600:
            ok = False
            reasons.append(
                f"market closes {snap.close_time.isoformat()} vs target resolution {t.resolution_time.isoformat()}"
            )
        if (
            snap.floor_strike is not None
            and self.threshold is not None
            and not math.isclose(snap.floor_strike, self.threshold, rel_tol=1e-4, abs_tol=1e-6)
        ):
            ok = False
            reasons.append(f"market strike {snap.floor_strike} ≠ target threshold {self.threshold}")
        if snap.strike_type and self.comparator:
            wanted = {">": "greater", ">=": "greater", "<": "less", "<=": "less"}[self.comparator]
            if wanted not in snap.strike_type:
                ok = False
                reasons.append(f"market strike type '{snap.strike_type}' vs comparator '{self.comparator}'")
        align = self.market_alignment.get(snap.market_id)
        if align is not None:
            a, verified = align
            if not a.same_variable or a.same_resolution_source is False or a.same_time is False:
                ok = False
                reasons.extend(a.mismatch_notes[:3] or ["rules text describes a different variable, source or time"])
            if not verified:
                reasons.append("model's rule quotation could not be verified; structural checks only")
        elif self.frame is None:
            reasons.append("rules comparison unavailable (no inference); structural checks only")
        cleaned = [r.strip().rstrip(".;").strip() for r in reasons if r.strip()]
        return ok, "; ".join(cleaned) if cleaned else "strike, comparator, close time and rules text match the target"

    def _prediction_market_scale(self) -> float:
        """½ for a market that settles on a different definition; × clip(log10(volume + 1)/4, 0.5, 1.5) for liquidity."""
        snap = self._pm_snapshot
        if snap is None:
            return 1.0
        same, _ = self._same_event(snap)
        liquidity = float(np.clip(math.log10((snap.volume or 0.0) + 1.0) / 4.0, 0.5, 1.5))
        return (1.0 if same else 0.5) * liquidity

    def _decision_market_same_event(self) -> bool:
        if self.req.decision is None:
            return False
        snap = next(
            (m for m in self._market_rows() if m.market_id.upper() == self.req.decision.market.market_id.upper()), None
        )
        return bool(snap and self._same_event(snap)[0])

    def _prediction_family(self) -> fam.EstimatorResult | None:
        if "prediction_markets" not in self.allowed:
            self._skip("prediction_market", "estimator", "not_applicable", "prediction_markets family not allowed")
            return None
        snaps = self._market_rows()
        if not snaps:
            if self.g.markets:
                raise ValueError("; ".join(f"{m.venue} {m.market_id}: {m.payload.error}" for m in self.g.markets))
            self._skip("prediction_market", "estimator", "not_applicable", "no market supplied")
            return None

        def time_gap_h(m: MarketSnapshot) -> float:
            if m.close_time is None:
                return float("inf")
            return abs((m.close_time - self.req.target.resolution_time).total_seconds()) / 3600

        usable = [m for m in snaps if time_gap_h(m) <= 36]
        if not usable:
            raise ValueError(
                "supplied market(s) resolve at a different time than the target, so their prices are not "
                "estimates of this event (kept as context only): "
                + "; ".join(
                    f"{m.venue} {m.market_id} closes {m.close_time.isoformat() if m.close_time else 'unknown'}"
                    for m in snaps
                )
            )
        ranked = sorted(usable, key=lambda m: (not self._same_event(m)[0], m.market_id))
        snap = ranked[0]
        self._pm_snapshot = snap
        same, reason = self._same_event(snap)
        result = fam.prediction_market(snap.yes_bid, snap.yes_ask, snap.last, same_event=same)
        prov = snap.payload.provenance(
            raw_field="yes_bid/yes_ask",
            raw_value=f"{snap.yes_bid}/{snap.yes_ask}",
            source_timestamp=snap.source_timestamp,
            document=snap.market_id,
        )
        inputs = [
            ObservedInput(
                name=f"{snap.venue} {snap.market_id} mid",
                value=result.details.get("mid"),
                unit="probability",
                provenance=prov,
            )
        ]
        row = self._row(
            "prediction_market",
            "estimator",
            "used",
            result.method,
            result.rationale + f" [{snap.venue} {snap.market_id}; same event: {same} — {reason}]",
            inputs=inputs,
        )
        self._set_estimator(row, result)
        return result

    def _prior_family(self) -> fam.EstimatorResult | None:
        prior = self.req.prior
        if prior is None:
            self._skip("prior", "estimator", "not_applicable", "no prior supplied")
            return None
        from thesislab.model.stats import logit

        result = fam.EstimatorResult(
            family="prior",
            logit_mean=logit(prior.probability),
            logit_sd=0.5,
            method="buyer-supplied prior; logit sd 0.5 declared",
            rationale=f"prior {prior.probability:.3f} from {prior.source} at {prior.timestamp.isoformat()}",
        )
        row = self._row("prior", "estimator", "used", result.method, result.rationale)
        self._set_estimator(row, result)
        return result

    def _funding_family(self) -> fam.AdjustmentResult | None:
        if "exchange" not in self.allowed or not self.g.funding:
            self._skip("funding_liquidity", "adjustment", "not_applicable", "no perpetual venues supplied")
            return None
        if not self._level_target() or self.comparator is None:
            self._skip("funding_liquidity", "adjustment", "not_applicable", "target is not a price level")
            return None
        results = []
        inputs = []
        errors = []
        for snap in self.g.funding:
            # never use an observation made after as_of: history is cut at as_of, and the venue's "current"
            # rate (which has no timestamp of its own) is used only if it was retrieved within 15 min of as_of
            history = [(t, r) for t, r in snap.history if t <= self.as_of]
            hist = [r for _, r in history]
            retrieved = snap.payload.retrieved_at
            ctx_fresh = retrieved is not None and retrieved <= self.as_of + timedelta(minutes=15)
            current: float | None = None
            ts: datetime | None = None
            if snap.current_rate is not None and ctx_fresh:
                current = snap.current_rate
            elif history:
                ts, current = history[-1]
            if history and (self.as_of - history[-1][0]) > timedelta(hours=max(2 * (snap.interval_hours or 8), 24)):
                self.limitations.append(
                    f"{snap.venue} {snap.symbol} funding history ends {history[-1][0]:%Y-%m-%d %H:%MZ}, "
                    f"{(self.as_of - history[-1][0]).total_seconds() / 3600:.0f} h before as_of"
                )
            if current is None or len(hist) < 10:
                errors.append(
                    f"{snap.venue} {snap.symbol}: funding {'missing' if current is None else 'history too short'}"
                    + (f" ({snap.payload.error})" if snap.payload.error else "")
                )
                continue
            try:
                results.append(fam.funding_adjustment(current, hist, self.comparator))
            except ValueError as exc:
                errors.append(f"{snap.venue} {snap.symbol}: {exc}")
                continue
            inputs.append(
                ObservedInput(
                    name=f"{snap.venue} {snap.symbol} funding rate",
                    value=current,
                    unit=f"rate per {snap.interval_hours or 'n/a'} h",
                    provenance=snap.payload.provenance(raw_field="funding", raw_value=current, source_timestamp=ts),
                )
            )
        if not results:
            raise ValueError("no usable funding data: " + "; ".join(errors))
        log_lr = float(np.mean([r.log_lr for r in results]))
        combined = fam.AdjustmentResult(
            family="funding_liquidity",
            log_lr=log_lr,
            log_lr_lo=min(r.log_lr_lo for r in results),
            log_lr_hi=max(r.log_lr_hi for r in results),
            method=results[0].method,
            rationale="; ".join(r.rationale for r in results),
        )
        if errors:
            self.limitations.append("funding venues skipped: " + "; ".join(errors))
        row = self._row("funding_liquidity", "adjustment", "used", combined.method, combined.rationale, inputs=inputs)
        self._set_adjustment(row, combined)
        return combined

    def _is_gas_target(self) -> bool:
        t = self.req.target
        text = " ".join(
            filter(
                None,
                [
                    t.description,
                    t.unit or "",
                    t.observable.series if t.observable else "",
                    self.req.context.physical_system or "",
                    self.req.question,
                ],
            )
        ).lower()
        return any(k in text for k in GAS_KEYWORDS)

    def _physical_family(self) -> fam.AdjustmentResult | None:
        if "physical" not in self.allowed:
            self._skip("physical_constraints", "adjustment", "not_applicable", "physical family not allowed")
            return None
        applies = (
            self.frame.physical_mechanism.applies if self.frame is not None else bool(self.req.context.physical_system)
        )
        if not applies:
            reason = self.frame.physical_mechanism.rationale if self.frame else "no physical system declared"
            self._skip("physical_constraints", "adjustment", "not_applicable", f"mechanism does not apply: {reason}")
            return None
        if not self._is_gas_target():
            self._skip(
                "physical_constraints",
                "adjustment",
                "not_applicable",
                "a mechanism may apply, but ThesisLab only has a declared physical model for natural-gas "
                "weather/storage targets; no physics applied",
            )
            return None
        if self.comparator is None:
            raise ValueError("target has no comparator")
        inputs: list[ObservedInput] = []
        hdd_anom, notes = self._hdd_anomaly(inputs)
        storage_surplus = None
        st = self.g.storage
        if st is not None and st.total_bcf and st.five_year_avg_bcf:
            storage_surplus = 100.0 * (st.total_bcf / st.five_year_avg_bcf - 1)
            inputs.append(
                ObservedInput(
                    name="working gas in storage (lower 48)",
                    value=st.total_bcf,
                    unit="Bcf",
                    provenance=st.payload.provenance(
                        raw_field="total lower 48", raw_value=st.total_bcf, source_timestamp=st.week_ending
                    ),
                )
            )
            inputs.append(
                ObservedInput(
                    name="5-year average for the same week",
                    value=st.five_year_avg_bcf,
                    unit="Bcf",
                    provenance=st.payload.provenance(
                        raw_field="calculated.5yr-avg", raw_value=st.five_year_avg_bcf, source_timestamp=st.week_ending
                    ),
                )
            )
        elif st is not None:
            notes.append(f"EIA storage unavailable ({st.payload.error})")
        result = fam.physical_adjustment(hdd_anom, storage_surplus, self.comparator)
        if notes:
            self.limitations.append("physical inputs: " + "; ".join(notes))
        row = self._row("physical_constraints", "adjustment", "used", result.method, result.rationale, inputs=inputs)
        row["details"] = result.details
        self._set_adjustment(row, result)
        return result

    def _hdd_anomaly(self, inputs: list[ObservedInput]) -> tuple[float | None, list[str]]:
        notes: list[str] = []
        total_f = total_n = 0.0
        weight_used = 0.0
        for pt in self.req.sources.noaa_points:
            fc = next((f for f in self.g.forecasts if f.name == pt.name), None)
            normals = self.g.normals.get(pt.ncei_station)
            if fc is None or not fc.periods:
                notes.append(f"{pt.name}: NOAA forecast unavailable")
                continue
            if normals is None or not normals.hdd_by_day:
                notes.append(f"{pt.name}: NCEI normals unavailable")
                continue
            daily = fam.hdd_from_forecast(fc.periods)
            forecast_days = set(daily)
            observed, cdo_payload = self.g.observed.get(pt.ncei_station, ({}, None))
            # observed days already inside the latest storage report would double count with the storage term
            cutoff = (
                self.g.storage.week_ending.strftime("%Y-%m-%d") if self.g.storage and self.g.storage.week_ending else ""
            )
            obs_days = {
                day: max(0.0, 65.0 - (hi + lo) / 2)
                for day, (hi, lo) in observed.items()
                if hi is not None and lo is not None and day not in daily and day > cutoff
            }
            if obs_days and cdo_payload is not None:
                o_days = [d for d in sorted(obs_days) if d[5:] in normals.hdd_by_day]
                if o_days:
                    o_sum = sum(obs_days[d] for d in o_days)
                    inputs.append(
                        ObservedInput(
                            name=f"{pt.name} observed HDD ({o_days[0]}→{o_days[-1]})",
                            value=round(o_sum, 1),
                            unit="°F-days",
                            provenance=cdo_payload.provenance(
                                raw_field="GHCND TMAX/TMIN",
                                raw_value=f"{len(o_days)} days",
                                note="HDD = max(0, 65 − (TMAX + TMIN)/2)",
                            ),
                        )
                    )
                    daily = {**{d: obs_days[d] for d in o_days}, **daily}
            elif cdo_payload is not None and cdo_payload.error:
                notes.append(f"{pt.name}: observed temperatures unavailable ({cdo_payload.error[:80]})")
            elif cdo_payload is not None and cutoff:
                notes.append(
                    f"{pt.name}: no GHCND observations published after the storage week ending {cutoff} "
                    "(GHCND lags about a week); forecast days only"
                )
            days = [d for d in sorted(daily) if d[5:] in normals.hdd_by_day]
            if not days:
                notes.append(f"{pt.name}: no overlapping forecast days")
                continue
            f_sum = sum(daily[d] for d in days)
            n_sum = sum(normals.hdd_by_day[d[5:]] for d in days)
            total_f += pt.weight * f_sum
            total_n += pt.weight * n_sum
            weight_used += pt.weight
            inputs.append(
                ObservedInput(
                    name=f"{pt.name} HDD {days[0]}→{days[-1]} "
                    f"({'forecast' if set(days) <= forecast_days else 'observed + forecast'})",
                    value=round(f_sum, 1),
                    unit="°F-days",
                    provenance=fc.payload.provenance(
                        raw_field="periods[].temperature",
                        raw_value=f"{len(days)} days",
                        note="HDD = max(0, 65 − (day high + night low)/2)",
                    ),
                )
            )
            inputs.append(
                ObservedInput(
                    name=f"{pt.name} normal HDD (1991-2020, same days)",
                    value=round(n_sum, 1),
                    unit="°F-days",
                    provenance=normals.payload.provenance(raw_field="DLY-HTDD-NORMAL", raw_value=f"{len(days)} days"),
                )
            )
        if weight_used == 0 or total_n <= 0:
            return None, notes
        return 100.0 * (total_f / total_n - 1), notes

    def _evidence_family(self, family: str) -> fam.AdjustmentResult | None:
        src_family = "company" if family == "company_industry" else "papers"
        allowed = src_family in self.allowed or (family == "literature" and "central_bank_research" in self.allowed)
        if not allowed:
            self._skip(family, "adjustment", "not_applicable", f"{src_family} family not allowed")
            return None
        items = [e for e in self.evidence if e.family == family]
        if not items:
            reason = "no relevant evidence extracted"
            if family == "company_industry" and not self.req.sources.glasser_queries:
                reason = "no company research query supplied"
            self._skip(family, "adjustment", "unavailable" if family == "literature" else "not_applicable", reason)
            return None
        directional = [e.log_likelihood_ratio for e in items if e.log_likelihood_ratio != 0.0]
        if not directional:
            neutral = sum(1 for e in items if e.direction == "neutral")
            result = fam.AdjustmentResult(
                family=family,
                log_lr=0.0,
                log_lr_lo=0.0,
                log_lr_hi=0.0,
                method="Σ graded log LRs with geometric discount 0.5^rank for correlated studies, capped at ±0.5",
                rationale=f"{len(items)} evidence item(s) considered ({neutral} neutral, "
                f"{len(items) - neutral} directional but grade D or unverified): no update (log LR 0)",
                details={"items": 0.0},
            )
            row = self._row(family, "adjustment", "used", result.method, result.rationale)
            self._set_adjustment(row, result)
            return result
        result = fam.combine_evidence(directional, family)
        row = self._row(
            family,
            "adjustment",
            "used",
            result.method,
            result.rationale + " from " + ", ".join(e.evidence_id for e in items if e.log_likelihood_ratio),
        )
        self._set_adjustment(row, result)
        return result

    def _set_estimator(self, row: dict[str, Any], result: fam.EstimatorResult) -> None:
        lo = sigmoid(result.logit_mean - 1.645 * result.logit_sd)
        hi = sigmoid(result.logit_mean + 1.645 * result.logit_sd)
        row["probability"] = ProbabilityRange(
            lower=round(lo, 4),
            median=round(sigmoid(result.logit_mean), 4),
            upper=round(hi, 4),
            level=0.9,
            width=round(hi - lo, 4),
            method="family logit-normal 90% interval",
            within_acceptable_uncertainty=(hi - lo) <= self.req.acceptable_uncertainty,
        )

    def _set_adjustment(self, row: dict[str, Any], result: fam.AdjustmentResult) -> None:
        row["log_likelihood_ratio"] = round(result.log_lr, 4)
        row["log_lr_range"] = (
            round(min(result.log_lr_lo, result.log_lr_hi), 4),
            round(max(result.log_lr_lo, result.log_lr_hi), 4),
        )

    def _family_results(self) -> list[SignalFamilyResult]:
        from thesislab.schemas import ALL_SIGNAL_FAMILIES

        out = []
        for name in ALL_SIGNAL_FAMILIES:
            row = self.family_rows.get(name)
            if row is None:
                continue
            wf = row.get("walk_forward")
            out.append(
                SignalFamilyResult(
                    family=name,  # type: ignore[arg-type]
                    role=row["role"],
                    status=row["status"],
                    probability=row["probability"],
                    log_likelihood_ratio=row["log_likelihood_ratio"],
                    log_lr_range=row["log_lr_range"],
                    weight=round(row["weight"], 4),
                    method=row["method"],
                    inputs=row["inputs"],
                    rationale=row["rationale"],
                    walk_forward=self._wf_summary(wf) if wf else None,
                    reason=row["reason"],
                )
            )
        return out

    @staticmethod
    def _wf_summary(w: WalkForwardResult) -> WalkForwardSummary:
        return WalkForwardSummary(
            family=w.family,
            n_cases=w.n_cases,
            window=w.window,
            brier=round(w.brier, 4),
            log_loss=round(w.log_loss, 4),
            baseline=w.baseline,
            baseline_brier=round(w.baseline_brier, 4),
            baseline_log_loss=round(w.baseline_log_loss, 4),
            brier_skill=round(w.skill, 4),
            positives=w.positives,
            effective_cases=round(w.effective_cases, 1),
            brier_difference=round(w.brier - w.baseline_brier, 4),
            brier_difference_se=round(w.brier_diff_se, 4) if math.isfinite(w.brier_diff_se) else None,
            skill_significant=w.significant,
        )

    # ------------------------------------------------------------------------------------------
    # posterior views
    # ------------------------------------------------------------------------------------------
    def _range(self, post: Posterior | None, method: str) -> ProbabilityRange | None:
        if post is None:
            return None
        return ProbabilityRange(
            lower=round(post.lower, 4),
            median=round(post.median, 4),
            upper=round(post.upper, 4),
            level=post.level,
            width=round(post.width, 4),
            method=method,
            within_acceptable_uncertainty=post.width <= self.req.acceptable_uncertainty,
        )

    def _ablation(
        self,
        estimators: list[fam.EstimatorResult],
        adjustments: list[fam.AdjustmentResult],
        weights: dict[str, float],
        post: Posterior,
        decision: PaperDecision,
        comparison: MarketComparison | None,
    ) -> list[AblationRow]:
        rows = []
        n = max(2000, self.req.options.n_simulations // 4)
        for out in ablate(estimators, adjustments, weights, level=post.level, n=n, seed=self.seed):
            if out.posterior is None:
                continue
            p = out.posterior
            alt_decision = self._decide(p, comparison, record=False)
            rows.append(
                AblationRow(
                    removed_family=out.removed,
                    median=round(p.median, 4),
                    lower=round(p.lower, 4),
                    upper=round(p.upper, 4),
                    width=round(p.width, 4),
                    width_change=round(p.width - post.width, 4),
                    decision=alt_decision.action,
                    decision_changed=alt_decision.action != decision.action,
                )
            )
        return rows

    def _sensitivity(
        self, estimators: list[fam.EstimatorResult], adjustments: list[fam.AdjustmentResult], weights: dict[str, float]
    ) -> list[SensitivityRow]:
        rows = []
        level = float(self.req.options.interval_level)
        n = max(2000, self.req.options.n_simulations // 4)
        for est in estimators:
            for factor in (0.5, 2.0):
                w = dict(weights)
                w[est.family] = w[est.family] * factor
                total = sum(w.values())
                w = {k: v / total for k, v in w.items()}
                p = simulate(estimators, adjustments, w, level=level, n=n, seed=self.seed)
                rows.append(
                    SensitivityRow(
                        parameter=f"weight[{est.family}]",
                        change=f"×{factor:g}",
                        median=round(p.median, 4),
                        lower=round(p.lower, 4),
                        upper=round(p.upper, 4),
                    )
                )
        for adj in adjustments:
            for factor in (0.0, 2.0):
                scaled = [
                    fam.AdjustmentResult(
                        a.family, a.log_lr * factor, a.log_lr_lo * factor, a.log_lr_hi * factor, a.method, a.rationale
                    )
                    if a.family == adj.family
                    else a
                    for a in adjustments
                ]
                p = simulate(estimators, scaled, weights, level=level, n=n, seed=self.seed)
                rows.append(
                    SensitivityRow(
                        parameter=f"log_lr[{adj.family}]",
                        change=f"×{factor:g}",
                        median=round(p.median, 4),
                        lower=round(p.lower, 4),
                        upper=round(p.upper, 4),
                    )
                )
        mm = next((e for e in estimators if e.family == "market_model"), None)
        series, freq = self._price_series()
        if mm is not None and series is not None and self.comparator and self.threshold is not None:
            prices = [v for _, v in series.upto(self.as_of)]
            strike = effective_threshold(self.threshold, self.comparator, self.req.target.rounding_decimals)
            for scale in (0.75, 1.25):
                alt = fam.market_model(
                    prices,
                    freq,
                    strike,
                    self.comparator,
                    self._market_horizon,
                    np.random.default_rng(self.seed),
                    vol_scale=scale,
                    obs_per_year=mm.details["observations_per_year"]
                    if series.source in ("yahoo", "hyperliquid")
                    else None,
                )
                swapped = [alt if e.family == "market_model" else e for e in estimators]
                p = simulate(swapped, adjustments, weights, level=level, n=n, seed=self.seed)
                rows.append(
                    SensitivityRow(
                        parameter="market_model volatility",
                        change=f"×{scale:g}",
                        median=round(p.median, 4),
                        lower=round(p.lower, 4),
                        upper=round(p.upper, 4),
                    )
                )
        return rows

    def _scenarios(self, post: Posterior) -> list[ScenarioNode]:
        driver = most_influential(post)
        if driver is None:
            return []
        branches = scenario_branches(post, driver)
        children = [
            ScenarioNode(
                node_id=f"S1.{i + 1}",
                label=f"{b.label} {driver.replace('_', ' ')}",
                condition=b.condition,
                branch_probability=round(b.probability, 4),
                event_probability=ProbabilityRange(
                    lower=round(b.lower, 4),
                    median=round(b.median, 4),
                    upper=round(b.upper, 4),
                    level=post.level,
                    width=round(b.upper - b.lower, 4),
                    method="posterior draws within the branch",
                    within_acceptable_uncertainty=(b.upper - b.lower) <= self.req.acceptable_uncertainty,
                ),
                driver=driver,
            )
            for i, b in enumerate(branches)
        ]
        root = ScenarioNode(
            node_id="S1",
            label="all simulated states",
            condition="unconditional posterior",
            branch_probability=1.0,
            event_probability=self._range(post, "posterior")
            or ProbabilityRange(
                lower=0, median=0, upper=0, level=post.level, width=0, method="", within_acceptable_uncertainty=False
            ),
            driver=driver,
            children=children,
        )
        return [root]

    # ------------------------------------------------------------------------------------------
    # market comparison and decision
    # ------------------------------------------------------------------------------------------
    def _decision_snapshot(self) -> MarketSnapshot | None:
        if self.req.decision is None:
            return None
        mid = self.req.decision.market.market_id.upper()
        return next((m for m in self.g.markets if m.market_id.upper() == mid), None)

    def _market_comparison(self, post: Posterior | None) -> MarketComparison | None:
        snap = self._decision_snapshot() or (self._market_rows()[0] if self._market_rows() else None)
        if snap is None or post is None or snap.payload.status is DataStatus.UNAVAILABLE:
            return None
        d = self.req.decision
        slippage = d.slippage if d else 0.01
        fee_model = d.fee_model if d else ("kalshi" if snap.venue == "kalshi" else "none")
        flat = d.flat_fee_per_contract if d else 0.0
        same, reason = self._same_event(snap)
        cost_yes = cost_no = None
        fee_yes = fee_no = 0.0
        if snap.yes_ask is not None and 0 < snap.yes_ask < 1:
            fee_yes = fee_per_contract(fee_model, snap.yes_ask, flat)
            cost_yes = snap.yes_ask + slippage + fee_yes
        if snap.yes_bid is not None and 0 < snap.yes_bid < 1:
            fee_no = fee_per_contract(fee_model, 1 - snap.yes_bid, flat)
            cost_no = (1 - snap.yes_bid) + slippage + fee_no
        quote = MarketQuote(
            venue=snap.venue,
            market_id=snap.market_id,
            title=snap.title,
            settlement_text=snap.settlement_text,
            same_event=same,
            same_event_reason=reason,
            yes_bid=snap.yes_bid,
            yes_ask=snap.yes_ask,
            mid=snap.mid,
            last=snap.last,
            volume=snap.volume,
            depth_at_ask=snap.depth_at_ask,
            close_time=snap.close_time,
            provenance=snap.payload.provenance(
                raw_field="yes_bid/yes_ask",
                raw_value=f"{snap.yes_bid}/{snap.yes_ask}",
                source_timestamp=snap.source_timestamp,
                document=snap.market_id,
            ),
        )
        return MarketComparison(
            market=quote,
            model_lower=round(post.lower, 4),
            model_median=round(post.median, 4),
            model_upper=round(post.upper, 4),
            fee_per_contract_yes=round(fee_yes, 4),
            fee_per_contract_no=round(fee_no, 4),
            slippage=slippage,
            cost_yes=round(cost_yes, 4) if cost_yes is not None else None,
            cost_no=round(cost_no, 4) if cost_no is not None else None,
            edge_yes_conservative=round(post.lower - cost_yes, 4) if cost_yes is not None else None,
            edge_no_conservative=round((1 - post.upper) - cost_no, 4) if cost_no is not None else None,
        )

    def _decide(
        self, post: Posterior | None, comparison: MarketComparison | None, *, record: bool = True
    ) -> PaperDecision:
        d = self.req.decision
        if d is None:
            return PaperDecision(action="no_position", reasons=["no paper decision was requested"])
        if post is None:
            return PaperDecision(
                action="no_position", reasons=["insufficient evidence: no probability could be formed"]
            )
        checks: list[ConstraintCheck] = []
        reasons: list[str] = []
        width_ok = post.width <= self.req.acceptable_uncertainty
        checks.append(
            ConstraintCheck(
                name="interval_width",
                passed=width_ok,
                detail=f"width {post.width:.3f} vs acceptable {self.req.acceptable_uncertainty:.3f}",
            )
        )
        deadline_ok = self.as_of <= self.req.decision_deadline
        checks.append(
            ConstraintCheck(
                name="decision_deadline",
                passed=deadline_ok,
                detail=f"as_of {self.as_of.isoformat()} vs deadline {self.req.decision_deadline.isoformat()}",
            )
        )
        if comparison is None:
            checks.append(ConstraintCheck(name="market_data", passed=False, detail="decision market unavailable"))
            return PaperDecision(action="no_position", reasons=["decision market data unavailable"], checks=checks)
        m = comparison.market
        checks.append(ConstraintCheck(name="same_event", passed=m.same_event, detail=m.same_event_reason))
        open_ok = m.close_time is None or m.close_time > self.as_of
        checks.append(
            ConstraintCheck(
                name="market_open",
                passed=open_ok,
                detail=f"closes {m.close_time.isoformat() if m.close_time else 'unknown'}",
            )
        )
        side, cost, p_cons, p_med, edge, depth = None, None, None, None, None, None
        if comparison.edge_yes_conservative is not None and comparison.edge_yes_conservative >= d.min_edge:
            side, cost, p_cons, p_med, edge, depth = (
                "buy_yes",
                comparison.cost_yes,
                post.lower,
                post.median,
                comparison.edge_yes_conservative,
                m.depth_at_ask,
            )
        elif comparison.edge_no_conservative is not None and comparison.edge_no_conservative >= d.min_edge:
            side, cost, p_cons, p_med, edge, depth = (
                "buy_no",
                comparison.cost_no,
                1 - post.upper,
                1 - post.median,
                comparison.edge_no_conservative,
                None,
            )
        best_edge = max(
            (x for x in (comparison.edge_yes_conservative, comparison.edge_no_conservative) if x is not None),
            default=None,
        )
        checks.append(
            ConstraintCheck(
                name="edge_after_costs",
                passed=side is not None,
                detail=f"best conservative edge {best_edge if best_edge is not None else 'n/a'} "
                f"vs required {d.min_edge}",
            )
        )
        evaluated = dict(sorted(self.walk_forward.items()))
        has_skill = any(w.significant for w in evaluated.values())
        detail = (
            ", ".join(
                f"{k} BSS {w.skill:+.3f} (Brier {w.brier:.4f} vs {w.baseline_brier:.4f}, difference "
                f"{w.brier - w.baseline_brier:+.4f} ± {w.brier_diff_se:.4f} SE over ~{w.effective_cases:.0f} "
                f"effective cases; {'significant' if w.significant else 'not significant'})"
                for k, w in evaluated.items()
            )
            or "no walk-forward evaluation available"
        )
        checks.append(
            ConstraintCheck(
                name="demonstrated_skill",
                passed=has_skill,
                detail=(
                    "a non-market estimator beats the base rate out of sample, beyond noise: "
                    if has_skill
                    else "no non-market estimator beats the base rate out of sample beyond noise (one-sided "
                    "Diebold–Mariano test at ~95%); ThesisLab does not trade against a market on unproven models: "
                )
                + detail,
            )
        )
        failed = [c for c in checks if not c.passed]
        if side is None or cost is None or p_cons is None or p_med is None or failed:
            reasons = [f"{c.name}: {c.detail}" for c in failed] or ["no side clears the required edge after costs"]
            return PaperDecision(
                action="no_position", venue=m.venue, market_id=m.market_id, reasons=reasons, checks=checks
            )
        sizing = size_position(
            p_cons,
            cost,
            capital=d.capital,
            kelly_multiplier=d.kelly_fraction,
            max_position_fraction=d.max_position_fraction,
            max_loss=d.max_loss,
            max_contracts=d.max_contracts,
            depth=depth,
        )
        contracts = sizing.contracts
        if contracts >= 1 and d.fee_model == "kalshi":
            price = m.yes_ask if side == "buy_yes" else (1 - (m.yes_bid or 0))
            exact_fee = kalshi_fee(price or 0.0, contracts)
            cost = (price or 0.0) + d.slippage + exact_fee / contracts
        ce = certainty_equivalent_gain(p_cons, cost, contracts, d.capital, d.risk_aversion)
        checks.append(
            ConstraintCheck(
                name="size_at_least_one",
                passed=contracts >= 1,
                detail=f"{contracts} contract(s); binding: {', '.join(sizing.binding)}",
            )
        )
        checks.append(
            ConstraintCheck(
                name="expected_utility",
                passed=ce > 0,
                detail=f"certainty-equivalent gain {ce:.2f} at the conservative probability",
            )
        )
        if contracts < 1 or ce <= 0:
            return PaperDecision(
                action="no_position",
                venue=m.venue,
                market_id=m.market_id,
                reasons=[f"{c.name}: {c.detail}" for c in checks if not c.passed],
                checks=checks,
                kelly_fraction_full=round(sizing.kelly_full, 4),
                probability_used=round(p_cons, 4),
            )
        ev_per = p_med - cost
        limit = m.yes_ask if side == "buy_yes" else (1 - m.yes_bid if m.yes_bid is not None else None)
        return PaperDecision(
            action=side,  # type: ignore[arg-type]
            venue=m.venue,
            market_id=m.market_id,
            contracts=contracts,
            limit_price=round(limit, 4) if limit is not None else None,
            cost=round(contracts * cost, 2),
            max_loss=round(contracts * cost, 2),
            expected_value=round(contracts * ev_per, 2),
            expected_value_per_contract=round(ev_per, 4),
            certainty_equivalent_gain=round(ce, 2),
            kelly_fraction_full=round(sizing.kelly_full, 4),
            kelly_fraction_applied=round(sizing.kelly_applied, 4),
            probability_used=round(p_cons, 4),
            reasons=[f"conservative edge {edge:.3f} ≥ required {d.min_edge}", f"sized by {', '.join(sizing.binding)}"],
            checks=checks,
        )

    # ------------------------------------------------------------------------------------------
    # dossier sections
    # ------------------------------------------------------------------------------------------
    def _model_assumptions_and_equations(self) -> None:
        model_eqs = [
            (
                "logit P = Σᵢ wᵢ·logit pᵢ + Σⱼ ℓⱼ",
                "posterior log-odds: weighted log pool of estimator families plus "
                "log likelihood ratios of adjustment families",
            ),
            (
                "wᵢ ∝ w₀ᵢ·clip(1 + 2·BSSᵢ, 0.1, 2)·sᵢ, w ~ Dirichlet(60·w)",
                "declared base weight × walk-forward Brier-skill multiplier (losses penalised twice as hard as gains "
                "are rewarded) × market scale sᵢ (prediction markets only: same-event factor × liquidity "
                "clip(log₁₀(volume+1)/4, 0.5, 1.5)), with Dirichlet weight uncertainty",
            ),
        ]
        used = {k for k, r in self.family_rows.items() if r["status"] == "used"}
        if "market_model" in used:
            model_eqs.append(
                (
                    "P(S_T > K) = Φ((ln(S₀/K) + (μ − σ²/2)τ) / (σ√τ))",
                    "lognormal price model from the last print, σ from EWMA(0.94) annualised at 252 sessions, "
                    "μ = 0.25 × trailing 30-period drift, τ = remaining trading sessions / 252"
                    if self.req.target.observable and self.req.target.observable.source == "yahoo"
                    else "lognormal price model from the last print; σ from EWMA(0.94) annualised at the series' "
                    "empirical observation rate, μ = 0.25 × trailing 30-period drift, τ in years",
                )
            )
        if "macro_model" in used:
            if "nowcast" in str(self.family_rows["macro_model"].get("method", "")):
                model_eqs.append(
                    (
                        "Δy_m = a + b·Δx_m + ε, ε ~ N(0, s²)",
                        "nowcast: the target's change regressed on the same-month change of a higher-frequency "
                        "driver; prediction-interval and parameter uncertainty sampled",
                    )
                )
            else:
                model_eqs.append(
                    ("x_{t+h} ~ N(mean(x_{t−5..t}), σ_ε²·h)", "next print equals the 6-period trend plus noise")
                )
        if "historical_analogues" in used:
            model_eqs.append(
                (
                    "p ~ Beta(k_eff + ½, n_eff − k_eff + ½), n_eff = n / h",
                    "base rate of the same relative move over the same horizon",
                )
            )
        if "physical_constraints" in used:
            model_eqs.append(
                (
                    "ℓ_phys = 0.25·(ΔHDD%/10) − 0.20·(storage surplus%/5), |ℓ| ≤ ln 1.5",
                    "weather-driven demand and storage tightness (sign flips for downside targets)",
                )
            )
        if {"literature", "company_industry"} & used:
            model_eqs.append(
                (
                    "ℓ_lit = Σ_r 0.5^r·sign·g(grade)·rel, |ℓ_lit| ≤ 0.5",
                    "graded evidence: A 0.20, B 0.12, C 0.05, D 0; relevance weights 1/0.6/0.3",
                )
            )
        if self.req.decision is not None:
            model_eqs.append(
                ("f* = (p − c)/(1 − c), f = min(k·f*, f_max)", "fractional Kelly at the conservative probability bound")
            )
            model_eqs.append(("CE = u⁻¹(p·u(W + n(1−c)) + (1−p)·u(W − n·c)) − W, u CRRA(γ)", "expected-utility check"))
        prefix = [
            Equation(equation_id=f"M{i + 1}", expression=e, meaning=m, kind="model")
            for i, (e, m) in enumerate(model_eqs)
        ]
        self.equations = prefix + self.equations
        model_assumptions = [
            (
                "model",
                "Signal families are conditionally independent given the target after declared weighting; "
                "correlated literature is discounted geometrically.",
            ),
            (
                "model",
                "Prediction markets are one prior among several, never ground truth; a market that resolves at a "
                "different time is context only, and one that settles on a different definition at the same time "
                "gets half weight and wider uncertainty; neither is ever traded.",
            ),
            (
                "model",
                "The probability range is the central credible interval of the Monte Carlo posterior, not a "
                "frequentist confidence interval.",
            ),
        ]
        if "market_model" in used:
            model_assumptions.append(
                (
                    "model",
                    "Prices follow a lognormal diffusion over the horizon; jumps and volatility "
                    "regime shifts are represented only through parameter uncertainty.",
                )
            )
        if (
            self.req.target.observable
            and self.req.target.resolution_source
            and self.req.target.observable.source == "binance"
        ):
            model_assumptions.append(
                (
                    "data",
                    "Binance BTCUSDT is used as a proxy for the resolution index; basis between "
                    "the two is not modelled.",
                )
            )
        if self.req.target.observable and self.req.target.observable.source == "yahoo":
            model_assumptions.append(
                (
                    "data",
                    "Yahoo regular session closes only. Model time counts NYSE closes, including early closes. Intraday moves and after-hours prints are excluded.",
                )
            )
        if self.req.target.rounding_decimals is not None:
            model_assumptions.append(
                (
                    "data",
                    f"The resolution source reports {self.req.target.rounding_decimals} "
                    "decimal(s); the threshold is applied to the unrounded value accordingly.",
                )
            )
        start = len(self.assumptions)
        self.assumptions = (
            [
                Assumption(assumption_id=f"A{i + 1}", text=t, kind=k)  # type: ignore[arg-type]
                for i, (k, t) in enumerate(model_assumptions)
            ]
            + [
                a.model_copy(update={"assumption_id": f"A{len(model_assumptions) + j + 1}"})
                for j, a in enumerate(self.assumptions[:start])
            ]
        )

    def _invalidation(
        self, post: Posterior | None, comparison: MarketComparison | None, decision: PaperDecision
    ) -> list[InvalidationCondition]:
        out: list[InvalidationCondition] = []
        # only a market that settles on the same event is a meaningful anchor; others are context only
        same_market = comparison if comparison is not None and comparison.market.same_event else None
        mm = self.family_rows.get("market_model")
        if post is not None and mm and mm["status"] == "used" and self.comparator and self.threshold is not None:
            det = mm.get("details", {})
            mid = same_market.market.mid if same_market is not None else None
            anchor = mid if mid is not None and 0 < mid < 1 else 0.5
            ratio = fam.strike_for_probability(
                det["spot"], det["sigma_annual"], det["mu_annual_shrunk"], det["tau_years"], self.comparator, anchor
            )
            if ratio is not None:
                level = ratio * det["strike"]
                # the view is invalidated when spot moves to where the market model alone agrees with the anchor
                more_likely_than_anchor = post.median > anchor
                upside_target = self.comparator in (">", ">=")
                cmp = "<" if more_likely_than_anchor == upside_target else ">"
                what = f"same-event market mid ({anchor:.3f})" if mid is not None else "a coin flip (0.500)"
                out.append(
                    InvalidationCondition(
                        condition_id="I1",
                        description=f"Spot crosses the level at which the market model alone gives {what}.",
                        metric=f"{self.req.target.observable.series if self.req.target.observable else 'spot'} price",
                        comparator=cmp,
                        threshold=round(level, 4),
                        current_value=round(det["spot"], 4),
                    )
                )
        if same_market is not None and post is not None:
            q = same_market.market
            min_edge = self.req.decision.min_edge if self.req.decision is not None else 0.0
            # per-contract frictions (fees + slippage) at the current quote
            fr_yes = same_market.cost_yes - q.yes_ask if same_market.cost_yes is not None and q.yes_ask else None
            fr_no = same_market.cost_no - (1 - q.yes_bid) if same_market.cost_no is not None and q.yes_bid else None
            rules: list[tuple[str, str, str, float, float | None]] = []
            if decision.action == "buy_yes" and fr_yes is not None:
                rules.append(
                    (
                        "The YES edge after costs falls below the required minimum.",
                        "yes_ask",
                        ">",
                        post.lower - min_edge - fr_yes,
                        q.yes_ask,
                    )
                )
            elif decision.action == "buy_no" and fr_no is not None:
                rules.append(
                    (
                        "The NO edge after costs falls below the required minimum.",
                        "yes_bid",
                        "<",
                        post.upper + min_edge + fr_no,
                        q.yes_bid,
                    )
                )
            else:
                if fr_yes is not None:
                    rules.append(
                        (
                            "A YES edge after costs opens: the ask falls far enough below the model's lower bound.",
                            "yes_ask",
                            "<",
                            post.lower - min_edge - fr_yes,
                            q.yes_ask,
                        )
                    )
                if fr_no is not None:
                    rules.append(
                        (
                            "A NO edge after costs opens: the bid rises far enough above the model's upper bound.",
                            "yes_bid",
                            ">",
                            post.upper + min_edge + fr_no,
                            q.yes_bid,
                        )
                    )
            for description, field_name, cmp, threshold, current in rules:
                out.append(
                    InvalidationCondition(
                        condition_id=f"I{len(out) + 1}",
                        description=description + " (current fees and slippage, required edge included)",
                        metric=f"{q.venue} {q.market_id} {field_name}",
                        comparator=cmp,  # type: ignore[arg-type]
                        threshold=round(threshold, 4),
                        current_value=current,
                    )
                )
        phys = self.family_rows.get("physical_constraints")
        if phys and phys["status"] == "used":
            hdd = phys.get("details", {}).get("hdd_anomaly_pct")
            if hdd is not None and hdd == hdd:
                out.append(
                    InvalidationCondition(
                        condition_id=f"I{len(out) + 1}",
                        description="The weighted NOAA heating-degree-day anomaly changes sign on the next forecast update.",
                        metric="weighted HDD anomaly (%)",
                        comparator="<" if hdd > 0 else ">",
                        threshold=0.0,
                        current_value=round(hdd, 2),
                    )
                )
        macro = self.family_rows.get("macro_model")
        if macro and macro["status"] == "used" and self.threshold is not None and self.comparator:
            out.append(
                InvalidationCondition(
                    condition_id=f"I{len(out) + 1}",
                    description="A revision or nowcast moves the trend across the effective threshold.",
                    metric="trend of the target series",
                    comparator=self.comparator,
                    threshold=round(
                        effective_threshold(self.threshold, self.comparator, self.req.target.rounding_decimals), 4
                    ),
                    current_value=None,
                )
            )
        return out

    def _triggers(self, comparison: MarketComparison | None) -> list[MonitoringTrigger]:
        out: list[MonitoringTrigger] = []
        if comparison is not None:
            out.append(
                MonitoringTrigger(
                    trigger_id="T1",
                    description="Re-run when the decision market quote moves materially.",
                    source=f"{comparison.market.venue} {comparison.market.market_id}",
                    metric="yes mid",
                    condition="|Δ mid| ≥ 0.05 since this dossier",
                    action="re-run ThesisLab; re-check edge after costs",
                )
            )
        if self.g.storage is not None:
            out.append(
                MonitoringTrigger(
                    trigger_id=f"T{len(out) + 1}",
                    description="New EIA Weekly Natural Gas Storage Report.",
                    source="EIA ir.eia.gov/ngs/wngsr.json",
                    metric="net change vs 5-year average",
                    condition="every Thursday 10:30 ET release",
                    action="update the physical family and re-run",
                )
            )
        if self.req.sources.noaa_points:
            out.append(
                MonitoringTrigger(
                    trigger_id=f"T{len(out) + 1}",
                    description="NOAA forecast update changes the weighted HDD anomaly.",
                    source="api.weather.gov",
                    metric="weighted HDD anomaly",
                    condition="|Δ| ≥ 5 percentage points",
                    action="re-run the physical family",
                )
            )
        obs = self.req.target.observable
        if obs is not None and obs.source in ("bls", "fred") and obs.transform != "level":
            out.append(
                MonitoringTrigger(
                    trigger_id=f"T{len(out) + 1}",
                    description="Scheduled data release or revision of the target series.",
                    source=f"{obs.source.upper()} {obs.series}",
                    metric=obs.transform,
                    condition="next release",
                    action="score the forecast record if it resolves; otherwise re-run",
                )
            )
        out.append(
            MonitoringTrigger(
                trigger_id=f"T{len(out) + 1}",
                description="Decision deadline approaching.",
                source="clock",
                metric="hours to decision deadline",
                condition="≤ 24 h",
                action="final re-run before the deadline",
            )
        )
        return out

    def _opposing(self, adjustments: list[fam.AdjustmentResult], post: Posterior | None) -> list[str]:
        if post is None:
            return []
        leaning_yes = post.median >= 0.5
        opp = [
            e
            for e in self.evidence
            if e.passage_verified and e.log_likelihood_ratio != 0 and ((e.log_likelihood_ratio < 0) == leaning_yes)
        ]
        opp.sort(key=lambda e: abs(e.log_likelihood_ratio), reverse=True)
        names = [e.evidence_id for e in opp[:3]]
        fam_opp = [a.family for a in adjustments if (a.log_lr < 0) == leaning_yes and a.log_lr != 0]
        for row_name, row in self.family_rows.items():
            prob = row.get("probability")
            if row["status"] == "used" and prob is not None and (prob.median < 0.5) == leaning_yes:
                fam_opp.append(row_name)
        return names + [f for f in dict.fromkeys(fam_opp) if f not in names]

    def _resolved_target(self) -> ResolvedTarget:
        t = self.req.target
        eff = (
            effective_threshold(self.threshold, self.comparator, t.rounding_decimals)
            if self.threshold is not None and self.comparator
            else None
        )
        return ResolvedTarget(
            kind=t.kind,
            description=t.description,
            observable=t.observable,
            comparator=self.comparator,
            threshold=self.threshold,
            effective_threshold=round(eff, 6) if eff is not None else None,
            unit=t.unit,
            resolution_time=t.resolution_time,
            resolution_source=self._resolution_source(),
            horizon_hours=round(self.horizon_hours, 2),
            filled_by_model=self.filled_by_model,
            ambiguities=self.ambiguities,
        )

    def _competing(self) -> list[str]:
        items = list(self.req.competing_hypotheses)
        if self.frame is not None:
            items += [f"(model-suggested) {h}" for h in self.frame.competing_hypotheses[:4] if h not in items]
        return items

    def _status(self, post: Posterior | None) -> ResultStatus:
        if post is None:
            self.ctx.notice(
                "critical",
                "insufficient_evidence",
                "No estimator family could produce a probability from the allowed sources; ThesisLab does "
                "not guess. Allow more source families or supply an observable or a market.",
            )
            return ResultStatus.INSUFFICIENT_EVIDENCE
        reports = self.ctx.gateway.reports
        has_other_papers = any(
            r.source in {"arxiv", "nber", "crossref"} and r.status is not DataStatus.UNAVAILABLE for r in reports
        )
        # OpenAlex and Semantic Scholar stand in for each other: one answering replaces the other.
        scholarly_ok = any(r.source in SCHOLARLY and r.status is not DataStatus.UNAVAILABLE for r in reports)
        degraded = any(
            r.status is DataStatus.UNAVAILABLE
            and not (r.source in SCHOLARLY and scholarly_ok)
            and not (self.ctx.chat and r.source in SCHOLARLY and has_other_papers)
            for r in reports
        )
        degraded = degraded or any(c.source is InferenceSource.UNAVAILABLE for c in self.ctx.engine.calls)
        if degraded:
            return ResultStatus.PARTIAL
        return ResultStatus.COMPLETE

    def _narrative(self, core: dict[str, Any], post: Posterior | None) -> Narrative:
        if post is None:
            return Narrative(
                text=None,
                source=InferenceSource.UNAVAILABLE,
                grounding="not_applicable",
                note="no probability was formed, so no narrative was written",
            )
        pr = core["prob_range"]
        decision: PaperDecision = core["decision"]
        facts: dict[str, Any] = {
            "question": self.req.question,
            "target": self._target_payload(),
            "probability_range": {
                "lower": pr.lower,
                "median": pr.median,
                "upper": pr.upper,
                "level": pr.level,
                "width": pr.width,
            },
            "horizon_hours": round(self.horizon_hours, 1),
            **(
                {
                    "model_horizon_sessions": self.family_rows.get("market_model", {})
                    .get("details", {})
                    .get("sessions_to_resolution")
                }
                if self.req.target.observable and self.req.target.observable.source == "yahoo"
                else {"model_horizon_hours_from_last_print": round(self._market_horizon, 1)}
            ),
            **(
                {
                    "context_only_excluded_from_posterior": [
                        {"name": i.name, "value": i.value, "unit": i.unit, "note": i.provenance.note}
                        for i in self._narrative_context()
                    ]
                }
                if self._narrative_context()
                else {}
            ),
            "family_details": {
                k: {
                    dk: (round(dv, 6) if isinstance(dv, float) and dv == dv else None)
                    for dk, dv in (r.get("details") or {}).items()
                }
                for k, r in sorted(self.family_rows.items())
                if r.get("details")
            },
            "walk_forward": [self._wf_summary(w).model_dump(mode="json") for w in self.walk_forward.values()],
            "acceptable_width": self.req.acceptable_uncertainty,
            "families": [
                {
                    "family": k,
                    "status": r["status"],
                    "weight": round(r["weight"], 3),
                    "probability_median": r["probability"].median if r["probability"] else None,
                    "log_lr": r["log_likelihood_ratio"],
                    "rationale": r["rationale"],
                    "reason": r["reason"],
                }
                for k, r in sorted(self.family_rows.items())
            ],
            "evidence": [
                {
                    "evidence_id": e.evidence_id,
                    "claim": e.claim,
                    "grade": e.grade,
                    "direction": e.direction,
                    "verified": e.passage_verified,
                    "source": e.citation.title,
                }
                for e in self.evidence
            ],
            "scenarios": [
                {
                    "node_id": c.node_id,
                    "label": c.label,
                    "branch_probability": c.branch_probability,
                    "median": c.event_probability.median,
                    "lower": c.event_probability.lower,
                    "upper": c.event_probability.upper,
                }
                for n in core["scenarios"]
                for c in [n, *n.children]
            ],
            "ablation": [r.model_dump(mode="json") for r in core["ablation"]],
            "decision": {"action": decision.action, "contracts": decision.contracts, "reasons": decision.reasons},
            "market": core["comparison"].model_dump(mode="json", exclude={"market": {"provenance"}})
            if core["comparison"]
            else None,
            "invalidation": [i.model_dump(mode="json") for i in core["invalidation"]],
            "forecast_lean": "YES" if pr.median >= 0.5 else "NO",
            "strongest_evidence_against_the_lean": core["opposing"],
        }
        grounded = run_grounded(
            self.engine,
            lambda feedback: narrative_task(facts, feedback),
            _narrative_texts,
            [*_fact_numbers(facts), float(self.req.options.interval_level) * 100],
        )
        narrative = grounded.narrative
        if narrative.text:
            known = {e.evidence_id for e in self.evidence} | {i.condition_id for i in core["invalidation"]}
            known |= _node_ids(core["scenarios"])
            unknown = sorted(set(_ID_PATTERN.findall(narrative.text)) - known)
            if unknown:
                return Narrative(
                    text=None,
                    source=narrative.source,
                    grounding="withheld",
                    note="the draft cited identifiers that are not in this dossier ("
                    + ", ".join(unknown)
                    + "); withheld rather than shown with unsupported references",
                )
        return narrative

    def _forecast_record(self, pr: ProbabilityRange, comparison: MarketComparison | None) -> ForecastRecord:
        t = self.req.target
        evidence_hash = content_hash(
            [e.model_dump(mode="json", exclude={"provenance", "inference_source"}) for e in self.evidence]
        )
        return ForecastRecord(
            forecast_id=f"tl-{short_hash({'input': self.input_sha, 'as_of': self.as_of.isoformat()}, 20)}",
            issued_at=self.as_of,
            question=self.req.question,
            resolution_definition=t.description,
            resolution_time=t.resolution_time,
            resolution_source=self._resolution_source(),
            lower=pr.lower,
            median=pr.median,
            upper=pr.upper,
            level=pr.level,
            scoring_probability=pr.median,
            market_probability_at_issue=comparison.market.mid if comparison else None,
            model_version=MODEL_VERSION,
            evidence_sha256=evidence_hash,
        )


_YEAR_PATTERN = re.compile(r"\b(?:19|20)\d{2}\b")


def _years(text: str | None) -> set[str]:
    return set(_YEAR_PATTERN.findall(text or ""))


_ID_PATTERN = re.compile(r"\b([EIS]\d+(?:\.\d+)*)\b")


def _node_ids(nodes: list[ScenarioNode]) -> set[str]:
    out: set[str] = set()
    for node in nodes:
        out.add(node.node_id)
        out |= _node_ids(node.children)
    return out


def _loose_in_source(passage: str, text: str, min_chars: int = 24) -> bool:
    """Lenient check for equation passages from PDF text, where math symbols are often mangled:
    compare only lowercase letters and digits."""
    needle = "".join(ch for ch in passage.lower() if ch.isalnum())
    if len(needle) < min_chars:
        return False
    hay = "".join(ch for ch in text.lower() if ch.isalnum())
    return needle in hay


def _fact_numbers(facts: Any) -> list[float]:
    """Numbers in the facts: numeric fields plus numbers written inside text fields (rationales, reasons)."""
    from snowbank_core.inference import find_numbers

    out = collect_numbers(facts)

    def walk(obj: Any) -> None:
        if isinstance(obj, str):
            out.extend(v for _, v, _ in find_numbers(obj))
            out.extend(v / 100 for _, v, suffix in find_numbers(obj) if suffix == "%")
        elif isinstance(obj, dict):
            for value in obj.values():
                walk(value)
        elif isinstance(obj, list | tuple):
            for value in obj:
                walk(value)

    walk(facts)
    return out


def _narrative_texts(out: NarrativeOutput) -> list[str | None]:
    return [
        out.executive_summary,
        *[s.explanation for s in out.scenario_explanations],
        out.opposing_evidence_summary,
        out.what_would_change_the_view,
    ]


def _doc_payload(d: Document) -> dict[str, Any]:
    return {
        "source_id": d.source_id,
        "title": d.title,
        "authors": d.authors[:6],
        "year": d.year,
        "published": d.published.date().isoformat() if d.published else None,
        "venue": d.venue,
        "text_basis": d.text_basis,
        "text": d.text[:16_000],
    }


def _number_in(value: float, text: str) -> bool:
    from snowbank_core.inference import find_numbers

    return any(math.isclose(v, value, rel_tol=1e-9, abs_tol=1e-9) for _, v, _ in find_numbers(text)) or (
        f"{value:g}" in text
    )


def horizon(as_of: datetime, resolution: datetime) -> timedelta:
    return resolution - as_of
