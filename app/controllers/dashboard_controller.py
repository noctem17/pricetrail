"""Controlador del tablero principal."""

import os

from flask import Blueprint, flash, redirect, render_template, url_for

from app.controllers import scheduler, services
from app.repositories import AlertRepository, PriceRepository, ProductRepository

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.get("/")
def index():
    reports = services().reports()
    summaries = [reports.summarize(product) for product in ProductRepository().search()]
    inflated = [
        (summary, offer)
        for summary in summaries
        for offer in summary.offers
        if offer.discount and offer.discount.is_inflated
    ]
    inflated.sort(key=lambda pair: pair[1].discount.announced_percent - pair[1].discount.real_percent, reverse=True)

    return render_template(
        "dashboard.html",
        summaries=summaries,
        inflated=inflated[:6],
        inflated_total=len(inflated),
        records_count=PriceRepository().count(),
        recent_alerts=AlertRepository().recent(limit=5),
        scheduler=scheduler(),
        # Texto para despliegues donde las capturas las programa otro servicio (GitHub Actions).
        external_schedule=os.getenv("PRICETRAIL_CAPTURE_SCHEDULE"),
    )


@dashboard_bp.post("/capture")
def capture():
    """Lanza una captura inmediata en segundo plano."""
    if scheduler().run_in_background():
        flash("Captura de precios iniciada. Recarga la página en unos segundos.", "info")
    else:
        flash("Ya hay una captura en curso.", "warning")
    return redirect(url_for("dashboard.index"))
