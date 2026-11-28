"""Motor de reglas que genera alertas a partir de cada nuevo precio registrado."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from app.models import Alert, AlertKind, Listing, PriceRecord
from app.notifiers import NotificationCenter
from app.repositories import AlertRepository
from app.services.discount_analyzer import DiscountAnalyzer
from app.services.formatting import cop


@dataclass
class AlertContext:
    """Información que necesitan las reglas para decidir si generan una alerta."""

    listing: Listing
    record: PriceRecord
    previous: list[PriceRecord]
    observed_prices: list[float]
    alerts: AlertRepository
    analyzer: DiscountAnalyzer
    thresholds: dict = field(default_factory=dict)

    @property
    def product(self):
        return self.listing.product

    @property
    def store_name(self) -> str:
        return self.listing.store.name


class AlertRule(ABC):
    """Regla independiente que evalúa un precio y opcionalmente crea una alerta."""

    kind: str

    @abstractmethod
    def evaluate(self, ctx: AlertContext) -> str | None:
        """Retorna el mensaje de la alerta, o ``None`` si la regla no aplica."""


class TargetReachedRule(AlertRule):
    kind = AlertKind.TARGET_REACHED

    def evaluate(self, ctx):
        target = ctx.product.target_price
        if not target or not ctx.record.available or ctx.record.price > target:
            return None
        # Solo avisa cuando cruza el objetivo (o vuelve a estar disponible por debajo de él).
        # Se decide con el historial y no con la tabla de alertas, que en GitHub Actions empieza vacía.
        last = ctx.previous[-1] if ctx.previous else None
        if last and last.available and last.price <= target:
            return None
        return (
            f"{ctx.product.name} está a {cop(ctx.record.price)} en {ctx.store_name}, "
            f"por debajo de tu objetivo de {cop(target)}."
        )


class NewLowRule(AlertRule):
    kind = AlertKind.NEW_LOW

    def evaluate(self, ctx):
        previous = [record for record in ctx.previous if record.available]
        if not ctx.record.available or not previous:
            return None
        previous_min = min(record.price for record in previous)
        min_drop = ctx.thresholds.get("new_low_min_drop_percent", 1.0) / 100
        if ctx.record.price >= previous_min * (1 - min_drop):
            return None
        return (
            f"{ctx.product.name} marcó su precio más bajo en {ctx.store_name}: "
            f"{cop(ctx.record.price)} (antes el mínimo era {cop(previous_min)})."
        )


class PriceHikeRule(AlertRule):
    kind = AlertKind.PRICE_HIKE

    def evaluate(self, ctx):
        if not ctx.previous:
            return None
        last = ctx.previous[-1].price
        hike = ctx.thresholds.get("price_hike_percent", 10.0)
        increase = (ctx.record.price / last - 1) * 100
        if increase < hike:
            return None
        return (
            f"{ctx.product.name} subió {increase:.0f}% en {ctx.store_name}: "
            f"de {cop(last)} a {cop(ctx.record.price)}. Ojo con los descuentos que anuncien después."
        )


class InflatedDiscountRule(AlertRule):
    kind = AlertKind.INFLATED_DISCOUNT

    def evaluate(self, ctx):
        report = ctx.analyzer.analyze(ctx.record.price, ctx.record.list_price, ctx.observed_prices)
        if not report.is_inflated:
            return None
        if ctx.previous and self._same_offer(ctx.previous[-1], ctx.record):
            # Ya era la misma oferta en la captura anterior: el usuario ya fue avisado.
            # Se decide con el historial de precios y no con la tabla de alertas, porque en
            # GitHub Actions la base de datos se reconstruye y las alertas no se conservan.
            previous_report = ctx.analyzer.analyze(ctx.previous[-1].price, ctx.previous[-1].list_price, ctx.observed_prices)
            if previous_report.is_inflated:
                return None
        last = ctx.alerts.last_for(ctx.listing.id, self.kind)
        if last and last.created_at > datetime.now() - timedelta(hours=20):
            return None
        return (
            f"{ctx.store_name} anuncia {ctx.product.name} con {report.announced_percent:.0f}% de descuento "
            f"(antes {cop(report.list_price)}), pero el precio más alto registrado es "
            f"{cop(report.reference_price)}. El descuento real es {report.real_percent:.0f}%."
        )

    @staticmethod
    def _same_offer(previous: PriceRecord, record: PriceRecord) -> bool:
        return previous.price == record.price and previous.list_price == record.list_price


DEFAULT_RULES: tuple[AlertRule, ...] = (TargetReachedRule(), NewLowRule(), PriceHikeRule(), InflatedDiscountRule())


class AlertService:
    """Evalúa las reglas sobre cada nuevo registro, guarda las alertas y las notifica."""

    def __init__(
        self,
        alerts: AlertRepository,
        notifications: NotificationCenter,
        analyzer: DiscountAnalyzer,
        thresholds: dict | None = None,
        rules: tuple[AlertRule, ...] = DEFAULT_RULES,
    ):
        self.alerts = alerts
        self.notifications = notifications
        self.analyzer = analyzer
        self.thresholds = thresholds or {}
        self.rules = rules

    def evaluate(self, listing: Listing, record: PriceRecord, previous: list[PriceRecord], observed_prices: list[float]) -> list[Alert]:
        ctx = AlertContext(listing, record, previous, observed_prices, self.alerts, self.analyzer, self.thresholds)
        created = []
        for rule in self.rules:
            message = rule.evaluate(ctx)
            if message:
                alert = Alert(product=listing.product, listing=listing, kind=rule.kind, message=message, price=record.price)
                self.alerts.add(alert)
                created.append(alert)
        return created

    #: Tipos que se envían agrupados en un resumen para no saturar al usuario.
    DIGEST_KINDS = (AlertKind.INFLATED_DISCOUNT,)
    DIGEST_TOP = 3

    def notify(self, alerts: list[Alert]) -> None:
        """Envía las alertas importantes una a una y las de resumen en un solo mensaje."""
        digest = [alert for alert in alerts if alert.kind in self.DIGEST_KINDS]
        for alert in alerts:
            if alert.kind not in self.DIGEST_KINDS:
                self.notifications.publish(alert.label, alert.message)
        if len(digest) == 1:
            self.notifications.publish(digest[0].label, digest[0].message)
        elif digest:
            self.notifications.publish(*self._digest_message(digest))

    def _digest_message(self, alerts: list[Alert]) -> tuple[str, str]:
        """Resumen con los descuentos anunciados más exagerados de la captura."""
        pairs = [(alert, alert.listing.latest_record()) for alert in alerts]
        pairs.sort(key=lambda pair: pair[1].announced_discount_percent, reverse=True)

        lines = [f"Se detectaron {len(alerts)} descuentos inflados. Los más exagerados:"]
        for alert, record in pairs[: self.DIGEST_TOP]:
            lines.append(
                f"• {alert.product.name} en {alert.listing.store.name}: "
                f"-{record.announced_discount_percent:.0f}% sobre un antes de {cop(record.list_price)}, hoy {cop(record.price)}"
            )
        return f"{len(alerts)} descuentos inflados", "\n".join(lines)
