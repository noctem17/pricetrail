"""Importación y exportación de datos en CSV y JSON."""

import csv
import json
from datetime import datetime
from pathlib import Path

from app.models import Listing, PriceRecord, Product, Store
from app.repositories import ListingRepository, PriceRepository, ProductRepository, StoreRepository

CSV_COLUMNS = ["captured_at", "store", "ean", "product", "price", "list_price", "available"]


class ImportExportService:
    """Lee y escribe el historial (CSV), el catálogo (JSON) y las capturas guardadas."""

    def __init__(self, stores=None, products=None, listings=None, prices=None):
        self.stores = stores or StoreRepository()
        self.products = products or ProductRepository()
        self.listings = listings or ListingRepository()
        self.prices = prices or PriceRepository()

    # ------------------------------------------------------------ catálogo JSON
    def load_catalog(self, path: Path) -> tuple[int, int]:
        """Crea tiendas y productos desde un JSON (sin duplicar los existentes)."""
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        new_stores = new_products = 0
        for item in data.get("stores", []):
            if not self.stores.by_slug(item["slug"]):
                self.stores.add(Store(**item))
                new_stores += 1
        for item in data.get("products", []):
            if not item.get("ean") or not self.products.by_ean(item["ean"]):
                self.products.add(Product(**item))
                new_products += 1
        self.products.commit()
        return new_stores, new_products

    def export_catalog(self, path: Path) -> Path:
        payload = {
            "exported_at": datetime.now().isoformat(timespec="seconds"),
            "stores": [store.to_dict() for store in self.stores.list_all()],
            "products": [product.to_dict() for product in self.products.list_all()],
        }
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return path

    # ----------------------------------------------------------- historial CSV
    def export_history_csv(self, path: Path, product_id: int | None = None) -> Path:
        records = self.prices.history(product_id) if product_id else self.prices.all_ordered()
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=CSV_COLUMNS)
            writer.writeheader()
            for record in records:
                writer.writerow({
                    "captured_at": record.captured_at.isoformat(timespec="seconds"),
                    "store": record.listing.store.slug,
                    "ean": record.listing.product.ean,
                    "product": record.listing.product.name,
                    "price": record.price,
                    "list_price": record.list_price or "",
                    "available": int(record.available),
                })
        return path

    def import_history_csv(self, path: Path) -> tuple[int, list[str]]:
        """Importa precios desde un CSV con las columnas de ``CSV_COLUMNS``.

        Retorna la cantidad de registros importados y la lista de filas rechazadas.
        """
        imported, rejected = 0, []
        with Path(path).open(newline="", encoding="utf-8-sig") as file:
            for line, row in enumerate(csv.DictReader(file), start=2):
                try:
                    if self._import_row(row, source="csv"):
                        imported += 1
                except (KeyError, ValueError) as error:
                    rejected.append(f"Fila {line}: {error}")
        self.prices.commit()
        return imported, rejected

    # ------------------------------------------------------ capturas guardadas
    def import_captures(self, captures_dir: Path) -> int:
        """Reconstruye el historial a partir de los JSON de ``data/captures``."""
        imported = 0
        for file in sorted(Path(captures_dir).glob("capture_*.json")):
            payload = json.loads(file.read_text(encoding="utf-8"))
            for row in payload.get("records", []):
                row = {**row, "captured_at": payload["captured_at"]}
                if self._import_row(row, source=None):
                    imported += 1
        self.prices.commit()
        return imported

    def _import_row(self, row: dict, source: str | None) -> bool:
        store = self.stores.by_slug(row["store"].strip())
        if store is None:
            raise ValueError(f"tienda desconocida {row['store']!r}")
        product = self.products.by_ean(str(row["ean"]).strip())
        if product is None:
            if not row.get("product"):
                raise ValueError(f"producto con EAN {row['ean']} no existe")
            product = self.products.add(Product(name=row["product"], ean=str(row["ean"]).strip()))

        listing = self.listings.find(product.id, store.id) if product.id else None
        if listing is None:
            listing = self.listings.add(Listing(product=product, store=store, url=row.get("url")))
            self.listings.session.flush()

        captured_at = datetime.fromisoformat(row["captured_at"])
        if self.prices.exists(listing.id, captured_at):
            return False

        price = float(row["price"])
        if price <= 0:
            raise ValueError("el precio debe ser positivo")
        list_price = float(row["list_price"]) if row.get("list_price") not in (None, "") else None
        available = str(row.get("available", "1")).strip().lower() not in ("0", "false", "no")
        self.prices.add(PriceRecord(
            listing=listing, price=price, list_price=list_price,
            available=available, captured_at=captured_at, source=source or store.source_type,
        ))
        return True
