"""Controlador del CRUD de productos."""

from flask import Blueprint, flash, redirect, render_template, request, url_for

from app.controllers import parse_date, services
from app.repositories import AlertRepository, PriceRepository, ProductRepository, StoreRepository
from app.services.product_service import ValidationError

products_bp = Blueprint("products", __name__, url_prefix="/products")


@products_bp.get("/")
def list_products():
    repo = ProductRepository()
    text, category = request.args.get("q", "").strip(), request.args.get("category", "")
    reports = services().reports()
    summaries = [reports.summarize(product) for product in repo.search(text, category)]
    return render_template("products/list.html", summaries=summaries, categories=repo.categories(), q=text, category=category)


@products_bp.route("/new", methods=["GET", "POST"])
def create_product():
    product_service = services().products()
    errors, form = {}, request.form
    if request.method == "POST":
        try:
            product = product_service.create(product_service.parse_form(form))
        except ValidationError as error:
            errors = error.errors
        else:
            found = services().tracker().discover_listings(product)
            message = f"Producto creado. Encontrado en {len(found)} tienda(s)." if product.ean else "Producto creado."
            flash(message, "success")
            return redirect(url_for("products.detail", product_id=product.id))
    return render_template("products/form.html", product=None, form=form, errors=errors, stores=StoreRepository().active())


@products_bp.get("/<int:product_id>")
def detail(product_id: int):
    product = ProductRepository().get_or_404(product_id)
    start = parse_date(request.args.get("start"))
    end = parse_date(request.args.get("end"), end_of_day=True)
    summary = services().reports().summarize(product, start, end)
    return render_template(
        "products/detail.html",
        summary=summary,
        product=product,
        records=list(reversed(PriceRepository().history(product.id, start, end))),
        alerts=AlertRepository().for_product(product.id),
        start=request.args.get("start", ""),
        end=request.args.get("end", ""),
    )


@products_bp.route("/<int:product_id>/edit", methods=["GET", "POST"])
def edit_product(product_id: int):
    product = ProductRepository().get_or_404(product_id)
    product_service = services().products()
    errors = {}
    if request.method == "POST":
        form = request.form
        try:
            product_service.update(product, product_service.parse_form(form, current=product))
        except ValidationError as error:
            errors = error.errors
        else:
            flash("Producto actualizado.", "success")
            return redirect(url_for("products.detail", product_id=product.id))
    else:
        form = {
            "name": product.name, "brand": product.brand or "", "category": product.category or "",
            "ean": product.ean or "", "target_price": f"{product.target_price:.0f}" if product.target_price else "",
            **{f"url_{listing.store_id}": listing.url or "" for listing in product.listings},
        }
    return render_template("products/form.html", product=product, form=form, errors=errors, stores=StoreRepository().active())


@products_bp.post("/<int:product_id>/delete")
def delete_product(product_id: int):
    product = ProductRepository().get_or_404(product_id)
    services().products().delete(product)
    flash(f"Se eliminó «{product.name}» y su historial.", "success")
    return redirect(url_for("products.list_products"))


@products_bp.post("/<int:product_id>/discover")
def discover(product_id: int):
    product = ProductRepository().get_or_404(product_id)
    found = services().tracker().discover_listings(product)
    if found:
        flash("Nuevas tiendas: " + ", ".join(listing.store.name for listing in found), "success")
    else:
        flash("No se encontraron tiendas nuevas para este producto.", "info")
    return redirect(url_for("products.detail", product_id=product.id))
