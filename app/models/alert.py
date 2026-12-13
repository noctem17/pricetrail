"""Modelo de alerta generada por el sistema."""

from datetime import datetime

from app.extensions import db


class AlertKind:
    """Tipos de alerta que puede generar el motor de reglas."""

    TARGET_REACHED = "target_reached"
    NEW_LOW = "new_low"
    INFLATED_DISCOUNT = "inflated_discount"
    PRICE_HIKE = "price_hike"

    LABELS = {
        TARGET_REACHED: "Precio objetivo alcanzado",
        NEW_LOW: "Nuevo mínimo histórico",
        INFLATED_DISCOUNT: "Descuento inflado",
        PRICE_HIKE: "Subida de precio",
    }


class Alert(db.Model):
    """Aviso para el usuario sobre un cambio relevante en el precio."""

    __tablename__ = "alerts"

    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=False)
    listing_id = db.Column(db.Integer, db.ForeignKey("listings.id"))
    kind = db.Column(db.String(30), nullable=False)
    message = db.Column(db.String(400), nullable=False)
    price = db.Column(db.Float)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now, index=True)
    read = db.Column(db.Boolean, nullable=False, default=False)

    product = db.relationship("Product", back_populates="alerts")
    listing = db.relationship("Listing")

    @property
    def label(self) -> str:
        return AlertKind.LABELS.get(self.kind, self.kind)

    def __repr__(self) -> str:
        return f"<Alert {self.kind} product={self.product_id}>"
