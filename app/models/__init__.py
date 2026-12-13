"""Capa Modelo (M de MVC): entidades persistidas con SQLAlchemy."""

from app.models.alert import Alert, AlertKind
from app.models.listing import Listing
from app.models.price_record import PriceRecord
from app.models.product import Product
from app.models.store import Store

__all__ = ["Alert", "AlertKind", "Listing", "PriceRecord", "Product", "Store"]
