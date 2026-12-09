import logging
from typing import Any, Optional
from bson import ObjectId
from fastapi import APIRouter, Body, Depends, Query, status
from mongoengine.errors import ValidationError as MongoValidationError
from pymongo.errors import PyMongoError

from app.shared.models.base_model import utc_now
from app.shared.models.product_category_model import ProductCategory
from app.shared.models.product_model import Product
from app.shared.security import get_optional_actor_id
from app.shared.utils import ResponseData, clean_optional_str, handle_db_error, parse_object_id

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/products", tags=["Products"])


def _get_active_product(product_id: str) -> tuple[Optional[Product], Any]:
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


def _resolve_category(category_id: Any) -> tuple[Optional[ProductCategory], Any]:
    if category_id is None:
        return None, None
    if not isinstance(category_id, str) or not (oid := parse_object_id(category_id.strip())):
        return None, ResponseData(
            success=False,
            errors="Invalid category_id",
            status=status.HTTP_400_BAD_REQUEST,
        ).to_response()

    category = ProductCategory.objects(id=oid, deleted_at=None).first()
    if not category:
        return None, ResponseData(
            success=False,
            errors="Product category not found",
            status=status.HTTP_404_NOT_FOUND,
        ).to_response()
    return category, None


def _parse_non_negative_number(value: Any, field_name: str, as_int: bool = False) -> tuple[Any, Any]:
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


def _apply_product_fields(product: Product, payload: dict[str, Any], is_create: bool) -> Any:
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
        price, err = _parse_non_negative_number(payload["price"], "price")
        if err:
            return err
        product.price = price

    if "category_id" in payload:
        category, err = _resolve_category(payload.get("category_id"))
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
        qty, err = _parse_non_negative_number(payload.get("qty"), "qty", as_int=True)
        if err:
            return err
        product.qty = qty

    if "weight" in payload:
        if payload["weight"] is None:
            product.weight = None
        else:
            weight, err = _parse_non_negative_number(payload["weight"], "weight")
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


@router.post("", status_code=status.HTTP_201_CREATED)
def create_product(
    payload: dict[str, Any] = Body(
        ...,
        openapi_examples={
            "default": {
                "summary": "Create product payload",
                "value": {
                    "product_name": "Wireless Mouse",
                    "category_id": None,
                    "image": "https://example.com/mouse.png",
                    "price": 29.99,
                    "description": "Ergonomic wireless mouse",
                    "currency": "USD",
                    "qty": 50,
                    "weight": 0.12,
                },
            }
        },
    ),
    actor_id: Optional[ObjectId] = Depends(get_optional_actor_id),
):
    try:
        product = Product(created_by=actor_id, updated_by=actor_id)
        err = _apply_product_fields(product, payload, is_create=True)
        if err:
            return err

        product.save()
        return ResponseData(
            success=True,
            message="Product created successfully",
            data={"product": product.to_dict()},
            status=status.HTTP_201_CREATED,
        ).to_response()

    except MongoValidationError as exc:
        return ResponseData(
            success=False,
            errors=str(exc),
            status=status.HTTP_400_BAD_REQUEST,
        ).to_response()
    except PyMongoError as exc:
        return handle_db_error(exc, "create product")
    except Exception:
        logger.exception("Unexpected error creating product")
        return ResponseData(
            success=False,
            errors="Internal server error",
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        ).to_response()


@router.get("", status_code=status.HTTP_200_OK)
def list_products(
    category_id: Optional[str] = Query(default=None),
    include_inactive: bool = Query(default=False),
):
    try:
        filters: dict[str, Any] = {"deleted_at": None}
        if not include_inactive:
            filters["is_active"] = True

        if category_id is not None:
            oid = parse_object_id(category_id)
            if not oid:
                return ResponseData(
                    success=False,
                    errors="Invalid category_id",
                    status=status.HTTP_400_BAD_REQUEST,
                ).to_response()
            filters["category"] = oid

        products = [item.to_dict() for item in Product.objects(**filters).order_by("-created_at")]
        return ResponseData(
            success=True,
            data={"products": products},
            status=status.HTTP_200_OK,
        ).to_response()
    except PyMongoError as exc:
        return handle_db_error(exc, "list products")


@router.get("/{product_id}", status_code=status.HTTP_200_OK)
def get_product(product_id: str):
    try:
        product, err = _get_active_product(product_id)
        if err:
            return err
        return ResponseData(
            success=True,
            data={"product": product.to_dict()},
            status=status.HTTP_200_OK,
        ).to_response()
    except PyMongoError as exc:
        return handle_db_error(exc, "get product")


@router.put("/{product_id}", status_code=status.HTTP_200_OK)
def update_product(
    product_id: str,
    payload: dict[str, Any] = Body(
        ...,
        openapi_examples={
            "default": {
                "summary": "Update product payload",
                "value": {
                    "product_name": "Wireless Mouse Pro",
                    "price": 34.99,
                    "qty": 40,
                },
            }
        },
    ),
    actor_id: Optional[ObjectId] = Depends(get_optional_actor_id),
):
    try:
        product, err = _get_active_product(product_id)
        if err:
            return err

        err = _apply_product_fields(product, payload, is_create=False)
        if err:
            return err

        if actor_id:
            product.updated_by = actor_id
        product.save()

        return ResponseData(
            success=True,
            message="Product updated successfully",
            data={"product": product.to_dict()},
            status=status.HTTP_200_OK,
        ).to_response()

    except MongoValidationError as exc:
        return ResponseData(
            success=False,
            errors=str(exc),
            status=status.HTTP_400_BAD_REQUEST,
        ).to_response()
    except PyMongoError as exc:
        return handle_db_error(exc, "update product")


@router.delete("/{product_id}", status_code=status.HTTP_200_OK)
def delete_product(
    product_id: str,
    actor_id: Optional[ObjectId] = Depends(get_optional_actor_id),
):
    try:
        product, err = _get_active_product(product_id)
        if err:
            return err

        product.is_active = False
        product.deleted_at = utc_now()
        if actor_id:
            product.deleted_by = actor_id
            product.updated_by = actor_id
        product.save()

        return ResponseData(
            success=True,
            message="Product deleted successfully",
            status=status.HTTP_200_OK,
        ).to_response()
    except PyMongoError as exc:
        return handle_db_error(exc, "delete product")
