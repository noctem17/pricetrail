"""Punto de entrada de PriceTrail.

Uso:
    python main.py                      Inicia el servidor web y el planificador
    python main.py seed                 Carga tiendas/productos de config/seed_products.json
    python main.py collect              Captura precios una vez (para tareas programadas)
    python main.py import-captures      Reconstruye la BD desde data/captures/*.json
    python main.py import-csv ARCHIVO   Importa precios desde un CSV
    python main.py export               Exporta historial (CSV) y catálogo (JSON) a data/output
    python main.py test-telegram        Envía un mensaje de prueba al bot de Telegram
"""

import argparse
import logging
import sys
from datetime import datetime

import requests

from app import create_app
from app.notifiers import TelegramNotifier
from app.repositories import AlertRepository, ProductRepository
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


def rebuild(container: ServiceContainer, settings: Settings) -> None:
    """Arma la base de datos sin internet: catálogo del seed + historial de data/captures.

    Se usa al desplegar (Railway, GitHub Actions), donde la base de datos no se
    guarda entre ejecuciones y los JSON del repositorio son la fuente de los datos.
    Si la base no tiene alertas, se recalculan recorriendo el historial.
    """
    service = container.import_export()
    stores, products = service.load_catalog(SEED_FILE)
    records = service.import_captures(settings.path_for("captures_dir"))
    alerts = 0
    if not AlertRepository().list_all():
        alerts = container.tracker().replay_alerts()
    print(f"Tiendas nuevas: {stores} · Productos nuevos: {products} · "
          f"Precios importados: {records} · Alertas recalculadas: {alerts}")


def collect(container: ServiceContainer) -> None:
    # Antes de capturar, busca en las tiendas los productos que no tienen listings
    # (productos nuevos del seed); sin listing, capture_all no les sacaría precio.
    tracker = container.tracker()
    for product in ProductRepository().list_all():
        if not product.listings:
            found = tracker.discover_listings(product)
            print(f"Producto nuevo {product.name}: {len(found)} tiendas")
    summary = tracker.capture_all()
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


def test_telegram(settings: Settings) -> int:
    """Envía un mensaje de prueba para comprobar que el bot de Telegram está configurado."""
    telegram = TelegramNotifier.from_env(
        settings.get("notifications.telegram.token_env"),
        settings.get("notifications.telegram.chat_id_env"),
    )
    if telegram is None:
        print("Faltan las variables PRICETRAIL_TELEGRAM_TOKEN y/o PRICETRAIL_TELEGRAM_CHAT_ID.")
        return 1
    try:
        telegram.send("Prueba de PriceTrail", "Si lees esto, las alertas por Telegram funcionan.")
    except requests.RequestException:
        print("No se pudo enviar el mensaje. Revisa el token, el chat_id y la conexión a internet.")
        return 1
    print("Mensaje enviado. Revisa Telegram.")
    return 0


def run_server(app, settings: Settings) -> None:
    if settings.get("scheduler.enabled", True):
        app.extensions["pricetrail_scheduler"].start()
    # use_reloader=False: el recargador de Flask lanzaría el planificador dos veces.
    app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="PriceTrail: monitor de historial de precios")
    parser.add_argument(
        "command", nargs="?", default="run",
        choices=["run", "seed", "collect", "import-captures", "rebuild", "import-csv", "export", "test-telegram"],
    )
    parser.add_argument("file", nargs="?", help="archivo CSV para import-csv")
    args = parser.parse_args(argv)

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # tildes correctas en la consola de Windows

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = Settings()
    app = create_app(settings)
    container: ServiceContainer = app.extensions["pricetrail_container"]

    if args.command == "run":
        run_server(app, settings)
        return 0

    with app.app_context():
        if args.command == "seed":
            seed(container)
        elif args.command == "collect":
            collect(container)
        elif args.command == "rebuild":
            rebuild(container, settings)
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
        elif args.command == "test-telegram":
            return test_telegram(settings)
    return 0


if __name__ == "__main__":
    sys.exit(main())
