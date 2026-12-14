from mongoengine import FloatField, IntField, ReferenceField, StringField
from server.app.shared.models.base_model import BaseAuditDocument
from server.app.shared.models.product_category_model import ProductCategory


class Product(BaseAuditDocument):
    meta = {"collection": "products"}

    product_name = StringField(required=True, max_length=255, index=True)
    category = ReferenceField(ProductCategory, required=False, index=True)
    image = StringField(max_length=1024)
    price = FloatField(required=True, min_value=0)
    description = StringField()
    currency = StringField(default="USD", max_length=10)
    qty = IntField(default=0, min_value=0)
    weight = FloatField(min_value=0)

    def to_dict(self) -> dict:
        return {
            "id": str(self.id),
            "product_name": self.product_name,
            "category_id": str(self.category.id) if self.category else None,
            "image": self.image,
            "price": self.price,
            "description": self.description,
            "currency": self.currency,
            "qty": self.qty,
            "weight": self.weight,
            **self.audit_dict(),
        }
