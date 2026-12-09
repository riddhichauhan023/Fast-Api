import os

os.environ["MONGO_DB"] = "ecommerce_test"
os.environ["MONGO_URI"] = "mongodb://localhost:27017/ecommerce_test"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-ecommerce-services"

from bson import ObjectId
import mongomock
import pytest
from fastapi.testclient import TestClient
from mongoengine import connect, disconnect

from app.services.product.main import app as product_app
from app.services.product_category.main import app as category_app
from app.shared.models import Product, ProductCategory
from app.shared.security import create_access_token


@pytest.fixture()
def clients():
    disconnect()
    connect(
        db="ecommerce_test",
        host="mongodb://localhost",
        mongo_client_class=mongomock.MongoClient,
        uuidRepresentation="standard",
    )
    with TestClient(category_app) as cat_client, TestClient(product_app) as prod_client:
        Product.drop_collection()
        ProductCategory.drop_collection()
        yield cat_client, prod_client
        Product.drop_collection()
        ProductCategory.drop_collection()
    disconnect()


def test_product_category_crud(clients):
    cat_client, _ = clients

    assert cat_client.get("/health").json() == {"status": "ok", "service": "product_category"}

    actor_id = str(ObjectId())
    token = create_access_token(subject=actor_id)
    headers = {"Authorization": f"Bearer {token}"}

    # Create
    create_res = cat_client.post(
        "/product-categories",
        json={"category_name": "Electronics"},
        headers=headers,
    )
    assert create_res.status_code == 201
    category = create_res.json()["data"]["category"]
    category_id = category["id"]
    assert category["category_name"] == "Electronics"

    stored = ProductCategory.objects(id=category_id).first()
    assert str(stored.created_by) == actor_id

    # Duplicate returns 409
    dup_res = cat_client.post("/product-categories", json={"category_name": "Electronics"})
    assert dup_res.status_code == 409

    # List & Get
    list_res = cat_client.get("/product-categories")
    assert list_res.status_code == 200
    assert len(list_res.json()["data"]["categories"]) == 1

    get_res = cat_client.get(f"/product-categories/{category_id}")
    assert get_res.status_code == 200
    assert get_res.json()["data"]["category"]["category_name"] == "Electronics"

    # Update
    upd_res = cat_client.put(
        f"/product-categories/{category_id}",
        json={"category_name": "Consumer Electronics"},
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["data"]["category"]["category_name"] == "Consumer Electronics"

    # Soft delete
    del_res = cat_client.delete(f"/product-categories/{category_id}")
    assert del_res.status_code == 200
    assert cat_client.get(f"/product-categories/{category_id}").status_code == 404
    assert cat_client.get("/product-categories").json()["data"]["categories"] == []

    # Invalid ObjectId returns 400
    assert cat_client.get("/product-categories/not-an-id").status_code == 400


def test_product_crud(clients):
    cat_client, prod_client = clients

    assert prod_client.get("/health").json() == {"status": "ok", "service": "product"}

    cat_res = cat_client.post("/product-categories", json={"category_name": "Accessories"})
    category_id = cat_res.json()["data"]["category"]["id"]

    # Create with all fields
    create_res = prod_client.post(
        "/products",
        json={
            "product_name": "Wireless Mouse",
            "category_id": category_id,
            "image": "https://example.com/mouse.png",
            "price": 29.99,
            "description": "Ergonomic wireless mouse",
            "currency": "usd",
            "qty": 50,
            "weight": 0.12,
        },
    )
    assert create_res.status_code == 201
    product = create_res.json()["data"]["product"]
    product_id = product["id"]
    assert product["product_name"] == "Wireless Mouse"
    assert product["category_id"] == category_id
    assert product["currency"] == "USD"
    assert product["price"] == 29.99
    assert product["qty"] == 50
    assert product["weight"] == 0.12

    # List & Filter by category_id
    list_res = prod_client.get(f"/products?category_id={category_id}")
    assert list_res.status_code == 200
    assert len(list_res.json()["data"]["products"]) == 1

    # Get
    get_res = prod_client.get(f"/products/{product_id}")
    assert get_res.status_code == 200
    assert get_res.json()["data"]["product"]["product_name"] == "Wireless Mouse"

    # Update
    upd_res = prod_client.put(
        f"/products/{product_id}",
        json={"product_name": "Wireless Mouse Pro", "price": 34.99, "qty": 40},
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["data"]["product"]["product_name"] == "Wireless Mouse Pro"
    assert upd_res.json()["data"]["product"]["price"] == 34.99
    assert upd_res.json()["data"]["product"]["qty"] == 40

    # Validation errors
    assert prod_client.post("/products", json={"product_name": "Missing Price"}).status_code == 400
    assert prod_client.post("/products", json={"product_name": "Neg Price", "price": -1}).status_code == 400
    assert prod_client.post("/products", json={"product_name": "Bad Cat", "price": 10, "category_id": "bad"}).status_code == 400

    # Soft delete
    del_res = prod_client.delete(f"/products/{product_id}")
    assert del_res.status_code == 200
    assert prod_client.get(f"/products/{product_id}").status_code == 404
    assert prod_client.get("/products").json()["data"]["products"] == []
