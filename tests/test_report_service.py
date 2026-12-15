from datetime import datetime, timedelta

from app.extensions import db
from app.models import PriceRecord
from app.services.discount_analyzer import DiscountAnalyzer
from app.services.report_service import ReportService


def add_record(listing, price, captured_at):
    db.session.add(PriceRecord(listing=listing, price=price, list_price=price * 2,
                               available=True, captured_at=captured_at))


def test_summarize_ignores_offers_missing_from_recent_captures(catalog):
    now = datetime.now().replace(microsecond=0)
    # La tienda A dejó de aparecer hace 3 días; la B se capturó hoy.
    add_record(catalog["listing_a"], 700_000, now - timedelta(days=3))
    add_record(catalog["listing_b"], 950_000, now)
    db.session.commit()

    summary = ReportService(DiscountAnalyzer()).summarize(catalog["product"])

    assert [offer.store_slug for offer in summary.offers] == ["panamericana"]
    assert summary.best.record.price == 950_000  # el precio viejo de A no es el "mejor precio hoy"


def test_summarize_keeps_offers_within_tolerance(catalog):
    now = datetime.now().replace(microsecond=0)
    # Una captura en la que A falló no basta para ocultarla.
    add_record(catalog["listing_a"], 700_000, now - timedelta(hours=8))
    add_record(catalog["listing_b"], 950_000, now)
    db.session.commit()

    summary = ReportService(DiscountAnalyzer()).summarize(catalog["product"])

    assert {offer.store_slug for offer in summary.offers} == {"olimpica", "panamericana"}
    assert summary.best.record.price == 700_000
