from mongoengine import StringField
from server.app.shared.models.base_model import BaseAuditDocument


class ProductCategory(BaseAuditDocument):
    meta = {"collection": "product_categories"}

    category_name = StringField(required=True, unique=True, max_length=255, index=True)

    def to_dict(self) -> dict:
        return {
            "id": str(self.id),
            "category_name": self.category_name,
            **self.audit_dict(),
        }
