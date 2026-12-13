"""Controlador de alertas."""

from flask import Blueprint, flash, redirect, render_template, request, url_for

from app.models import AlertKind
from app.repositories import AlertRepository

alerts_bp = Blueprint("alerts", __name__, url_prefix="/alerts")


@alerts_bp.get("/")
def list_alerts():
    kind = request.args.get("kind", "")
    only_unread = request.args.get("unread") == "1"
    alerts = AlertRepository().recent(only_unread=only_unread, limit=300)
    if kind:
        alerts = [alert for alert in alerts if alert.kind == kind]
    return render_template("alerts/list.html", alerts=alerts, kinds=AlertKind.LABELS, kind=kind, only_unread=only_unread)


@alerts_bp.post("/read-all")
def mark_all_read():
    repo = AlertRepository()
    repo.mark_all_read()
    repo.commit()
    flash("Todas las alertas quedaron como leídas.", "success")
    return redirect(url_for("alerts.list_alerts"))


@alerts_bp.post("/<int:alert_id>/delete")
def delete_alert(alert_id: int):
    repo = AlertRepository()
    repo.delete(repo.get_or_404(alert_id))
    repo.commit()
    return redirect(request.referrer or url_for("alerts.list_alerts"))
