import pytest
import requests

from app.sources import AlkostoSource, HtmlJsonLdSource, ListingRef, PriceSourceError, SimulatedSource, SourceFactory, VtexSource

VTEX_RESPONSE = [{
    "productId": "2327529",
    "productName": "Televisor Hyundai 43 Pulgadas",
    "link": "https://www.olimpica.com/televisor-hyundai-43/p",
    "items": [{
        "ean": "7707138006982",
        "sellers": [{"commertialOffer": {"Price": 826443.0, "ListPrice": 1449900.0, "AvailableQuantity": 10}}],
    }],
}]


class FakeResponse:
    def __init__(self, payload, status=200):
        self.payload, self.status_code = payload, status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} error")

    def json(self):
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


REF = ListingRef(1, "olimpica", "vtex", "https://www.olimpica.com", ean="7707138006982")


def test_vtex_source_parses_price_and_list_price(monkeypatch):
    captured = {}

    def fake_get(url, params, headers, timeout):
        captured["params"] = params
        return FakeResponse(VTEX_RESPONSE)

    monkeypatch.setattr(requests, "get", fake_get)
    quote = VtexSource("https://www.olimpica.com", "test-agent").fetch(REF)
    assert captured["params"] == {"fq": "alternateIds_Ean:7707138006982"}
    assert quote.price == 826443.0
    assert quote.list_price == 1449900.0
    assert quote.available
    assert quote.external_id == "2327529"


def test_vtex_source_returns_none_when_product_missing(monkeypatch):
    monkeypatch.setattr(requests, "get", lambda *a, **k: FakeResponse([]))
    assert VtexSource("https://x.test", "ua").fetch(REF) is None


def test_vtex_source_raises_on_blocked_html(monkeypatch):
    monkeypatch.setattr(requests, "get", lambda *a, **k: FakeResponse(ValueError("not json")))
    with pytest.raises(PriceSourceError):
        VtexSource("https://x.test", "ua").fetch(REF)


def test_html_source_reads_json_ld():
    html = """
    <html><head><script type="application/ld+json">
    {"@context": "https://schema.org", "@type": "Product", "name": "Portátil HP",
     "gtin13": "1234567890123",
     "offers": {"@type": "Offer", "price": "2499900", "availability": "https://schema.org/InStock"}}
    </script></head></html>
    """
    quote = HtmlJsonLdSource.parse(html, "https://tienda.test/p")
    assert quote.price == 2499900.0
    assert quote.available
    assert quote.ean == "1234567890123"


def test_html_source_without_product_data():
    assert HtmlJsonLdSource.parse("<html><body>sin datos</body></html>") is None


def test_simulated_source_is_reproducible():
    ref = ListingRef(1, "sim", "simulated", "", last_price=100_000)
    first = SimulatedSource(seed=7).fetch(ref)
    second = SimulatedSource(seed=7).fetch(ref)
    assert first == second
    assert 90_000 <= first.price <= 110_000


def test_factory_reuses_instances_and_rejects_unknown_types():
    factory = SourceFactory("ua")
    assert factory.create("vtex", "https://a.test") is factory.create("vtex", "https://a.test")
    with pytest.raises(ValueError):
        factory.create("ftp")


ALKOSTO_HTML = """
<html><body>
  <h1 class="js-main-title" itemprop="name">Celular REDMI 17 - 256GB</h1>
  <meta itemprop="priceCurrency" content="COP" />
  <meta itemprop="price" content="849050.0" />
  <link itemprop="availability" href="https://schema.org/InStock" />
  <span class="before-price__basePrice">
      $1.399.050</span>
</body></html>
"""


def test_alkosto_source_parses_microdata_and_before_price():
    quote = AlkostoSource.parse(ALKOSTO_HTML, "https://www.alkosto.com/p/6939093019924", "6939093019924")
    assert quote.price == 849050.0
    assert quote.list_price == 1399050.0
    assert quote.available
    assert quote.name == "Celular REDMI 17 - 256GB"


def test_alkosto_source_builds_url_from_ean_and_handles_404(monkeypatch):
    requested = []

    class NotFound:
        status_code = 404

    def fake_get(url, headers, timeout):
        requested.append(url)
        return NotFound()

    monkeypatch.setattr(requests, "get", fake_get)
    ref = ListingRef(1, "alkosto", "alkosto", "https://www.alkosto.com", ean="123")
    assert AlkostoSource("https://www.alkosto.com", "ua").fetch(ref) is None
    assert requested == ["https://www.alkosto.com/p/123"]
