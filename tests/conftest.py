import pytest

from app import create_app
from app.extensions import db as _db
from app.models import Listing, Product, Store


@pytest.fixture()
def app():
    app = create_app(testing=True)
    with app.app_context():
        yield app
        _db.session.remove()
        _db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def catalog(app):
    """Dos tiendas simuladas y un producto vendido en ambas."""
    store_a = Store(name="Tienda A", slug="olimpica", base_url="https://a.test", source_type="simulated")
    store_b = Store(name="Tienda B", slug="panamericana", base_url="https://b.test", source_type="simulated")
    product = Product(name="Televisor de prueba 50", brand="Marca", category="Televisores",
                      ean="7700000000001", target_price=900_000)
    listing_a = Listing(product=product, store=store_a, url="https://a.test/tv")
    listing_b = Listing(product=product, store=store_b, url="https://b.test/tv")
    _db.session.add_all([store_a, store_b, product, listing_a, listing_b])
    _db.session.commit()
    return {"product": product, "listing_a": listing_a, "listing_b": listing_b, "store_a": store_a}
