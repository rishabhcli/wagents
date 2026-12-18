"""Snowbank core: shared infrastructure for the MarketGrid, ThesisLab and PositionForge agents.

Only cross-cutting concerns live here (schemas, provenance, inference, caching, audit,
transport). Each product keeps its own domain logic in its own package.
"""

__version__ = "0.1.0"
