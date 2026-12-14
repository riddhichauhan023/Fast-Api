import logging
from typing import Any, Optional
from bson import ObjectId
from fastapi import APIRouter, Body, Depends, Query, status
from mongoengine.errors import ValidationError as MongoValidationError
from pymongo.errors import PyMongoError
from server.app.shared.models.base_model import utc_now
from server.app.shared.models.product_model import Product
from server.app.shared.security import get_optional_actor_id
from server.app.shared.utils import ResponseData, handle_db_error, parse_object_id
from server.app.shared.dao.product_dao import ProductDao

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/products", tags=["Products"])

product_dao=ProductDao()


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
        err = product_dao._apply_product_fields(product, payload, is_create=True)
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
        product, err = product_dao.get_active_product(product_id)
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
        product, err = product_dao.get_active_product(product_id)
        if err:
            return err

        err = product_dao._apply_product_fields(product, payload, is_create=False)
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
        product, err = product_dao.get_active_product(product_id)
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
