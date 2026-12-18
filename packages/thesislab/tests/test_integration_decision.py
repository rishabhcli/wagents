"""Integration tests: the paper-decision path over the recorded CPI market, with constructed posteriors and
walk-forward results (real objects, no mocks) so that the position-taking branch is exercised even though no
recorded example clears every check."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pytest
from snowbank_core.config import InferenceMode
from snowbank_core.testing import make_settings
from thesislab.model.combine import Posterior
from thesislab.model.decision import kalshi_fee
from thesislab.model.stats import quantiles
from thesislab.model.walkforward import WalkForwardResult
from thesislab.pipeline import Pipeline
from thesislab.service import ThesisLabService
from tl_helpers import load_request

pytestmark = pytest.mark.integration


def posterior(lo: float, hi: float, n: int = 20_000) -> Posterior:
    samples = np.random.default_rng(0).uniform(lo, hi, n)
    lower, median, upper = quantiles(samples, 0.9)
    return Posterior(samples=samples, lower=lower, median=median, upper=upper, level=0.9, weights={})


def skilled(significant: bool) -> WalkForwardResult:
    return WalkForwardResult(
        family="macro_model",
        n_cases=80,
        window="test",
        brier=0.03,
        log_loss=0.12,
        baseline="expanding-window base rate",
        baseline_brier=0.08,
        baseline_log_loss=0.28,
        positives=70,
        brier_diff_se=0.005 if significant else 0.05,
        effective_cases=80.0,
    )


@pytest.fixture
def pipeline(tmp_path: Path) -> Iterator[Pipeline]:
    service = ThesisLabService(make_settings(tmp_path, inference_mode=InferenceMode.OFF), audit=False)
    request = service.parse_request(load_request("macro_cpi_kalshi"))
    ctx = service.new_context(None)
    p = Pipeline(request, ctx, input_sha=service.request_hash(request))
    p.run()  # populates markets, families and walk-forward from the recorded payloads
    yield p
    ctx.close()


def test_position_when_every_check_passes(pipeline: Pipeline) -> None:
    pipeline.walk_forward = {"macro_model": skilled(True)}
    post = posterior(0.62, 0.70)
    comparison = pipeline._market_comparison(post)
    assert comparison is not None and comparison.market.same_event
    decision = pipeline._decide(post, comparison)
    assert decision.action == "buy_yes", decision.reasons
    assert decision.execution == "paper" and decision.contracts > 0
    assert all(c.passed for c in decision.checks)
    ask = comparison.market.yes_ask
    assert ask is not None and decision.limit_price == ask
    # sizing respects every declared limit
    req = pipeline.req.decision
    assert req is not None and decision.cost is not None and decision.max_loss is not None
    assert decision.cost <= req.capital * req.max_position_fraction + 1e-9
    assert req.max_loss is None or decision.cost <= req.max_loss + 1e-9
    depth = comparison.market.depth_at_ask
    assert depth is None or decision.contracts <= depth
    # expected value and the risk-averse certainty equivalent are positive at the conservative bound
    assert decision.expected_value is not None and decision.expected_value > 0
    assert decision.certainty_equivalent_gain is not None and decision.certainty_equivalent_gain > 0
    # fees follow Kalshi's published formula on the whole order
    assert kalshi_fee(ask, decision.contracts) <= decision.cost


def test_no_position_without_significant_skill(pipeline: Pipeline) -> None:
    pipeline.walk_forward = {"macro_model": skilled(False)}
    post = posterior(0.62, 0.70)
    decision = pipeline._decide(post, pipeline._market_comparison(post))
    assert decision.action == "no_position"
    assert [c.name for c in decision.checks if not c.passed] == ["demonstrated_skill"]


def test_no_position_when_the_interval_is_too_wide(pipeline: Pipeline) -> None:
    pipeline.walk_forward = {"macro_model": skilled(True)}
    post = posterior(0.50, 0.99)  # width ≈ 0.44 > acceptable 0.35
    decision = pipeline._decide(post, pipeline._market_comparison(post))
    assert decision.action == "no_position"
    assert "interval_width" in [c.name for c in decision.checks if not c.passed]


def test_buy_no_when_the_model_sits_below_the_market(pipeline: Pipeline) -> None:
    pipeline.walk_forward = {"macro_model": skilled(True)}
    post = posterior(0.25, 0.33)
    decision = pipeline._decide(post, pipeline._market_comparison(post))
    assert decision.action == "buy_no", decision.reasons
    assert decision.contracts > 0 and decision.probability_used is not None
    assert decision.probability_used == pytest.approx(1 - post.upper, abs=1e-4)


def test_invalidation_rules_follow_the_decision(pipeline: Pipeline) -> None:
    pipeline.walk_forward = {"macro_model": skilled(True)}
    post = posterior(0.62, 0.70)
    comparison = pipeline._market_comparison(post)
    decision = pipeline._decide(post, comparison)
    rules = pipeline._invalidation(post, comparison, decision)
    ask_rules = [r for r in rules if r.metric.endswith("yes_ask")]
    assert len(ask_rules) == 1 and ask_rules[0].comparator == ">"
    assert ask_rules[0].threshold < post.lower  # the edge disappears before the ask reaches the lower bound
