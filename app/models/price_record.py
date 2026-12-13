"""Modelo de registro histórico de precio."""

from datetime import datetime

from app.extensions import db


class PriceRecord(db.Model):
    """Precio observado de un producto en una tienda en un momento dado.

    ``list_price`` es el precio "antes" que anuncia la tienda; se guarda para
    poder comparar el descuento anunciado con el historial real.
    """

    __tablename__ = "price_records"

    id = db.Column(db.Integer, primary_key=True)
    listing_id = db.Column(db.Integer, db.ForeignKey("listings.id"), nullable=False, index=True)
    price = db.Column(db.Float, nullable=False)
    list_price = db.Column(db.Float)
    available = db.Column(db.Boolean, nullable=False, default=True)
    captured_at = db.Column(db.DateTime, nullable=False, default=datetime.now, index=True)
    source = db.Column(db.String(20), nullable=False, default="vtex")

    listing = db.relationship("Listing", back_populates="records")

    @property
    def announced_discount_percent(self) -> float:
        """Descuento que anuncia la tienda respecto a su propio precio "antes"."""
        if not self.list_price or self.list_price <= self.price:
            return 0.0
        return round((1 - self.price / self.list_price) * 100, 1)

    def to_dict(self) -> dict:
        return {
            "store": self.listing.store.slug,
            "ean": self.listing.product.ean,
            "price": self.price,
            "list_price": self.list_price,
            "available": self.available,
            "captured_at": self.captured_at.isoformat(timespec="seconds"),
            "source": self.source,
        }

    def __repr__(self) -> str:
        return f"<PriceRecord listing={self.listing_id} price={self.price}>"
