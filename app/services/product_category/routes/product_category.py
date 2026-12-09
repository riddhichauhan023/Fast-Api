import logging
from typing import Any, Optional
from bson import ObjectId
from fastapi import APIRouter, Body, Depends, Query, status
from mongoengine.errors import NotUniqueError, ValidationError as MongoValidationError
from pymongo.errors import PyMongoError

from app.shared.models.base_model import utc_now
from app.shared.models.product_category_model import ProductCategory
from app.shared.security import get_optional_actor_id
from app.shared.utils import ResponseData, clean_optional_str, handle_db_error, parse_object_id

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/product-categories", tags=["Product Categories"])


def _get_active_category(category_id: str) -> tuple[Optional[ProductCategory], Any]:
    oid = parse_object_id(category_id)
    if not oid:
        return None, ResponseData(
            success=False,
            errors="Invalid category id",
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


@router.post("", status_code=status.HTTP_201_CREATED)
def create_category(
    payload: dict[str, Any] = Body(
        ...,
        openapi_examples={
            "default": {
                "summary": "Create product category payload",
                "value": {
                    "category_name": "Electronics",
                },
            }
        },
    ),
    actor_id: Optional[ObjectId] = Depends(get_optional_actor_id),
):
    try:
        category_name = clean_optional_str(payload.get("category_name"))
        if not category_name:
            return ResponseData(
                success=False,
                errors="category_name is required",
                status=status.HTTP_400_BAD_REQUEST,
            ).to_response()

        if ProductCategory.objects(category_name=category_name, deleted_at=None).first():
            return ResponseData(
                success=False,
                errors="A product category with this category_name already exists",
                status=status.HTTP_409_CONFLICT,
            ).to_response()

        category = ProductCategory(
            category_name=category_name,
            is_active=bool(payload.get("is_active", True)),
            created_by=actor_id,
            updated_by=actor_id,
        )
        category.save()

        return ResponseData(
            success=True,
            message="Product category created successfully",
            data={"category": category.to_dict()},
            status=status.HTTP_201_CREATED,
        ).to_response()

    except NotUniqueError:
        return ResponseData(
            success=False,
            errors="A product category with this category_name already exists",
            status=status.HTTP_409_CONFLICT,
        ).to_response()
    except MongoValidationError as exc:
        return ResponseData(
            success=False,
            errors=str(exc),
            status=status.HTTP_400_BAD_REQUEST,
        ).to_response()
    except PyMongoError as exc:
        return handle_db_error(exc, "create product category")
    except Exception:
        logger.exception("Unexpected error creating product category")
        return ResponseData(
            success=False,
            errors="Internal server error",
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        ).to_response()


@router.get("", status_code=status.HTTP_200_OK)
def list_categories(include_inactive: bool = Query(default=False)):
    try:
        filters: dict[str, Any] = {"deleted_at": None}
        if not include_inactive:
            filters["is_active"] = True
        categories = [cat.to_dict() for cat in ProductCategory.objects(**filters).order_by("category_name")]
        return ResponseData(
            success=True,
            data={"categories": categories},
            status=status.HTTP_200_OK,
        ).to_response()
    except PyMongoError as exc:
        return handle_db_error(exc, "list product categories")


@router.get("/{category_id}", status_code=status.HTTP_200_OK)
def get_category(category_id: str):
    try:
        category, err = _get_active_category(category_id)
        if err:
            return err
        return ResponseData(
            success=True,
            data={"category": category.to_dict()},
            status=status.HTTP_200_OK,
        ).to_response()
    except PyMongoError as exc:
        return handle_db_error(exc, "get product category")


@router.put("/{category_id}", status_code=status.HTTP_200_OK)
def update_category(
    category_id: str,
    payload: dict[str, Any] = Body(
        ...,
        openapi_examples={
            "default": {
                "summary": "Update product category payload",
                "value": {
                    "category_name": "Consumer Electronics",
                    "is_active": True,
                },
            }
        },
    ),
    actor_id: Optional[ObjectId] = Depends(get_optional_actor_id),
):
    try:
        category, err = _get_active_category(category_id)
        if err:
            return err

        if "category_name" in payload:
            category_name = clean_optional_str(payload.get("category_name"))
            if not category_name:
                return ResponseData(
                    success=False,
                    errors="category_name cannot be empty",
                    status=status.HTTP_400_BAD_REQUEST,
                ).to_response()
            duplicate = ProductCategory.objects(
                category_name=category_name,
                id__ne=category.id,
                deleted_at=None,
            ).first()
            if duplicate:
                return ResponseData(
                    success=False,
                    errors="A product category with this category_name already exists",
                    status=status.HTTP_409_CONFLICT,
                ).to_response()
            category.category_name = category_name

        if "is_active" in payload:
            if not isinstance(payload["is_active"], bool):
                return ResponseData(
                    success=False,
                    errors="is_active must be a boolean",
                    status=status.HTTP_400_BAD_REQUEST,
                ).to_response()
            category.is_active = payload["is_active"]

        if actor_id:
            category.updated_by = actor_id
        category.save()

        return ResponseData(
            success=True,
            message="Product category updated successfully",
            data={"category": category.to_dict()},
            status=status.HTTP_200_OK,
        ).to_response()

    except NotUniqueError:
        return ResponseData(
            success=False,
            errors="A product category with this category_name already exists",
            status=status.HTTP_409_CONFLICT,
        ).to_response()
    except MongoValidationError as exc:
        return ResponseData(
            success=False,
            errors=str(exc),
            status=status.HTTP_400_BAD_REQUEST,
        ).to_response()
    except PyMongoError as exc:
        return handle_db_error(exc, "update product category")


@router.delete("/{category_id}", status_code=status.HTTP_200_OK)
def delete_category(
    category_id: str,
    actor_id: Optional[ObjectId] = Depends(get_optional_actor_id),
):
    try:
        category, err = _get_active_category(category_id)
        if err:
            return err

        category.is_active = False
        category.deleted_at = utc_now()
        if actor_id:
            category.deleted_by = actor_id
            category.updated_by = actor_id
        category.save()

        return ResponseData(
            success=True,
            message="Product category deleted successfully",
            status=status.HTTP_200_OK,
        ).to_response()
    except PyMongoError as exc:
        return handle_db_error(exc, "delete product category")
