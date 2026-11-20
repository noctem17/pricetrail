"""API JSON que consumen las gráficas del navegador (cliente-servidor)."""

from flask import Blueprint, jsonify, request

from app.controllers import parse_date, scheduler, services
from app.repositories import PriceRepository, ProductRepository

api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.get("/products/<int:product_id>/history")
def product_history(product_id: int):
    product = ProductRepository().get_or_404(product_id)
    start = parse_date(request.args.get("start"))
    end = parse_date(request.args.get("end"), end_of_day=True)
    return jsonify(services().reports().chart_data(product, start, end))


@api_bp.get("/status")
def status():
    sched = scheduler()
    return jsonify({
        "scheduler_running": sched.running,
        "capture_in_progress": sched.busy,
        "last_run": sched.last_run.isoformat(timespec="seconds") if sched.last_run else None,
        "next_run": sched.next_run.isoformat(timespec="seconds") if sched.next_run else None,
        "last_summary": sched.last_summary,
        "price_records": PriceRepository().count(),
    })
