"""Fuente de precios que lee la página HTML del producto (web scraping).

Muchas tiendas publican los datos del producto en bloques JSON-LD con el
vocabulario de schema.org (``Product`` → ``offers`` → ``price``). Esta
estrategia descarga la página y busca esos bloques, así funciona con
cualquier tienda que los incluya sin escribir un parser por tienda.
"""

import json

import requests
from bs4 import BeautifulSoup

from app.sources.base import ListingRef, PriceQuote, PriceSource, PriceSourceError


class HtmlJsonLdSource(PriceSource):
    name = "html"

    def __init__(self, user_agent: str, timeout: float = 20):
        self.timeout = timeout
        self.headers = {"User-Agent": user_agent, "Accept-Language": "es-CO,es;q=0.9"}

    def fetch(self, ref: ListingRef) -> PriceQuote | None:
        if not ref.url:
            raise PriceSourceError("La oferta no tiene URL para leer")
        try:
            response = requests.get(ref.url, headers=self.headers, timeout=self.timeout)
            response.raise_for_status()
        except requests.RequestException as error:
            raise PriceSourceError(f"{ref.url}: {error}") from error
        return self.parse(response.text, ref.url)

    @classmethod
    def parse(cls, html: str, url: str | None = None) -> PriceQuote | None:
        """Extrae el precio de los bloques JSON-LD de una página."""
        soup = BeautifulSoup(html, "html.parser")
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                data = json.loads(script.string or "")
            except json.JSONDecodeError:
                continue
            product = cls._find_product(data)
            if product:
                return cls._to_quote(product, url)
        return None

    @classmethod
    def _find_product(cls, data):
        if isinstance(data, list):
            for entry in data:
                found = cls._find_product(entry)
                if found:
                    return found
        elif isinstance(data, dict):
            if data.get("@type") == "Product":
                return data
            if "@graph" in data:
                return cls._find_product(data["@graph"])
        return None

    @staticmethod
    def _to_quote(product: dict, url: str | None) -> PriceQuote | None:
        offers = product.get("offers") or {}
        if isinstance(offers, list):
            offers = offers[0] if offers else {}
        price = offers.get("price") or offers.get("lowPrice")
        if price in (None, ""):
            return None
        availability = str(offers.get("availability", "InStock"))
        return PriceQuote(
            price=float(price),
            list_price=float(offers["highPrice"]) if offers.get("highPrice") else None,
            available="InStock" in availability,
            name=product.get("name"),
            url=url,
            ean=product.get("gtin13") or product.get("gtin"),
        )
