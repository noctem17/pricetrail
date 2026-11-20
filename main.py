"""Punto de entrada de PriceTrail.

Uso:
    python main.py                      Inicia el servidor web y el planificador
    python main.py seed                 Carga tiendas/productos de config/seed_products.json
    python main.py collect              Captura precios una vez (para tareas programadas)
    python main.py import-captures      Reconstruye la BD desde data/captures/*.json
    python main.py import-csv ARCHIVO   Importa precios desde un CSV
    python main.py export               Exporta historial (CSV) y catálogo (JSON) a data/output
"""

import argparse
import logging
import sys
from datetime import datetime

from app import create_app
from app.repositories import ProductRepository
from app.services.container import ServiceContainer
from app.settings import BASE_DIR, Settings

SEED_FILE = BASE_DIR / "config" / "seed_products.json"


def seed(container: ServiceContainer) -> None:
    stores, products = container.import_export().load_catalog(SEED_FILE)
    print(f"Tiendas nuevas: {stores} · Productos nuevos: {products}")
    tracker = container.tracker()
    for product in ProductRepository().list_all():
        found = tracker.discover_listings(product)
        if found:
            print(f"  {product.name}: {', '.join(listing.store.name for listing in found)}")


def collect(container: ServiceContainer) -> None:
    summary = container.tracker().capture_all()
    print(
        f"Precios guardados: {summary.saved} · No encontrados: {summary.not_found} · "
        f"Errores: {len(summary.errors)} · Alertas: {summary.alerts} · {summary.duration_seconds}s"
    )
    for error in summary.errors:
        print("  ERROR", error)
    if summary.snapshot_file:
        print("Captura guardada en", summary.snapshot_file)


def export(container: ServiceContainer, settings: Settings) -> None:
    output = settings.path_for("output_dir")
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    service = container.import_export()
    print("Historial:", service.export_history_csv(output / f"price_history_{stamp}.csv"))
    print("Catálogo:", service.export_catalog(output / f"catalog_{stamp}.json"))


def run_server(app, container: ServiceContainer, settings: Settings) -> None:
    from app.services.scheduler import PriceScheduler

    scheduler = PriceScheduler(
        app,
        capture_job=lambda: container.tracker().capture_all(),
        interval_minutes=settings.get("scheduler.interval_minutes", 360),
        run_on_start=settings.get("scheduler.run_on_start", False),
    )
    app.extensions["pricetrail_scheduler"] = scheduler
    if settings.get("scheduler.enabled", True):
        scheduler.start()
    # use_reloader=False: el recargador de Flask lanzaría el planificador dos veces.
    app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="PriceTrail: monitor de historial de precios")
    parser.add_argument(
        "command", nargs="?", default="run",
        choices=["run", "seed", "collect", "import-captures", "import-csv", "export"],
    )
    parser.add_argument("file", nargs="?", help="archivo CSV para import-csv")
    args = parser.parse_args(argv)

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # tildes correctas en la consola de Windows

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = Settings()
    app = create_app(settings)
    container = ServiceContainer(settings)
    app.extensions["pricetrail_container"] = container

    if args.command == "run":
        run_server(app, container, settings)
        return 0

    with app.app_context():
        if args.command == "seed":
            seed(container)
        elif args.command == "collect":
            collect(container)
        elif args.command == "import-captures":
            count = container.import_export().import_captures(settings.path_for("captures_dir"))
            print(f"Registros importados: {count}")
        elif args.command == "import-csv":
            if not args.file:
                parser.error("import-csv necesita la ruta del archivo")
            count, rejected = container.import_export().import_history_csv(args.file)
            print(f"Registros importados: {count}")
            for message in rejected:
                print("  RECHAZADA", message)
        elif args.command == "export":
            export(container, settings)
    return 0


if __name__ == "__main__":
    sys.exit(main())
