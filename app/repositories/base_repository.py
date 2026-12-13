"""Repositorio genérico con las operaciones CRUD comunes."""

from typing import Generic, TypeVar

from app.extensions import db

ModelT = TypeVar("ModelT")


class BaseRepository(Generic[ModelT]):
    """Encapsula el acceso a la base de datos para un modelo.

    Los servicios y controladores trabajan con repositorios en lugar de usar
    la sesión de SQLAlchemy directamente (patrón Repositorio).
    """

    model: type

    def __init__(self, session=None):
        self.session = session or db.session

    def get(self, entity_id: int) -> ModelT | None:
        return self.session.get(self.model, entity_id)

    def get_or_404(self, entity_id: int) -> ModelT:
        return db.get_or_404(self.model, entity_id)

    def list_all(self) -> list[ModelT]:
        return list(self.session.scalars(db.select(self.model)))

    def add(self, entity: ModelT) -> ModelT:
        self.session.add(entity)
        return entity

    def delete(self, entity: ModelT) -> None:
        self.session.delete(entity)

    def commit(self) -> None:
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
