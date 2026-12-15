"""Servicio que captura precios de todas las tiendas y los guarda."""

import json
import logging
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from app.models import Listing, PriceRecord, Product
from app.repositories import ListingRepository, PriceRepository, ProductRepository, StoreRepository
from app.services.alert_service import AlertService
from app.sources import ListingRef, PriceQuote, PriceSourceError, SourceFactory

logger = logging.getLogger(__name__)


@dataclass
class CaptureSummary:
    """Resumen de una ronda de captura de precios."""

    started_at: datetime
    finished_at: datetime | None = None
    saved: int = 0
    not_found: int = 0
    errors: list[str] = field(default_factory=list)
    alerts: int = 0
    snapshot_file: str | None = None

    @property
    def duration_seconds(self) -> float:
        end = self.finished_at or datetime.now()
        return round((end - self.started_at).total_seconds(), 1)

    def to_dict(self) -> dict:
        return {
            "started_at": self.started_at.isoformat(timespec="seconds"),
            "duration_seconds": self.duration_seconds,
            "saved": self.saved,
            "not_found": self.not_found,
            "errors": self.errors,
            "alerts": self.alerts,
            "snapshot_file": self.snapshot_file,
        }


class TrackerService:
    """Coordina la captura de precios.

    Las consultas HTTP a las tiendas se hacen en paralelo con un
    ``ThreadPoolExecutor`` (son operaciones de E/S, así que los hilos ayudan).
    Las escrituras en la base de datos se hacen después, en el hilo que llamó
    al servicio, porque la sesión de SQLAlchemy no es segura entre hilos.
    """

    def __init__(
        self,
        factory: SourceFactory,
        alert_service: AlertService,
        captures_dir: Path,
        max_workers: int = 6,
        history_days: int = 30,
        stores: StoreRepository | None = None,
        listings: ListingRepository | None = None,
        prices: PriceRepository | None = None,
        products: ProductRepository | None = None,
    ):
        self.factory = factory
        self.alert_service = alert_service
        self.captures_dir = Path(captures_dir)
        self.max_workers = max_workers
        self.history_days = history_days
        self.stores = stores or StoreRepository()
        self.listings = listings or ListingRepository()
        self.prices = prices or PriceRepository()
        self.products = products or ProductRepository()

    # ------------------------------------------------------------------ captura
    def capture_all(self, write_snapshot: bool = True) -> CaptureSummary:
        """Consulta todas las ofertas activas y registra sus precios."""
        summary = CaptureSummary(started_at=datetime.now())
        listings = {listing.id: listing for listing in self.listings.active()}
        refs = [self._to_ref(listing) for listing in listings.values()]

        results = self._fetch_parallel(refs, summary)

        captured_at = datetime.now().replace(microsecond=0)
        snapshot, new_alerts = [], []
        for ref, quote in results:
            listing = listings[ref.listing_id]
            if quote is None or quote.price is None:
                summary.not_found += 1
                continue
            record = self._save_record(listing, quote, captured_at)
            new_alerts += self._evaluate_alerts(listing, record)
            snapshot.append(self._snapshot_row(listing, record))
            summary.saved += 1

        self.prices.commit()
        self.alert_service.notify(new_alerts)
        summary.alerts = len(new_alerts)
        summary.finished_at = datetime.now()

        if write_snapshot and snapshot:
            summary.snapshot_file = str(self._write_snapshot(captured_at, snapshot, summary))
        logger.info("Captura terminada: %s", summary.to_dict())
        return summary

    def _fetch_parallel(self, refs: list[ListingRef], summary: CaptureSummary) -> list[tuple[ListingRef, PriceQuote | None]]:
        results = []
        with ThreadPoolExecutor(max_workers=self.max_workers, thread_name_prefix="price-fetch") as pool:
            futures = {pool.submit(self._fetch_one, ref): ref for ref in refs}
            for future in as_completed(futures):
                ref = futures[future]
                try:
                    results.append((ref, future.result()))
                except PriceSourceError as error:
                    summary.errors.append(f"{ref.store_slug}: {error}")
                    logger.warning("No se pudo consultar %s: %s", ref.store_slug, error)
        return results

    def _fetch_one(self, ref: ListingRef) -> PriceQuote | None:
        """Se ejecuta en un hilo del pool: solo usa datos simples, nunca la sesión de BD."""
        return self.factory.create(ref.source_type, ref.base_url).fetch(ref)

    @staticmethod
    def _to_ref(listing: Listing) -> ListingRef:
        last = listing.latest_record()
        return ListingRef(
            listing_id=listing.id,
            store_slug=listing.store.slug,
            source_type=listing.store.source_type,
            base_url=listing.store.base_url,
            ean=listing.product.ean,
            url=listing.url,
            external_id=listing.external_id,
            last_price=last.price if last else None,
        )

    def _save_record(self, listing: Listing, quote: PriceQuote, captured_at: datetime) -> PriceRecord:
        if quote.url and not listing.url:
            listing.url = quote.url
        if quote.external_id and not listing.external_id:
            listing.external_id = quote.external_id
        record = PriceRecord(
            listing=listing,
            price=quote.price,
            list_price=quote.list_price,
            available=quote.available,
            captured_at=captured_at,
            source=listing.store.source_type,
        )
        self.prices.add(record)
        return record

    def _evaluate_alerts(self, listing: Listing, record: PriceRecord):
        since = record.captured_at - timedelta(days=self.history_days)
        previous = [r for r in listing.records if r is not record and r.captured_at >= since]
        observed = [r.price for r in self.prices.history(listing.product_id, start=since)]
        if record.price not in observed:
            observed.append(record.price)
        return self.alert_service.evaluate(listing, record, previous, observed)

    @staticmethod
    def _snapshot_row(listing: Listing, record: PriceRecord) -> dict:
        return {
            "store": listing.store.slug,
            "ean": listing.product.ean,
            "product": listing.product.name,
            "price": record.price,
            "list_price": record.list_price,
            "available": record.available,
            "url": listing.url,
        }

    def _write_snapshot(self, captured_at: datetime, rows: list[dict], summary: CaptureSummary) -> Path:
        """Guarda la captura en JSON: sirve de respaldo y de evidencia de los datos reales."""
        self.captures_dir.mkdir(parents=True, exist_ok=True)
        path = self.captures_dir / f"capture_{captured_at:%Y-%m-%d_%H%M}.json"
        payload = {"captured_at": captured_at.isoformat(), "errors": summary.errors, "records": rows}
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return path

    # ------------------------------------------------------------ reconstrucción
    def replay_alerts(self) -> int:
        """Recalcula las alertas recorriendo el historial guardado en orden de fecha.

        Se usa al reconstruir la base de datos desde ``data/captures`` (Railway,
        GitHub Actions): los JSON guardan precios, no alertas. Cada precio se
        evalúa solo con lo que se conocía en su momento y no se envía ninguna
        notificación, porque son alertas del pasado.
        """
        by_listing: dict[int, list[PriceRecord]] = defaultdict(list)
        by_product: dict[int, list[PriceRecord]] = defaultdict(list)
        created = 0
        for record in self.prices.all_ordered():
            listing = record.listing
            since = record.captured_at - timedelta(days=self.history_days)
            previous = [r for r in by_listing[listing.id] if r.captured_at >= since]
            observed = [r.price for r in by_product[listing.product_id] if r.captured_at >= since]
            observed.append(record.price)
            for alert in self.alert_service.evaluate(listing, record, previous, observed):
                alert.created_at = record.captured_at
                created += 1
            by_listing[listing.id].append(record)
            by_product[listing.product_id].append(record)
        self.prices.commit()
        return created

    # --------------------------------------------------------------- búsqueda
    def discover_new_products(self) -> list[tuple[Product, list[Listing]]]:
        """Busca en las tiendas los productos que todavía no tienen ofertas.

        Son los productos recién agregados al seed: sin ofertas (listings),
        ``capture_all`` no los consultaría y nunca recibirían precio. Solo se
        buscan los que no tienen ninguna, para no repetir consultas a las
        tiendas en cada captura.
        """
        results = []
        for product in self.products.list_all():
            if not product.listings:
                results.append((product, self.discover_listings(product)))
        return results

    def discover_listings(self, product: Product) -> list[Listing]:
        """Busca el producto por EAN en las tiendas que lo permiten y crea sus ofertas."""
        if not product.ean:
            return []
        created = []
        for store in self.stores.active():
            source = self.factory.create(store.source_type, store.base_url)
            if not source.supports_ean_lookup or self.listings.find(product.id, store.id):
                continue
            ref = ListingRef(0, store.slug, store.source_type, store.base_url, ean=product.ean)
            try:
                quote = source.fetch(ref)
            except PriceSourceError as error:
                logger.warning("No se pudo buscar en %s: %s", store.slug, error)
                continue
            if quote:
                listing = Listing(product=product, store=store, url=quote.url, external_id=quote.external_id)
                self.listings.add(listing)
                created.append(listing)
        self.listings.commit()
        return created
