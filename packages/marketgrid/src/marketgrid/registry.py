"""Canonical instrument registry and deterministic symbol normalization.

Canonical instrument ids:

* ``BTC-USD:perp:riverbit-testnet`` · ``BTC-USDC:perp:1024ex-mainnet`` · ``BTC-USDT:spot:binance``
* ``BTC-USDT:perp:okx`` · ``BTC-USDT:index:okx`` · ``BTC-USD:oracle:chainlink-ethereum``
* ``event:kalshi:KXBTCD-26DEC1817-T44999.99`` · ``event:polymarket:1234567`` · ``event:1024ex-mainnet:28357``
* ``agent:agentverse:agent1q...`` · ``dataset:glasser:<provider><endpoint>``

The model may *propose* mappings for free text; only mappings that land on these ids (and on
instruments that a venue actually lists) are used.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from snowbank_core.marketdata import yahoo

from marketgrid.schemas import InstrumentKind, Network, Venue


@dataclass(frozen=True)
class Asset:
    symbol: str
    name: str
    aliases: frozenset[str]
    asset_class: str = "crypto"  # crypto | equity
    kalshi_series: tuple[str, ...] = ()
    polymarket_name: str | None = None
    chainlink_feed: str | None = None  # Ethereum mainnet aggregator proxy
    exchange: str | None = None  # listing exchange for equities (Google Finance style SYMBOL:EXCHANGE)


ASSETS: dict[str, Asset] = {
    a.symbol: a
    for a in [
        Asset(
            "BTC",
            "Bitcoin",
            frozenset({"btc", "bitcoin", "xbt", "₿", "btcusd", "btcusdt", "btc-usd"}),
            kalshi_series=("KXBTCD",),
            polymarket_name="bitcoin",
            chainlink_feed="0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c",
        ),
        Asset(
            "ETH",
            "Ethereum",
            frozenset({"eth", "ethereum", "ether", "ethusd", "ethusdt", "eth-usd"}),
            kalshi_series=("KXETHD",),
            polymarket_name="ethereum",
            chainlink_feed="0x5f4eC3Df9cbd43714FE2740f5E3616155c5b8419",
        ),
        Asset("SOL", "Solana", frozenset({"sol", "solana"}), kalshi_series=("KXSOLD",), polymarket_name="solana"),
        Asset("XRP", "XRP", frozenset({"xrp", "ripple"}), polymarket_name="xrp"),
        Asset("BNB", "BNB", frozenset({"bnb", "binance coin"})),
        Asset("DOGE", "Dogecoin", frozenset({"doge", "dogecoin"})),
        Asset("ADA", "Cardano", frozenset({"ada", "cardano"})),
        Asset("AVAX", "Avalanche", frozenset({"avax", "avalanche"})),
        Asset("LINK", "Chainlink", frozenset({"link", "chainlink token"})),
        Asset("LTC", "Litecoin", frozenset({"ltc", "litecoin"})),
        Asset("DOT", "Polkadot", frozenset({"dot", "polkadot"})),
        Asset("TRX", "TRON", frozenset({"trx", "tron"})),
        Asset("SUI", "Sui", frozenset({"sui"})),
        Asset("ARB", "Arbitrum", frozenset({"arb", "arbitrum"})),
        Asset("OP", "Optimism", frozenset({"op", "optimism"})),
        Asset("AAVE", "Aave", frozenset({"aave"})),
        Asset("UNI", "Uniswap", frozenset({"uni", "uniswap"})),
        Asset("NEAR", "NEAR", frozenset({"near"})),
        Asset("NVDA", "NVIDIA", frozenset({"nvda", "nvidia"}), asset_class="equity", exchange="NASDAQ"),
        Asset("AAPL", "Apple", frozenset({"aapl", "apple"}), asset_class="equity", exchange="NASDAQ"),
        Asset("AMD", "AMD", frozenset({"amd"}), asset_class="equity", exchange="NASDAQ"),
    ]
}

# The base vocabulary stays stable for recorded requests. Supply the more specialized
# vocabulary to the language parser when the question or structured fields call for it.
BASE_ASSETS = frozenset(ASSETS)
ASSETS["FET"] = Asset(
    "FET",
    "Artificial Superintelligence Alliance",
    frozenset({"fet", "fetch.ai", "artificial superintelligence alliance"}),
)
ASSETS["HYPE"] = Asset("HYPE", "Hyperliquid token", frozenset({"hype"}))
for _ticker, _name in yahoo.US_SYMBOLS.items():
    ASSETS.setdefault(_ticker, Asset(_ticker, _name, frozenset({_name.lower()}), asset_class="equity"))

_ALIAS_INDEX: dict[str, str] = {}
for _asset in ASSETS.values():
    _ALIAS_INDEX[_asset.symbol.lower()] = _asset.symbol
    for _alias in _asset.aliases:
        _ALIAS_INDEX[_alias] = _asset.symbol

VENUE_ALIASES: dict[str, Venue] = {
    "riverbit": Venue.RIVERBIT,
    "river bit": Venue.RIVERBIT,
    "1024ex": Venue.EX1024,
    "1024 ex": Venue.EX1024,
    "1024": Venue.EX1024,
    "kalshi": Venue.KALSHI,
    "polymarket": Venue.POLYMARKET,
    "poly": Venue.POLYMARKET,
    "binance": Venue.BINANCE,
    "okx": Venue.OKX,
    "chainlink": Venue.CHAINLINK,
    "agentverse": Venue.AGENTVERSE,
    "glasser": Venue.GLASSER,
    "hyperliquid": Venue.HYPERLIQUID,
    "coinbase": Venue.COINBASE,
    "kraken": Venue.KRAKEN,
    "deribit": Venue.DERIBIT,
    "yahoo": Venue.YAHOO,
    "edgar": Venue.EDGAR,
    "coingecko": Venue.COINGECKO,
    "defillama": Venue.DEFILLAMA,
    "fear and greed": Venue.FEAR_GREED,
}

# Venues that host an instrument kind, with the networks they expose.
VENUE_KINDS: dict[Venue, dict[InstrumentKind, tuple[Network | None, ...]]] = {
    Venue.RIVERBIT: {InstrumentKind.PERPETUAL: (Network.TESTNET,)},
    Venue.EX1024: {
        InstrumentKind.PERPETUAL: (Network.MAINNET, Network.TESTNET),
        InstrumentKind.EVENT_CONTRACT: (Network.MAINNET, Network.TESTNET),
    },
    Venue.BINANCE: {InstrumentKind.SPOT: (Network.MAINNET,)},
    Venue.OKX: {InstrumentKind.PERPETUAL: (Network.MAINNET,), InstrumentKind.INDEX: (Network.MAINNET,)},
    Venue.CHAINLINK: {InstrumentKind.ORACLE: (Network.MAINNET,)},
    Venue.KALSHI: {InstrumentKind.EVENT_CONTRACT: (Network.MAINNET,)},
    Venue.POLYMARKET: {InstrumentKind.EVENT_CONTRACT: (Network.MAINNET,)},
    Venue.AGENTVERSE: {InstrumentKind.AGENT: (Network.MAINNET,)},
    Venue.GLASSER: {InstrumentKind.DATASET: (None,)},
    Venue.HYPERLIQUID: {InstrumentKind.PERPETUAL: (Network.MAINNET,)},
    Venue.COINBASE: {InstrumentKind.SPOT: (Network.MAINNET,)},
    Venue.KRAKEN: {InstrumentKind.SPOT: (Network.MAINNET,)},
    Venue.DERIBIT: {InstrumentKind.INDEX: (Network.MAINNET,)},
    Venue.YAHOO: {InstrumentKind.DATASET: (None,)},
    Venue.EDGAR: {InstrumentKind.DATASET: (None,)},
    Venue.COINGECKO: {InstrumentKind.DATASET: (None,)},
    Venue.DEFILLAMA: {InstrumentKind.DATASET: (None,)},
    Venue.FEAR_GREED: {InstrumentKind.DATASET: (None,)},
}


def canonical_asset(token: str | None) -> str | None:
    """Map 'bitcoin', 'XBT', 'btcusdt' ... to 'BTC'. Unknown tokens return None."""
    if not token:
        return None
    t = token.strip().lower()
    if t in _ALIAS_INDEX:
        return _ALIAS_INDEX[t]
    stripped = re.sub(r"[-_/ ]?(usdt|usdc|usd|perp|swap)$", "", t)
    stripped = re.sub(r"[-_/ ]?(usdt|usdc|usd)$", "", stripped)
    return _ALIAS_INDEX.get(stripped)


# Tickers that are also common English words only count when written in upper case.
_WORD_TICKERS = {"near", "link", "uni", "sui", "dot", "op", "amd", "coin", "meta", "hood", "spy", "mu", "hype"}


def assets_in_text(text: str) -> list[str]:
    """Deterministic asset detection (used when model parsing is unavailable), by first mention."""
    hits: dict[str, int] = {}
    lowered = text.lower()
    for alias, symbol in _ALIAS_INDEX.items():
        if alias in _WORD_TICKERS or len(alias) <= 2:
            match = re.search(rf"(?<![A-Za-z0-9]){re.escape(alias.upper())}(?![A-Za-z0-9])", text)
        else:
            match = re.search(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])", lowered)
        if match and (symbol not in hits or match.start() < hits[symbol]):
            hits[symbol] = match.start()
    return [sym for sym, _ in sorted(hits.items(), key=lambda kv: kv[1])]


def venues_in_text(text: str) -> list[Venue]:
    lowered = text.lower()
    out: list[Venue] = []
    for alias, venue in VENUE_ALIASES.items():
        if alias == "1024":
            hit = re.search(r"\b1024(?:ex)?\b", lowered) is not None
        elif alias == "poly":
            hit = re.search(r"\bpoly\b", lowered) is not None
        else:
            hit = alias in lowered
        if hit and venue not in out:
            out.append(venue)
    return out


@dataclass
class VenueSymbol:
    venue: Venue
    kind: InstrumentKind
    network: Network | None
    venue_symbol: str
    asset: str | None
    quote: str | None
    instrument_id: str
    notes: list[str] = field(default_factory=list)


def _net(network: Network | None) -> str:
    return f"-{network.value}" if network else ""


def perp_symbol(venue: Venue, asset: str, network: Network | None) -> VenueSymbol | None:
    if venue is Venue.RIVERBIT:
        return VenueSymbol(
            venue,
            InstrumentKind.PERPETUAL,
            Network.TESTNET,
            asset,
            asset,
            "USD",
            f"{asset}-USD:perp:riverbit-testnet",
            ["Riverbit quotes testnet perps against collateral token 0; the token is not named in public docs"],
        )
    if venue is Venue.EX1024:
        net = network or Network.MAINNET
        return VenueSymbol(
            venue, InstrumentKind.PERPETUAL, net, f"{asset}-USDC", asset, "USDC", f"{asset}-USDC:perp:1024ex{_net(net)}"
        )
    if venue is Venue.OKX:
        return VenueSymbol(
            venue,
            InstrumentKind.PERPETUAL,
            Network.MAINNET,
            f"{asset}-USDT-SWAP",
            asset,
            "USDT",
            f"{asset}-USDT:perp:okx",
        )
    return None


def spot_symbol(asset: str) -> VenueSymbol:
    return VenueSymbol(
        Venue.BINANCE, InstrumentKind.SPOT, Network.MAINNET, f"{asset}USDT", asset, "USDT", f"{asset}-USDT:spot:binance"
    )


def okx_index_symbol(asset: str) -> VenueSymbol:
    return VenueSymbol(
        Venue.OKX, InstrumentKind.INDEX, Network.MAINNET, f"{asset}-USDT", asset, "USDT", f"{asset}-USDT:index:okx"
    )


def oracle_symbol(asset: str) -> VenueSymbol | None:
    info = ASSETS.get(asset)
    if info is None or not info.chainlink_feed:
        return None
    return VenueSymbol(
        Venue.CHAINLINK,
        InstrumentKind.ORACLE,
        Network.MAINNET,
        info.chainlink_feed,
        asset,
        "USD",
        f"{asset}-USD:oracle:chainlink-ethereum",
    )


def event_id(venue: Venue, contract_id: str, network: Network | None = None) -> str:
    suffix = f"-{network.value}" if venue is Venue.EX1024 and network else ""
    return f"event:{venue.value}{suffix}:{contract_id}"


def agent_id(address: str) -> str:
    return f"agent:agentverse:{address}"


def parse_explicit_symbol(venue: Venue, symbol: str) -> tuple[InstrumentKind, str | None]:
    """Infer kind and asset from a venue-native symbol (no network access)."""
    s = symbol.strip()
    if venue is Venue.KALSHI:
        series = s.split("-")[0].upper()
        asset = next((a.symbol for a in ASSETS.values() if series in a.kalshi_series), None)
        return InstrumentKind.EVENT_CONTRACT, asset
    if venue is Venue.POLYMARKET:
        lowered = s.lower()
        asset = next(
            (a.symbol for a in ASSETS.values() if a.polymarket_name and lowered.startswith(a.polymarket_name)),
            None,
        )
        return InstrumentKind.EVENT_CONTRACT, asset
    if venue is Venue.EX1024:
        if s.isdigit() or not re.fullmatch(r"[A-Za-z0-9]+-USDC", s):
            return InstrumentKind.EVENT_CONTRACT, None
        return InstrumentKind.PERPETUAL, canonical_asset(s.split("-")[0])
    if venue in (Venue.BINANCE, Venue.COINBASE, Venue.KRAKEN):
        return InstrumentKind.SPOT, canonical_asset(s.upper().replace("XDGUSD", "DOGEUSD"))
    if venue is Venue.HYPERLIQUID:
        asset = canonical_asset(s.upper().removeprefix("XYZ:"))
        if s.upper().startswith("XYZ:") and asset not in yahoo.US_STOCKS:
            return InstrumentKind.PERPETUAL, None
        return InstrumentKind.PERPETUAL, asset
    if venue is Venue.DERIBIT:
        return InstrumentKind.INDEX, canonical_asset(s)
    if venue is Venue.GLASSER:
        ticker, separator, exchange = s.upper().partition(":")
        asset = canonical_asset(ticker)
        if not asset or (asset not in yahoo.US_STOCKS and asset not in yahoo.US_FUNDS):
            return InstrumentKind.DATASET, None
        if separator and exchange != ASSETS[asset].exchange:
            return InstrumentKind.DATASET, None
        return InstrumentKind.DATASET, asset
    if venue is Venue.YAHOO:
        asset = canonical_asset(s)
        if asset is None and re.fullmatch(r"\^?[A-Z]{1,6}(?:[.-][A-Z])?", s.upper()):
            asset = s.upper()
        return InstrumentKind.DATASET, asset
    if venue is Venue.EDGAR:
        return InstrumentKind.DATASET, canonical_asset(s)
    if venue is Venue.OKX:
        kind = InstrumentKind.PERPETUAL if s.upper().endswith("-SWAP") else InstrumentKind.INDEX
        return kind, canonical_asset(s.split("-")[0])
    if venue is Venue.RIVERBIT:
        return InstrumentKind.PERPETUAL, canonical_asset(s)
    if venue is Venue.CHAINLINK:
        return InstrumentKind.ORACLE, canonical_asset(s.split("/")[0])
    if venue is Venue.AGENTVERSE:
        return InstrumentKind.AGENT, None
    return InstrumentKind.DATASET, None


_SOURCE_CANON = [
    (
        re.compile(r"ethusd_rti|ether(eum)? real[- ]time index|cf\s*benchmarks.{0,40}ether", re.I),
        "CF Benchmarks ETHUSD_RTI",
    ),
    (re.compile(r"cf\s*benchmarks|brti|bitcoin real[- ]time index", re.I), "CF Benchmarks BRTI"),
    (re.compile(r"binance.*btc[\s_/-]*usdt|btc[\s_/-]*usdt.*binance", re.I), "Binance BTC/USDT"),
    (re.compile(r"binance.*eth[\s_/-]*usdt|eth[\s_/-]*usdt.*binance", re.I), "Binance ETH/USDT"),
    (re.compile(r"\bbinance\b", re.I), "Binance"),
    (re.compile(r"coinbase", re.I), "Coinbase"),
    (re.compile(r"chainlink", re.I), "Chainlink"),
    (re.compile(r"pyth", re.I), "Pyth"),
    (re.compile(r"arkham", re.I), "Arkham Intel"),
    (re.compile(r"\buma\b", re.I), "UMA optimistic oracle"),
]


def canonical_source(text: str | None) -> str | None:
    """Normalise settlement-source names so different spellings compare equal."""
    if not text:
        return None
    for pattern, name in _SOURCE_CANON:
        if pattern.search(text):
            return name
    return re.sub(r"\s+", " ", text.strip())[:120]
