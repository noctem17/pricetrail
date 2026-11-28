"""Fábrica de la aplicación Flask de PriceTrail.

La aplicación sigue el patrón Modelo-Vista-Controlador:

* ``app/models``      → Modelo: entidades y persistencia con SQLAlchemy.
* ``app/views``       → Vista: plantillas Jinja2 y archivos estáticos.
* ``app/controllers`` → Controlador: blueprints de Flask que atienden las rutas.

La lógica de negocio vive en ``app/services`` y el acceso a datos en
``app/repositories``, para que los controladores sean delgados.
"""

import os
from pathlib import Path

import truststore
from flask import Flask

from app.extensions import db
from app.settings import Settings

# Usa los certificados del sistema operativo (algunas tiendas no envían la
# cadena completa y requests fallaría con el paquete certifi por defecto).
truststore.inject_into_ssl()

VIEWS_DIR = Path(__file__).resolve().parent / "views"


def create_app(settings: Settings | None = None, testing: bool = False) -> Flask:
    """Crea y configura una instancia de la aplicación."""
    settings = settings or Settings()
    app = Flask(
        __name__,
        template_folder=str(VIEWS_DIR / "templates"),
        static_folder=str(VIEWS_DIR / "static"),
    )

    if testing:
        app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"
        app.config["TESTING"] = True
    else:
        db_path = settings.path_for("database_path")
        db_path.parent.mkdir(parents=True, exist_ok=True)
        app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{db_path}"

    # En producción la clave se define con la variable de entorno PRICETRAIL_SECRET_KEY.
    app.config["SECRET_KEY"] = os.getenv("PRICETRAIL_SECRET_KEY", "pricetrail-dev")
    app.extensions["pricetrail_settings"] = settings

    db.init_app(app)

    from app import models  # noqa: F401  (registra los modelos)
    from app.controllers import register_controllers
    from app.services.container import ServiceContainer
    from app.services.formatting import cop
    from app.services.scheduler import PriceScheduler

    container = ServiceContainer(settings)
    scheduler = PriceScheduler(
        app,
        capture_job=lambda: container.tracker().capture_all(),
        interval_minutes=settings.get("scheduler.interval_minutes", 360),
        run_on_start=settings.get("scheduler.run_on_start", False),
    )
    app.extensions["pricetrail_container"] = container
    app.extensions["pricetrail_scheduler"] = scheduler
    app.jinja_env.filters["cop"] = cop

    register_controllers(app)

    with app.app_context():
        db.create_all()

    return app
