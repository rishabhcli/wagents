"""Venue adapters. Each returns an :class:`AdapterResult` and never raises for missing data."""

from __future__ import annotations

from snowbank_core.runtime import RunContext

from positionforge.adapters import binance, ex1024, kalshi, polymarket, public, riverbit
from positionforge.adapters.common import AdapterResult, default_fee_model, unavailable_snapshot
from positionforge.schemas import InstrumentKind, InstrumentRef, Venue


def infer_kind(ref: InstrumentRef) -> InstrumentKind:
    if ref.kind is not None:
        return ref.kind
    if ref.venue in (Venue.RIVERBIT_TESTNET, Venue.HYPERLIQUID):
        return InstrumentKind.PERPETUAL
    if ref.venue in public.REFERENCE_VENUES:
        return InstrumentKind.REFERENCE
    if ref.venue in (Venue.EX1024_TESTNET, Venue.EX1024_MAINNET):
        return InstrumentKind.PERPETUAL if ex1024.is_perp_symbol(ref.symbol) else InstrumentKind.BINARY
    return InstrumentKind.BINARY


def load_instrument(ctx: RunContext, ref: InstrumentRef) -> AdapterResult:
    """Load one instrument; a payload that does not match the venue's documented shape makes it unavailable."""
    try:
        return _load(ctx, ref)
    except (TypeError, ValueError, AttributeError, KeyError, IndexError) as exc:
        kind = infer_kind(ref)
        issue = f"malformed {ref.venue.value} payload for {ref.symbol}: {type(exc).__name__}: {str(exc)[:160]}"
        return AdapterResult(snapshot=unavailable_snapshot(ref, kind, issue, default_fee_model(ref.venue, kind)))


def _load(ctx: RunContext, ref: InstrumentRef) -> AdapterResult:
    if ref.venue is Venue.RIVERBIT_TESTNET:
        return riverbit.load(ctx, ref)
    if ref.venue in (Venue.EX1024_TESTNET, Venue.EX1024_MAINNET):
        return ex1024.load(ctx, ref)
    if ref.venue is Venue.KALSHI:
        return kalshi.load(ctx, ref)
    if ref.venue is Venue.POLYMARKET:
        return polymarket.load(ctx, ref)
    if ref.venue is Venue.HYPERLIQUID:
        return public.perp(ctx, ref)
    if ref.venue is Venue.BINANCE:
        return binance.load(ctx, ref)
    return public.reference(ctx, ref)


__all__ = ["AdapterResult", "infer_kind", "load_instrument"]
