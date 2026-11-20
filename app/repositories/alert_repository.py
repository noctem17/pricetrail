"""Acceso a datos de alertas."""

from app.extensions import db
from app.models import Alert
from app.repositories.base_repository import BaseRepository


class AlertRepository(BaseRepository[Alert]):
    model = Alert

    def recent(self, only_unread: bool = False, limit: int = 200) -> list[Alert]:
        query = db.select(Alert).order_by(Alert.created_at.desc()).limit(limit)
        if only_unread:
            query = query.where(Alert.read.is_(False))
        return list(self.session.scalars(query))

    def for_product(self, product_id: int, limit: int = 10) -> list[Alert]:
        query = db.select(Alert).where(Alert.product_id == product_id).order_by(Alert.created_at.desc()).limit(limit)
        return list(self.session.scalars(query))

    def unread_count(self) -> int:
        return self.session.scalar(db.select(db.func.count(Alert.id)).where(Alert.read.is_(False)))

    def last_for(self, listing_id: int, kind: str) -> Alert | None:
        query = (
            db.select(Alert)
            .where(Alert.listing_id == listing_id, Alert.kind == kind)
            .order_by(Alert.created_at.desc())
            .limit(1)
        )
        return self.session.scalar(query)

    def mark_all_read(self) -> None:
        self.session.execute(db.update(Alert).where(Alert.read.is_(False)).values(read=True))
