from app.repositories import ProductRepository


def test_pages_load(client, catalog):
    product_id = catalog["product"].id
    for url in ["/", "/products/", f"/products/{product_id}", "/products/new", "/alerts/", "/data/"]:
        assert client.get(url).status_code == 200, url


def test_unknown_product_returns_404(client):
    assert client.get("/products/999").status_code == 404


def test_create_product_with_validation_errors(client, catalog):
    response = client.post("/products/new", data={"name": "TV", "ean": "abc", "target_price": "-1"})
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "al menos 3 caracteres" in html
    assert "entre 8 y 14 dígitos" in html


def test_create_edit_and_delete_product(client, catalog):
    store_id = catalog["store_a"].id
    response = client.post("/products/new", data={
        "name": "Freidora de aire 4L", "category": "Electrodomésticos",
        "target_price": "200.000", f"url_{store_id}": "https://a.test/freidora",
    })
    assert response.status_code == 302
    product = ProductRepository().search("Freidora")[0]
    assert product.target_price == 200000
    assert product.listings[0].url == "https://a.test/freidora"

    client.post(f"/products/{product.id}/edit", data={"name": "Freidora de aire 4.5L", "target_price": "180000"})
    assert ProductRepository().get(product.id).name == "Freidora de aire 4.5L"

    client.post(f"/products/{product.id}/delete")
    assert ProductRepository().get(product.id) is None


def test_history_api_returns_series(client, catalog, tmp_path):
    from tests.test_tracker_and_files import make_tracker

    make_tracker(tmp_path).capture_all(write_snapshot=False)
    data = client.get(f"/api/products/{catalog['product'].id}/history").get_json()
    assert len(data["labels"]) == 1
    assert {serie["slug"] for serie in data["series"]} == {"olimpica", "panamericana"}
    assert data["target_price"] == 900_000
