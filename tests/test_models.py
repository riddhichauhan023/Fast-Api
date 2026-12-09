import mongomock
import pytest
from mongoengine import ValidationError, connect, disconnect

from app.shared.models import Product, ProductCategory


@pytest.fixture()
def mongo_conn():
    disconnect()
    connect(
        db="ecommerce_test",
        host="mongodb://localhost",
        mongo_client_class=mongomock.MongoClient,
        uuidRepresentation="standard",
    )
    Product.drop_collection()
    ProductCategory.drop_collection()
    yield
    Product.drop_collection()
    ProductCategory.drop_collection()
    disconnect()


def test_create_product_category_and_product(mongo_conn):
    category = ProductCategory(category_name="Electronics").save()
    assert category.id is not None
    assert category.to_dict()["category_name"] == "Electronics"
    assert category.is_active is True

    product = Product(
        product_name="Wireless Mouse",
        category=category,
        image="https://example.com/mouse.png",
        price=29.99,
        description="Ergonomic wireless mouse",
        currency="USD",
        qty=50,
        weight=0.12,
    ).save()

    product_data = product.to_dict()
    assert product_data["product_name"] == "Wireless Mouse"
    assert product_data["category_id"] == str(category.id)
    assert product_data["image"] == "https://example.com/mouse.png"
    assert product_data["price"] == 29.99
    assert product_data["description"] == "Ergonomic wireless mouse"
    assert product_data["currency"] == "USD"
    assert product_data["qty"] == 50
    assert product_data["weight"] == 0.12
    assert product_data["is_active"] is True


def test_product_field_validation(mongo_conn):
    with pytest.raises(ValidationError):
        Product(product_name="Bad Price", price=-5.0).validate()

    with pytest.raises(ValidationError):
        Product(product_name="Bad Qty", price=10.0, qty=-1).validate()

    with pytest.raises(ValidationError):
        Product(product_name="Bad Weight", price=10.0, weight=-0.5).validate()
