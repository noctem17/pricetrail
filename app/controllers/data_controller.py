"""Controlador de importación y exportación de archivos."""

import tempfile
from datetime import datetime
from pathlib import Path

from flask import Blueprint, current_app, flash, redirect, render_template, request, send_file, url_for

from app.controllers import services

data_bp = Blueprint("data", __name__, url_prefix="/data")


def _output_dir() -> Path:
    return current_app.extensions["pricetrail_settings"].path_for("output_dir")


@data_bp.get("/")
def index():
    return render_template("data/index.html")


@data_bp.get("/export/history.csv")
def export_history():
    product_id = request.args.get("product_id", type=int)
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    path = services().import_export().export_history_csv(_output_dir() / f"price_history_{stamp}.csv", product_id)
    return send_file(path, as_attachment=True, download_name=path.name)


@data_bp.get("/export/catalog.json")
def export_catalog():
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    path = services().import_export().export_catalog(_output_dir() / f"catalog_{stamp}.json")
    return send_file(path, as_attachment=True, download_name=path.name)


@data_bp.post("/import")
def import_csv():
    upload = request.files.get("file")
    if not upload or not upload.filename.lower().endswith(".csv"):
        flash("Selecciona un archivo .csv", "warning")
        return redirect(url_for("data.index"))

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "upload.csv"
        upload.save(path)
        try:
            imported, rejected = services().import_export().import_history_csv(path)
        except (UnicodeDecodeError, KeyError) as error:
            flash(f"No se pudo leer el CSV: {error}", "danger")
            return redirect(url_for("data.index"))

    flash(f"Se importaron {imported} registros de precio.", "success")
    for message in rejected[:10]:
        flash(message, "warning")
    return redirect(url_for("data.index"))
