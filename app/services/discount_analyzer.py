"""Análisis de si un descuento anunciado es real o está inflado."""

from dataclasses import dataclass


@dataclass(frozen=True)
class DiscountReport:
    """Resultado de comparar el descuento anunciado con el historial observado."""

    price: float
    list_price: float | None
    reference_price: float | None
    announced_percent: float
    real_percent: float
    is_inflated: bool

    @property
    def verdict(self) -> str:
        if self.announced_percent == 0:
            return "Sin descuento anunciado"
        if self.reference_price is None:
            return "Sin historial suficiente"
        if self.is_inflated:
            return "Descuento inflado"
        return "Descuento coherente"


class DiscountAnalyzer:
    """Compara el precio "antes" de la tienda con los precios realmente registrados.

    El precio de referencia es el precio más alto que el sistema ha observado
    para el producto (en cualquier tienda) dentro de la ventana de análisis.
    Si la tienda anuncia un "antes" mucho más alto que cualquier precio real
    observado, el descuento se considera inflado.
    """

    def __init__(self, gap_percent: float = 15.0):
        self.gap_percent = gap_percent

    def analyze(self, price: float, list_price: float | None, observed_prices: list[float]) -> DiscountReport:
        announced = self._percent_off(price, list_price)
        reference = max(observed_prices) if observed_prices else None
        real = self._percent_off(price, reference)

        inflated = False
        if list_price and reference and announced > 0:
            gap = (list_price / reference - 1) * 100
            inflated = gap >= self.gap_percent

        return DiscountReport(
            price=price,
            list_price=list_price,
            reference_price=reference,
            announced_percent=announced,
            real_percent=real,
            is_inflated=inflated,
        )

    @staticmethod
    def _percent_off(price: float, base: float | None) -> float:
        if not base or base <= price:
            return 0.0
        return round((1 - price / base) * 100, 1)
