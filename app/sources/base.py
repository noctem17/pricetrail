"""Interfaz común de las fuentes de precios (patrón Estrategia)."""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class ListingRef:
    """Datos mínimos para consultar una oferta.

    Se usa en lugar del modelo ORM porque las consultas se hacen en hilos
    paralelos y los objetos de SQLAlchemy no deben compartirse entre hilos.
    """

    listing_id: int
    store_slug: str
    source_type: str
    base_url: str
    ean: str | None = None
    url: str | None = None
    external_id: str | None = None
    last_price: float | None = None


@dataclass(frozen=True)
class PriceQuote:
    """Precio obtenido de una fuente en un momento dado."""

    price: float | None
    list_price: float | None = None
    available: bool = True
    name: str | None = None
    url: str | None = None
    external_id: str | None = None
    ean: str | None = None


class PriceSourceError(Exception):
    """Error al consultar una fuente de precios (red, formato, bloqueo...)."""


class PriceSource(ABC):
    """Estrategia para obtener el precio de un producto en una tienda.

    Cada tienda declara qué tipo de fuente usa y el servicio de seguimiento
    trabaja contra esta interfaz sin conocer los detalles de cada una.
    """

    name: str = "base"
    #: Indica si la fuente puede encontrar un producto solo con su código EAN.
    supports_ean_lookup: bool = False

    @abstractmethod
    def fetch(self, ref: ListingRef) -> PriceQuote | None:
        """Retorna el precio actual de la oferta, o ``None`` si no se encontró."""

    def search(self, text: str, limit: int = 10) -> list[PriceQuote]:
        """Busca productos por texto. Las fuentes que no lo soportan retornan una lista vacía."""
        return []
