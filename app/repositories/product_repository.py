"""Acceso a datos de productos y sus ofertas por tienda."""

from app.extensions import db
from app.models import Listing, Product, Store
from app.repositories.base_repository import BaseRepository


class ProductRepository(BaseRepository[Product]):
    model = Product

    def by_ean(self, ean: str) -> Product | None:
        return self.session.scalar(db.select(Product).where(Product.ean == ean))

    def search(self, text: str = "", category: str = "") -> list[Product]:
        query = db.select(Product).order_by(Product.category, Product.name)
        if text:
            pattern = f"%{text}%"
            query = query.where(Product.name.ilike(pattern) | Product.brand.ilike(pattern))
        if category:
            query = query.where(Product.category == category)
        return list(self.session.scalars(query))

    def categories(self) -> list[str]:
        query = db.select(Product.category).distinct().where(Product.category.is_not(None)).order_by(Product.category)
        return list(self.session.scalars(query))


class ListingRepository(BaseRepository[Listing]):
    model = Listing

    def find(self, product_id: int, store_id: int) -> Listing | None:
        query = db.select(Listing).where(Listing.product_id == product_id, Listing.store_id == store_id)
        return self.session.scalar(query)

    def active(self) -> list[Listing]:
        query = (
            db.select(Listing)
            .join(Store)
            .where(Listing.active.is_(True), Store.active.is_(True))
        )
        return list(self.session.scalars(query))
