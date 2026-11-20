"""Capa Controlador (C de MVC): blueprints que atienden las peticiones HTTP.

Cada controlador recibe la petición, delega el trabajo a los servicios y
elige la vista (plantilla) o respuesta JSON que se devuelve al cliente.
"""

from datetime import datetime, time

from flask import Flask, current_app

from app.repositories import AlertRepository


def services():
    """Contenedor de servicios de la aplicación actual."""
    return current_app.extensions["pricetrail_container"]


def scheduler():
    """Planificador de capturas de la aplicación actual."""
    return current_app.extensions["pricetrail_scheduler"]


def parse_date(value: str | None, end_of_day: bool = False) -> datetime | None:
    """Convierte ``AAAA-MM-DD`` (de un campo de fecha) en datetime; ``None`` si es inválido."""
    if not value:
        return None
    try:
        day = datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None
    return datetime.combine(day, time.max if end_of_day else time.min)


def register_controllers(app: Flask) -> None:
    from app.controllers.alerts_controller import alerts_bp
    from app.controllers.api_controller import api_bp
    from app.controllers.dashboard_controller import dashboard_bp
    from app.controllers.data_controller import data_bp
    from app.controllers.products_controller import products_bp

    for blueprint in (dashboard_bp, products_bp, alerts_bp, data_bp, api_bp):
        app.register_blueprint(blueprint)

    @app.context_processor
    def inject_globals():
        return {"unread_alerts": AlertRepository().unread_count(), "capture_busy": scheduler().busy}
