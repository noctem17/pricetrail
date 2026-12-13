"""Modelo que relaciona un producto con una tienda."""

from app.extensions import db


class Listing(db.Model):
    """Oferta de un producto en una tienda concreta (su URL y su historial)."""

    __tablename__ = "listings"
    __table_args__ = (db.UniqueConstraint("product_id", "store_id", name="uq_listing_product_store"),)

    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=False)
    store_id = db.Column(db.Integer, db.ForeignKey("stores.id"), nullable=False)
    url = db.Column(db.String(500))
    external_id = db.Column(db.String(60))
    active = db.Column(db.Boolean, nullable=False, default=True)

    product = db.relationship("Product", back_populates="listings")
    store = db.relationship("Store", back_populates="listings")
    records = db.relationship(
        "PriceRecord",
        back_populates="listing",
        cascade="all, delete-orphan",
        order_by="PriceRecord.captured_at",
    )

    def latest_record(self):
        return self.records[-1] if self.records else None

    def __repr__(self) -> str:
        return f"<Listing product={self.product_id} store={self.store_id}>"
