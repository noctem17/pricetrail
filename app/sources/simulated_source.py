"""Fuente de precios simulada para demostraciones y pruebas sin conexión."""

import random

from app.sources.base import ListingRef, PriceQuote, PriceSource


class SimulatedSource(PriceSource):
    """Genera precios con una caminata aleatoria a partir del último precio conocido.

    Se puede fijar una semilla para obtener resultados reproducibles en las pruebas.
    """

    name = "simulated"

    def __init__(self, base_price: float = 500_000, max_change: float = 0.08, seed: int | None = None):
        self.base_price = base_price
        self.max_change = max_change
        self.random = random.Random(seed)

    def fetch(self, ref: ListingRef) -> PriceQuote:
        last = ref.last_price or self.base_price
        change = self.random.uniform(-self.max_change, self.max_change)
        price = round(last * (1 + change), -2)
        list_price = round(max(price, last) * self.random.uniform(1.1, 1.6), -2)
        return PriceQuote(price=price, list_price=list_price, available=True, url=ref.url)
