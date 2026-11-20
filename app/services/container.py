"""Construcción de los servicios a partir de la configuración (raíz de composición)."""

from app.notifiers import NotificationCenter
from app.repositories import AlertRepository
from app.services.alert_service import AlertService
from app.services.discount_analyzer import DiscountAnalyzer
from app.services.import_export_service import ImportExportService
from app.services.product_service import ProductService
from app.services.report_service import ReportService
from app.services.tracker_service import TrackerService
from app.settings import Settings
from app.sources import SourceFactory


class ServiceContainer:
    """Crea los servicios con sus dependencias en un único lugar.

    Así las clases reciben sus dependencias por constructor (inversión de
    dependencias) y las pruebas pueden reemplazarlas fácilmente.
    """

    def __init__(self, settings: Settings):
        self.settings = settings
        self.factory = SourceFactory(
            user_agent=settings.get("scraping.user_agent"),
            timeout=settings.get("scraping.timeout_seconds", 20),
        )
        self.analyzer = DiscountAnalyzer(settings.get("alerts.inflated_discount_gap_percent", 15.0))
        self.notifications = NotificationCenter.from_settings(settings)

    def alert_service(self) -> AlertService:
        return AlertService(AlertRepository(), self.notifications, self.analyzer, self.settings.get("alerts", {}))

    def tracker(self) -> TrackerService:
        return TrackerService(
            factory=self.factory,
            alert_service=self.alert_service(),
            captures_dir=self.settings.path_for("captures_dir"),
            max_workers=self.settings.get("scraping.max_workers", 6),
            history_days=self.settings.get("alerts.history_window_days", 30),
        )

    def import_export(self) -> ImportExportService:
        return ImportExportService()

    def products(self) -> ProductService:
        return ProductService()

    def reports(self) -> ReportService:
        return ReportService(self.analyzer)
