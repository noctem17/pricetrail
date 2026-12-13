from app.services.discount_analyzer import DiscountAnalyzer


def test_detects_inflated_list_price():
    report = DiscountAnalyzer(gap_percent=15).analyze(price=826_443, list_price=1_449_900, observed_prices=[826_443, 799_900])
    assert report.announced_percent == 43.0
    assert report.real_percent == 0.0
    assert report.is_inflated
    assert report.verdict == "Descuento inflado"


def test_coherent_discount_when_list_price_matches_history():
    report = DiscountAnalyzer(gap_percent=15).analyze(price=800_000, list_price=1_000_000, observed_prices=[1_000_000, 950_000, 800_000])
    assert report.announced_percent == 20.0
    assert report.real_percent == 20.0
    assert not report.is_inflated
    assert report.verdict == "Descuento coherente"


def test_no_discount_announced():
    report = DiscountAnalyzer().analyze(price=500_000, list_price=500_000, observed_prices=[500_000])
    assert report.announced_percent == 0
    assert not report.is_inflated
    assert report.verdict == "Sin descuento anunciado"


def test_without_history():
    report = DiscountAnalyzer().analyze(price=500_000, list_price=700_000, observed_prices=[])
    assert report.reference_price is None
    assert not report.is_inflated
