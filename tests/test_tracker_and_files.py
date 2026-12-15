import json
import threading
from pathlib import Path

from app.notifiers import NotificationCenter
from app.repositories import AlertRepository, PriceRepository
from app.services.alert_service import AlertService
from app.services.discount_analyzer import DiscountAnalyzer
from app.services.import_export_service import ImportExportService
from app.services.tracker_service import TrackerService
from app.sources import SourceFactory


def make_tracker(tmp_path):
    alerts = AlertService(AlertRepository(), NotificationCenter(), DiscountAnalyzer())
    return TrackerService(SourceFactory("ua"), alerts, captures_dir=tmp_path, max_workers=4)


def test_capture_saves_records_and_snapshot(catalog, tmp_path):
    summary = make_tracker(tmp_path).capture_all()
    assert summary.saved == 2
    assert summary.errors == []
    assert PriceRepository().count() == 2

    snapshot = json.loads(Path(summary.snapshot_file).read_text(encoding="utf-8"))
    assert {row["store"] for row in snapshot["records"]} == {"olimpica", "panamericana"}


def test_capture_uses_worker_threads(catalog, tmp_path, monkeypatch):
    tracker = make_tracker(tmp_path)
    thread_names = set()
    original = tracker._fetch_one

    def spy(ref):
        thread_names.add(threading.current_thread().name)
        return original(ref)

    monkeypatch.setattr(tracker, "_fetch_one", spy)
    tracker.capture_all(write_snapshot=False)
    assert all(name.startswith("price-fetch") for name in thread_names)


def test_csv_export_and_import_roundtrip(catalog, tmp_path):
    make_tracker(tmp_path).capture_all(write_snapshot=False)
    service = ImportExportService()
    path = service.export_history_csv(tmp_path / "history.csv")
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "captured_at,store,ean,product,price,list_price,available"
    assert len(lines) == 3

    imported, rejected = service.import_history_csv(path)
    assert imported == 0  # los registros ya existen: no se duplican
    assert rejected == []


def test_csv_import_reports_invalid_rows(catalog, tmp_path):
    csv_file = tmp_path / "input.csv"
    csv_file.write_text(
        "captured_at,store,ean,product,price,list_price,available\n"
        "2026-11-19T08:00:00,olimpica,7700000000001,,950000,1200000,1\n"
        "2026-11-19T08:00:00,tienda-x,7700000000001,,950000,,1\n"
        "2026-11-19T09:00:00,olimpica,7700000000001,,-5,,1\n",
        encoding="utf-8",
    )
    imported, rejected = ImportExportService().import_history_csv(csv_file)
    assert imported == 1
    assert len(rejected) == 2


def test_catalog_json_export(catalog, tmp_path):
    path = ImportExportService().export_catalog(tmp_path / "catalog.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["products"][0]["ean"] == "7700000000001"
    assert len(data["stores"]) == 2


def test_replay_alerts_rebuilds_history_without_notifying(catalog, tmp_path):
    from datetime import datetime, timedelta

    from app.extensions import db
    from app.models import AlertKind, PriceRecord
    from app.notifiers import Notifier

    class Recorder(Notifier):
        def __init__(self):
            self.messages = []

        def send(self, title, message):
            self.messages.append(title)

    recorder = Recorder()
    alerts = AlertService(AlertRepository(), NotificationCenter([recorder]), DiscountAnalyzer())
    tracker = TrackerService(SourceFactory("ua"), alerts, captures_dir=tmp_path)
    listing = catalog["listing_a"]
    start = datetime.now() - timedelta(days=2)
    for hours, price in ((0, 1_000_000), (6, 1_000_000), (12, 880_000)):
        db.session.add(PriceRecord(listing=listing, price=price, available=True,
                                   captured_at=start + timedelta(hours=hours)))
    db.session.commit()

    created = tracker.replay_alerts()
    stored = AlertRepository().recent()
    assert created == len(stored) > 0
    assert {AlertKind.TARGET_REACHED, AlertKind.NEW_LOW} <= {alert.kind for alert in stored}
    assert all(alert.created_at == start + timedelta(hours=12) for alert in stored)
    assert recorder.messages == []


def test_discover_new_products_only_searches_products_without_listings(catalog, tmp_path, monkeypatch):
    from app.extensions import db
    from app.models import Product

    new_product = Product(name="Producto nuevo del seed", ean="7700000000002")
    db.session.add(new_product)
    db.session.commit()

    tracker = make_tracker(tmp_path)
    searched = []
    monkeypatch.setattr(tracker, "discover_listings", lambda product: searched.append(product) or [])

    results = tracker.discover_new_products()
    assert searched == [new_product]  # el producto del catálogo ya tiene ofertas: no se busca
    assert results == [(new_product, [])]
