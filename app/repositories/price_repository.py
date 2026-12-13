"""Acceso a datos del historial de precios."""

from datetime import datetime, timedelta

from app.extensions import db
from app.models import Listing, PriceRecord
from app.repositories.base_repository import BaseRepository


class PriceRepository(BaseRepository[PriceRecord]):
    model = PriceRecord

    def history(self, product_id: int, start: datetime | None = None, end: datetime | None = None) -> list[PriceRecord]:
        """Registros de un producto (todas las tiendas) dentro de un rango de fechas."""
        query = (
            db.select(PriceRecord)
            .join(Listing)
            .where(Listing.product_id == product_id)
            .order_by(PriceRecord.captured_at)
        )
        if start:
            query = query.where(PriceRecord.captured_at >= start)
        if end:
            query = query.where(PriceRecord.captured_at <= end)
        return list(self.session.scalars(query))

    def for_listing(self, listing_id: int, days: int | None = None) -> list[PriceRecord]:
        query = db.select(PriceRecord).where(PriceRecord.listing_id == listing_id).order_by(PriceRecord.captured_at)
        if days:
            query = query.where(PriceRecord.captured_at >= datetime.now() - timedelta(days=days))
        return list(self.session.scalars(query))

    def exists(self, listing_id: int, captured_at: datetime) -> bool:
        query = db.select(PriceRecord.id).where(
            PriceRecord.listing_id == listing_id, PriceRecord.captured_at == captured_at
        )
        return self.session.scalar(query) is not None

    def all_ordered(self) -> list[PriceRecord]:
        return list(self.session.scalars(db.select(PriceRecord).order_by(PriceRecord.captured_at)))

    def count(self) -> int:
        return self.session.scalar(db.select(db.func.count(PriceRecord.id)))
