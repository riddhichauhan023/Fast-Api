from typing import Any
from server.app.shared.utils import ResponseData, clean_optional_str, parse_object_id
from server.app.shared.models.product_model import Product
from server.app.shared.models.product_category_model import ProductCategory
from server.app.shared.dao.product_category import ProductCategoryDao
from fastapi import status
import logging

_logger = logging.getLogger(__name__)
product_category_dao = ProductCategoryDao()

class ProductDao:

    def __init__(self):
        self.product_category_model = ProductCategory


    def get_active_product(self, product_id: str):
        try:
            oid = parse_object_id(product_id)

            if not oid:
                return None, ResponseData(
                    success=False,
                    errors="Invalid product id",
                    status=status.HTTP_400_BAD_REQUEST,
                ).to_response()

            product = Product.objects(id=oid, deleted_at=None).first()

            if not product:
                return None, ResponseData(
                    success=False,
                    errors="Product not found",
                    status=status.HTTP_404_NOT_FOUND,
                ).to_response()

            return product, None

        except Exception as e:
            print(f"Error fetching product: {e}")
            return None, ResponseData(
                success=False,
                errors="Something went wrong while fetching product",
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            ).to_response()


    def _parse_non_negative_number(self, value: Any, field_name: str, as_int: bool = False):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None, ResponseData(
                success=False,
                errors=f"{field_name} must be a number",
                status=status.HTTP_400_BAD_REQUEST,
            ).to_response()
        if as_int and not isinstance(value, int):
            return None, ResponseData(
                success=False,
                errors=f"{field_name} must be an integer",
                status=status.HTTP_400_BAD_REQUEST,
            ).to_response()
        if value < 0:
            return None, ResponseData(
                success=False,
                errors=f"{field_name} must be greater than or equal to 0",
                status=status.HTTP_400_BAD_REQUEST,
            ).to_response()
        return (int(value) if as_int else float(value)), None


    def _apply_product_fields(self, product: Product, payload: dict[str, Any], is_create: bool):
        if is_create or "product_name" in payload:
            product_name = clean_optional_str(payload.get("product_name"))
            if not product_name:
                return ResponseData(
                    success=False,
                    errors="product_name is required",
                    status=status.HTTP_400_BAD_REQUEST,
                ).to_response()
            product.product_name = product_name

        if is_create or "price" in payload:
            if "price" not in payload or payload["price"] is None:
                return ResponseData(
                    success=False,
                    errors="price is required",
                    status=status.HTTP_400_BAD_REQUEST,
                ).to_response()
            price, err = self._parse_non_negative_number(payload["price"], "price")
            if err:
                return err
            product.price = price

        if "category_id" in payload:
            category, err = product_category_dao.get_category_by_id(payload.get("category_id"))
            if err:
                return err
            product.category = category

        if "image" in payload:
            product.image = clean_optional_str(payload.get("image"))

        if "description" in payload:
            product.description = clean_optional_str(payload.get("description"))

        if "currency" in payload:
            currency = clean_optional_str(payload.get("currency"))
            product.currency = currency.upper() if currency else "USD"

        if "qty" in payload:
            qty, err = self._parse_non_negative_number(payload.get("qty"), "qty", as_int=True)
            if err:
                return err
            product.qty = qty

        if "weight" in payload:
            if payload["weight"] is None:
                product.weight = None
            else:
                weight, err = self._parse_non_negative_number(payload["weight"], "weight")
                if err:
                    return err
                product.weight = weight

        if "is_active" in payload:
            if not isinstance(payload["is_active"], bool):
                return ResponseData(
                    success=False,
                    errors="is_active must be a boolean",
                    status=status.HTTP_400_BAD_REQUEST,
                ).to_response()
            product.is_active = payload["is_active"]

        return None
