"""Patrón Estrategia: distintas formas de obtener el precio de un producto."""

from app.sources.alkosto_source import AlkostoSource
from app.sources.base import ListingRef, PriceQuote, PriceSource, PriceSourceError
from app.sources.factory import SourceFactory
from app.sources.html_source import HtmlJsonLdSource
from app.sources.simulated_source import SimulatedSource
from app.sources.vtex_source import VtexSource

__all__ = [
    "AlkostoSource",
    "HtmlJsonLdSource",
    "ListingRef",
    "PriceQuote",
    "PriceSource",
    "PriceSourceError",
    "SimulatedSource",
    "SourceFactory",
    "VtexSource",
]
