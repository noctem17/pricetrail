"""Acceso a datos de tiendas."""

from app.extensions import db
from app.models import Store
from app.repositories.base_repository import BaseRepository


class StoreRepository(BaseRepository[Store]):
    model = Store

    def by_slug(self, slug: str) -> Store | None:
        return self.session.scalar(db.select(Store).where(Store.slug == slug))

    def active(self) -> list[Store]:
        return list(self.session.scalars(db.select(Store).where(Store.active.is_(True)).order_by(Store.name)))
