"""Fuente de precios para Alkosto (web scraping del HTML del producto).

Alkosto no tiene una API pública, pero sus páginas de producto:

* se pueden abrir con el código EAN: ``https://www.alkosto.com/p/<EAN>``;
* publican el precio actual con microdatos de schema.org
  (``<meta itemprop="price" content="849050.0">``) y la disponibilidad
  (``itemprop="availability"``);
* muestran el precio "antes" en el bloque ``before-price__basePrice``.

El HTML se lee con BeautifulSoup; no hace falta ejecutar JavaScript.
"""

import re

import requests
from bs4 import BeautifulSoup

from app.sources.base import ListingRef, PriceQuote, PriceSource, PriceSourceError


class AlkostoSource(PriceSource):
    name = "alkosto"
    supports_ean_lookup = True

    def __init__(self, base_url: str, user_agent: str, timeout: float = 20):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.headers = {"User-Agent": user_agent, "Accept-Language": "es-CO,es;q=0.9"}

    def fetch(self, ref: ListingRef) -> PriceQuote | None:
        if ref.url:
            url = ref.url
        elif ref.ean:
            url = f"{self.base_url}/p/{ref.ean}"
        else:
            raise PriceSourceError("La oferta no tiene URL ni EAN")

        try:
            response = requests.get(url, headers=self.headers, timeout=self.timeout)
        except requests.RequestException as error:
            raise PriceSourceError(f"{url}: {error}") from error
        if response.status_code == 404:
            return None  # la tienda no vende ese producto
        if response.status_code >= 400:
            raise PriceSourceError(f"{url}: HTTP {response.status_code}")
        return self.parse(response.text, response.url, ref.ean)

    @classmethod
    def parse(cls, html: str, url: str | None = None, ean: str | None = None) -> PriceQuote | None:
        soup = BeautifulSoup(html, "html.parser")

        price_tag = soup.find("meta", attrs={"itemprop": "price"})
        if price_tag is None or not price_tag.get("content"):
            return None
        price = float(price_tag["content"])

        before = soup.select_one(".before-price__basePrice")
        list_price = cls._parse_cop(before.get_text()) if before else None

        availability = soup.find(attrs={"itemprop": "availability"})
        available = availability is None or "InStock" in (availability.get("href") or availability.get("content") or "")

        title = soup.find("h1", class_="js-main-title")
        return PriceQuote(
            price=price,
            list_price=list_price if list_price and list_price > price else None,
            available=available,
            name=title.get_text(strip=True) if title else None,
            url=url,
            ean=ean,
        )

    @staticmethod
    def _parse_cop(text: str) -> float | None:
        """Convierte ``"$1.399.050"`` en ``1399050.0``."""
        digits = re.sub(r"[^\d]", "", text or "")
        return float(digits) if digits else None
