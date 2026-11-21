"""Fuente de precios para tiendas construidas sobre la plataforma VTEX.

Olímpica, Panamericana y Tiendas Jumbo exponen el catálogo público de VTEX
(``/api/catalog_system/pub/products/search``), que devuelve en JSON el precio
actual (``Price``) y el precio "antes" anunciado (``ListPrice``).
"""

import time

import requests

from app.sources.base import ListingRef, PriceQuote, PriceSource, PriceSourceError

SEARCH_PATH = "/api/catalog_system/pub/products/search"


class VtexSource(PriceSource):
    name = "vtex"
    supports_ean_lookup = True

    def __init__(self, base_url: str, user_agent: str, timeout: float = 20):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        # Se usa requests.get (sin Session compartida) porque esta fuente se
        # consulta desde varios hilos a la vez.
        self.headers = {"User-Agent": user_agent, "Accept": "application/json"}

    def fetch(self, ref: ListingRef) -> PriceQuote | None:
        if ref.external_id:
            params = {"fq": f"productId:{ref.external_id}"}
        elif ref.ean:
            params = {"fq": f"alternateIds_Ean:{ref.ean}"}
        else:
            raise PriceSourceError("La oferta no tiene EAN ni identificador de producto")

        products = self._request(params)
        if not products:
            return None
        return self._to_quote(products[0], ref.ean)

    def search(self, text: str, limit: int = 10) -> list[PriceQuote]:
        products = self._request({"ft": text, "_from": 0, "_to": max(limit - 1, 0)})
        quotes = [self._to_quote(product) for product in products]
        return [quote for quote in quotes if quote is not None]

    def _request(self, params: dict, retries: int = 2) -> list:
        try:
            response = requests.get(
                self.base_url + SEARCH_PATH, params=params, headers=self.headers, timeout=self.timeout
            )
            if response.status_code >= 500 and retries > 0:
                time.sleep(1.5)  # error temporal del servidor de la tienda: reintentar
                return self._request(params, retries - 1)
            response.raise_for_status()
            data = response.json()
        except requests.RequestException as error:
            raise PriceSourceError(f"{self.base_url}: {error}") from error
        except ValueError as error:
            raise PriceSourceError(f"{self.base_url}: respuesta no es JSON (¿bloqueo anti-bots?)") from error
        if not isinstance(data, list):
            raise PriceSourceError(f"{self.base_url}: formato inesperado")
        return data

    def _to_quote(self, product: dict, ean: str | None = None) -> PriceQuote | None:
        items = product.get("items") or []
        item = next((it for it in items if ean and it.get("ean") == ean), items[0] if items else None)
        if item is None or not item.get("sellers"):
            return None

        offer = item["sellers"][0].get("commertialOffer", {})
        price = offer.get("Price") or None
        list_price = offer.get("ListPrice") or None
        available = bool(price) and offer.get("AvailableQuantity", 0) > 0

        return PriceQuote(
            price=float(price) if price else None,
            list_price=float(list_price) if list_price else None,
            available=available,
            name=product.get("productName"),
            url=product.get("link"),
            external_id=str(product.get("productId")),
            ean=item.get("ean"),
        )
