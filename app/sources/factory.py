"""Fábrica que crea la estrategia de precios adecuada para cada tienda."""

from app.sources.alkosto_source import AlkostoSource
from app.sources.base import PriceSource
from app.sources.html_source import HtmlJsonLdSource
from app.sources.simulated_source import SimulatedSource
from app.sources.vtex_source import VtexSource


class SourceFactory:
    """Crea (y reutiliza) una fuente de precios según el ``source_type`` de la tienda."""

    SUPPORTED_TYPES = ("vtex", "alkosto", "html", "simulated")

    def __init__(self, user_agent: str, timeout: float = 20):
        self.user_agent = user_agent
        self.timeout = timeout
        self._cache: dict[tuple[str, str], PriceSource] = {}

    def create(self, source_type: str, base_url: str = "") -> PriceSource:
        key = (source_type, base_url)
        if key not in self._cache:
            self._cache[key] = self._build(source_type, base_url)
        return self._cache[key]

    def _build(self, source_type: str, base_url: str) -> PriceSource:
        if source_type == "vtex":
            return VtexSource(base_url, self.user_agent, self.timeout)
        if source_type == "alkosto":
            return AlkostoSource(base_url, self.user_agent, self.timeout)
        if source_type == "html":
            return HtmlJsonLdSource(self.user_agent, self.timeout)
        if source_type == "simulated":
            return SimulatedSource()
        raise ValueError(f"Tipo de fuente no soportado: {source_type!r}")
