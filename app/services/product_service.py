"""Reglas de negocio del CRUD de productos."""

from dataclasses import dataclass, field

from app.models import Listing, Product
from app.repositories import ListingRepository, ProductRepository, StoreRepository


class ValidationError(Exception):
    """Datos de formulario inválidos; ``errors`` mapea campo → mensaje."""

    def __init__(self, errors: dict[str, str]):
        super().__init__("Datos inválidos")
        self.errors = errors


@dataclass
class ProductData:
    """Datos de un producto ya validados y normalizados."""

    name: str
    brand: str | None = None
    category: str | None = None
    ean: str | None = None
    target_price: float | None = None
    manual_urls: dict[int, str] = field(default_factory=dict)  # store_id → URL


class ProductService:
    """Crea, actualiza y elimina productos aplicando las validaciones necesarias."""

    def __init__(self, products=None, listings=None, stores=None):
        self.products = products or ProductRepository()
        self.listings = listings or ListingRepository()
        self.stores = stores or StoreRepository()

    def parse_form(self, form, current: Product | None = None) -> ProductData:
        errors = {}
        name = (form.get("name") or "").strip()
        if len(name) < 3:
            errors["name"] = "El nombre debe tener al menos 3 caracteres."

        ean = (form.get("ean") or "").strip() or None
        if ean and (not ean.isdigit() or not 8 <= len(ean) <= 14):
            errors["ean"] = "El EAN debe tener entre 8 y 14 dígitos."
        elif ean:
            existing = self.products.by_ean(ean)
            if existing and existing is not current:
                errors["ean"] = "Ya existe un producto con ese EAN."

        target_price = None
        raw_target = (form.get("target_price") or "").replace(".", "").replace(",", "").replace("$", "").strip()
        if raw_target:
            try:
                target_price = float(raw_target)
                if target_price <= 0:
                    raise ValueError
            except ValueError:
                errors["target_price"] = "El precio objetivo debe ser un número positivo."

        manual_urls = {}
        for store in self.stores.active():
            url = (form.get(f"url_{store.id}") or "").strip()
            if url:
                if not url.startswith(("http://", "https://")):
                    errors[f"url_{store.id}"] = "La URL debe empezar por http:// o https://"
                manual_urls[store.id] = url

        if errors:
            raise ValidationError(errors)
        return ProductData(
            name=name,
            brand=(form.get("brand") or "").strip() or None,
            category=(form.get("category") or "").strip() or None,
            ean=ean,
            target_price=target_price,
            manual_urls=manual_urls,
        )

    def create(self, data: ProductData) -> Product:
        product = Product(
            name=data.name, brand=data.brand, category=data.category,
            ean=data.ean, target_price=data.target_price,
        )
        self.products.add(product)
        self._apply_urls(product, data.manual_urls)
        self.products.commit()
        return product

    def update(self, product: Product, data: ProductData) -> Product:
        product.name = data.name
        product.brand = data.brand
        product.category = data.category
        product.ean = data.ean
        product.target_price = data.target_price
        self._apply_urls(product, data.manual_urls)
        self.products.commit()
        return product

    def delete(self, product: Product) -> None:
        self.products.delete(product)
        self.products.commit()

    def _apply_urls(self, product: Product, urls: dict[int, str]) -> None:
        """Crea o actualiza la oferta de cada tienda para la que se indicó URL."""
        for store_id, url in urls.items():
            listing = self.listings.find(product.id, store_id) if product.id else None
            if listing:
                listing.url = url
            else:
                self.listings.add(Listing(product=product, store=self.stores.get(store_id), url=url))
