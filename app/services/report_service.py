"""Cálculo de resúmenes y datos de gráficas para las vistas."""

from dataclasses import dataclass
from datetime import datetime, timedelta

from app.models import PriceRecord, Product
from app.repositories import PriceRepository
from app.services.discount_analyzer import DiscountAnalyzer, DiscountReport


@dataclass
class StoreOffer:
    """Situación actual de un producto en una tienda."""

    store_name: str
    store_slug: str
    url: str | None
    record: PriceRecord | None
    min_price: float | None
    discount: DiscountReport | None


@dataclass
class ProductSummary:
    """Resumen de un producto para el tablero y el detalle."""

    product: Product
    offers: list[StoreOffer]
    best: StoreOffer | None
    historic_min: float | None
    historic_max: float | None
    first_price: float | None
    records_count: int

    @property
    def target_reached(self) -> bool:
        return bool(self.best and self.product.target_price and self.best.record.price <= self.product.target_price)

    @property
    def spread_percent(self) -> float:
        """Diferencia entre la tienda más cara y la más barata hoy."""
        prices = [offer.record.price for offer in self.offers if offer.record and offer.record.available]
        if len(prices) < 2:
            return 0.0
        return round((max(prices) / min(prices) - 1) * 100, 1)

    @property
    def change_percent(self) -> float:
        """Cambio del mejor precio actual frente al primer precio registrado."""
        if not self.best or not self.first_price:
            return 0.0
        return round((self.best.record.price / self.first_price - 1) * 100, 1)


class ReportService:
    def __init__(self, analyzer: DiscountAnalyzer, prices: PriceRepository | None = None, stale_after_hours: float = 24):
        self.analyzer = analyzer
        self.prices = prices or PriceRepository()
        # Tolerancia antes de considerar viejo el último precio de una tienda.
        self.stale_after = timedelta(hours=stale_after_hours)

    def summarize(self, product: Product, start: datetime | None = None, end: datetime | None = None) -> ProductSummary:
        history = self.prices.history(product.id, start, end)
        newest = history[-1].captured_at if history else None
        observed = [record.price for record in history]
        # Los precios de productos agotados no se pueden pagar: no cuentan como mínimo.
        buyable = [record for record in history if record.available]

        offers = []
        for listing in product.listings:
            records = [r for r in history if r.listing_id == listing.id]
            latest = records[-1] if records else None
            # Oferta fantasma: la tienda dejó de aparecer en las capturas, así que su
            # último precio es viejo y no se puede mostrar como si fuera de hoy.
            if latest and newest - latest.captured_at > self.stale_after:
                continue
            offers.append(StoreOffer(
                store_name=listing.store.name,
                store_slug=listing.store.slug,
                url=listing.url,
                record=latest,
                min_price=min((r.price for r in records), default=None),
                discount=self.analyzer.analyze(latest.price, latest.list_price, observed) if latest else None,
            ))
        offers.sort(key=lambda offer: (offer.record is None, offer.record.price if offer.record else 0))
        available = [offer for offer in offers if offer.record and offer.record.available]

        return ProductSummary(
            product=product,
            offers=offers,
            best=available[0] if available else None,
            historic_min=min((record.price for record in buyable), default=None),
            historic_max=max(observed, default=None),
            first_price=self._first_capture_best_price(buyable),
            records_count=len(history),
        )

    @staticmethod
    def _first_capture_best_price(history: list[PriceRecord]) -> float | None:
        """Mejor precio disponible entre las tiendas en la primera captura registrada."""
        if not history:
            return None
        first_moment = history[0].captured_at
        return min(record.price for record in history if record.captured_at == first_moment)

    def chart_data(self, product: Product, start: datetime | None = None, end: datetime | None = None) -> dict:
        """Datos para Chart.js: una serie por tienda sobre las fechas de captura."""
        history = self.prices.history(product.id, start, end)
        labels = sorted({record.captured_at for record in history})
        index = {moment: position for position, moment in enumerate(labels)}

        series = []
        for listing in sorted(product.listings, key=lambda l: l.store.name):
            points = [None] * len(labels)
            list_points = [None] * len(labels)
            for record in history:
                if record.listing_id == listing.id:
                    points[index[record.captured_at]] = record.price
                    list_points[index[record.captured_at]] = record.list_price
            if any(point is not None for point in points):
                series.append({"store": listing.store.name, "slug": listing.store.slug,
                               "prices": points, "list_prices": list_points})

        buyable = [record.price for record in history if record.available]
        return {
            "labels": [moment.strftime("%d/%m %H:%M") for moment in labels],
            # Milisegundos desde 1970: el navegador ubica cada punto a su distancia real en el tiempo.
            "timestamps": [int(moment.timestamp() * 1000) for moment in labels],
            "series": series,
            "target_price": product.target_price,
            "historic_min": min(buyable, default=None),
        }
