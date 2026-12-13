"""Modelo de producto seguido por el usuario."""

from datetime import datetime

from app.extensions import db


class Product(db.Model):
    """Producto que el usuario quiere vigilar, con un precio objetivo.

    Un mismo producto (identificado por su código EAN) puede venderse en
    varias tiendas; cada una de esas ofertas es un ``Listing``.
    """

    __tablename__ = "products"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    brand = db.Column(db.String(60))
    category = db.Column(db.String(60))
    ean = db.Column(db.String(20), unique=True)
    target_price = db.Column(db.Float)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    listings = db.relationship("Listing", back_populates="product", cascade="all, delete-orphan")
    alerts = db.relationship("Alert", back_populates="product", cascade="all, delete-orphan")

    def latest_prices(self) -> list:
        """Último registro de precio de cada tienda donde se vende el producto."""
        records = [listing.latest_record() for listing in self.listings]
        return [record for record in records if record is not None]

    def best_current_record(self):
        """Registro con el precio actual más bajo entre todas las tiendas."""
        available = [record for record in self.latest_prices() if record.available]
        return min(available, key=lambda record: record.price, default=None)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "brand": self.brand,
            "category": self.category,
            "ean": self.ean,
            "target_price": self.target_price,
        }

    def __repr__(self) -> str:
        return f"<Product {self.name!r}>"
