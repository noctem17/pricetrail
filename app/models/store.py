"""Modelo de tienda en línea."""

from app.extensions import db


class Store(db.Model):
    """Tienda real o simulada de la que se obtienen precios.

    ``source_type`` indica qué estrategia de obtención de precios se usa
    (ver ``app.sources``).
    """

    __tablename__ = "stores"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    slug = db.Column(db.String(40), unique=True, nullable=False)
    base_url = db.Column(db.String(255), nullable=False)
    source_type = db.Column(db.String(20), nullable=False, default="vtex")
    active = db.Column(db.Boolean, nullable=False, default=True)

    listings = db.relationship("Listing", back_populates="store", cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "slug": self.slug,
            "base_url": self.base_url,
            "source_type": self.source_type,
            "active": self.active,
        }

    def __repr__(self) -> str:
        return f"<Store {self.slug}>"
