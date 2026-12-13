from datetime import datetime, timedelta

from app.extensions import db
from app.models import AlertKind, PriceRecord
from app.notifiers import NotificationCenter, Notifier
from app.repositories import AlertRepository
from app.services.alert_service import AlertService
from app.services.discount_analyzer import DiscountAnalyzer


class RecordingNotifier(Notifier):
    def __init__(self):
        self.messages = []

    def send(self, title, message):
        self.messages.append((title, message))


def make_service(notifier=None):
    center = NotificationCenter([notifier] if notifier else [])
    thresholds = {"new_low_min_drop_percent": 1.0, "price_hike_percent": 10.0}
    return AlertService(AlertRepository(), center, DiscountAnalyzer(15), thresholds)


def add_record(listing, price, list_price=None, hours_ago=0, available=True):
    record = PriceRecord(listing=listing, price=price, list_price=list_price, available=available,
                         captured_at=datetime.now() - timedelta(hours=hours_ago))
    db.session.add(record)
    db.session.flush()
    return record


def kinds(alerts):
    return {alert.kind for alert in alerts}


def test_target_reached_when_price_drops_below_target(catalog):
    listing = catalog["listing_a"]
    previous = [add_record(listing, 950_000, hours_ago=6)]
    record = add_record(listing, 880_000)
    alerts = make_service().evaluate(listing, record, previous, [950_000, 880_000])
    assert AlertKind.TARGET_REACHED in kinds(alerts)
    assert AlertKind.NEW_LOW in kinds(alerts)


def test_target_alert_not_repeated_while_price_stays_below(catalog):
    listing = catalog["listing_a"]
    service = make_service()
    first = add_record(listing, 880_000, hours_ago=6)
    service.evaluate(listing, first, [], [880_000])
    second = add_record(listing, 880_000)
    alerts = service.evaluate(listing, second, [first], [880_000])
    assert AlertKind.TARGET_REACHED not in kinds(alerts)


def test_target_alert_not_repeated_without_stored_alerts(catalog):
    # Como en GitHub Actions: ya estaba por debajo en la captura anterior, pero no hay alertas guardadas.
    listing = catalog["listing_a"]
    previous = add_record(listing, 880_000, hours_ago=6)
    record = add_record(listing, 870_000)
    alerts = make_service().evaluate(listing, record, [previous], [880_000, 870_000])
    assert AlertKind.TARGET_REACHED not in kinds(alerts)


def test_target_alert_when_back_in_stock_below_target(catalog):
    listing = catalog["listing_a"]
    previous = add_record(listing, 880_000, hours_ago=6, available=False)
    record = add_record(listing, 880_000)
    alerts = make_service().evaluate(listing, record, [previous], [880_000])
    assert AlertKind.TARGET_REACHED in kinds(alerts)


def test_price_hike(catalog):
    listing = catalog["listing_a"]
    previous = [add_record(listing, 1_000_000, hours_ago=6)]
    record = add_record(listing, 1_150_000)
    alerts = make_service().evaluate(listing, record, previous, [1_000_000, 1_150_000])
    assert kinds(alerts) == {AlertKind.PRICE_HIKE}


def test_inflated_discount_is_notified_once_per_day(catalog):
    listing = catalog["listing_a"]
    notifier = RecordingNotifier()
    service = make_service(notifier)
    record = add_record(listing, 1_000_000, list_price=2_000_000)
    alerts = service.evaluate(listing, record, [], [1_000_000])
    service.notify(alerts)
    assert kinds(alerts) == {AlertKind.INFLATED_DISCOUNT}
    assert notifier.messages and notifier.messages[0][0] == "Descuento inflado"

    again = add_record(listing, 1_000_000, list_price=2_000_000)
    assert service.evaluate(listing, again, [record], [1_000_000]) == []


def test_unchanged_inflated_offer_is_not_repeated_without_stored_alerts(catalog):
    # Como en GitHub Actions: el historial existe pero la tabla de alertas está vacía.
    listing = catalog["listing_a"]
    service = make_service()
    previous = add_record(listing, 1_000_000, list_price=2_000_000, hours_ago=6)
    same = add_record(listing, 1_000_000, list_price=2_000_000)
    assert service.evaluate(listing, same, [previous], [1_000_000]) == []

    raised_anchor = add_record(listing, 1_000_000, list_price=2_500_000)
    alerts = service.evaluate(listing, raised_anchor, [previous, same], [1_000_000])
    assert kinds(alerts) == {AlertKind.INFLATED_DISCOUNT}


def test_out_of_stock_price_is_not_a_new_low(catalog):
    listing = catalog["listing_a"]
    previous = [add_record(listing, 1_000_000, hours_ago=6)]
    record = add_record(listing, 950_000, available=False)
    alerts = make_service().evaluate(listing, record, previous, [1_000_000, 950_000])
    assert AlertKind.NEW_LOW not in kinds(alerts)


def test_failing_notifier_does_not_stop_others():
    class Broken(Notifier):
        def send(self, title, message):
            raise RuntimeError("sin red")

    good = RecordingNotifier()
    NotificationCenter([Broken(), good]).publish("t", "m")
    assert good.messages == [("t", "m")]


def test_inflated_discounts_are_sent_as_one_digest(catalog):
    notifier = RecordingNotifier()
    service = make_service(notifier)
    alerts = []
    for listing in (catalog["listing_a"], catalog["listing_b"]):
        record = add_record(listing, 1_000_000, list_price=2_500_000)
        alerts += service.evaluate(listing, record, [], [1_000_000])
    service.notify(alerts)
    assert len(alerts) == 2
    assert len(notifier.messages) == 1
    title, body = notifier.messages[0]
    assert title == "2 descuentos inflados"
    assert "Tienda A" in body and "Tienda B" in body
