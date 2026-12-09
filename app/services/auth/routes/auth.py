import logging
import re
from typing import Any
from fastapi import APIRouter, Body, status
from mongoengine.errors import NotUniqueError, ValidationError as MongoValidationError
from pymongo.errors import PyMongoError

from app.shared.models.user_model import User
from app.shared.security import create_access_token
from app.shared.utils import ResponseData, clean_optional_str, handle_db_error

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["Auth"])

EMAIL_PATTERN = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")


def _find_user_by_identifier(email: str | None, username: str | None) -> User | None:
    if email:
        user = User.objects(email=email, deleted_at=None).first()
        if user:
            return user
    if username:
        return User.objects(username=username, deleted_at=None).first()
    return None


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register_user(
    payload: dict[str, Any] = Body(
        ...,
        openapi_examples={
            "default": {
                "summary": "Register user payload",
                "value": {
                    "username": "alice_dev",
                    "email": "alice@example.com",
                    "name": "Alice Doe",
                    "password": "StrongPassword123",
                    "country": "India",
                    "region": "West",
                },
            }
        },
    )
):
    try:
        required_fields = ("email", "username", "password")
        missing_fields = [
            field
            for field in required_fields
            if not isinstance(payload.get(field), str) or not payload.get(field, "").strip()
        ]
        if missing_fields:
            return ResponseData(
                success=False,
                errors=f"Missing required fields: {', '.join(missing_fields)}",
                status=status.HTTP_400_BAD_REQUEST,
            ).to_response()

        email = payload["email"].strip().lower()
        username = payload["username"].strip()
        password = payload["password"]

        if not EMAIL_PATTERN.match(email):
            return ResponseData(
                success=False,
                errors="Invalid email format",
                status=status.HTTP_400_BAD_REQUEST,
            ).to_response()

        if len(username) < 3:
            return ResponseData(
                success=False,
                errors="Username must be at least 3 characters long",
                status=status.HTTP_400_BAD_REQUEST,
            ).to_response()

        if len(password) < 8:
            return ResponseData(
                success=False,
                errors="Password must be at least 8 characters long",
                status=status.HTTP_400_BAD_REQUEST,
            ).to_response()

        if User.objects(email=email).first():
            return ResponseData(
                success=False,
                errors="A user with this email already exists",
                status=status.HTTP_409_CONFLICT,
            ).to_response()

        if User.objects(username=username).first():
            return ResponseData(
                success=False,
                errors="A user with this username already exists",
                status=status.HTTP_409_CONFLICT,
            ).to_response()

        user = User(
            username=username,
            email=email,
            name=clean_optional_str(payload.get("name")),
            country=clean_optional_str(payload.get("country")),
            region=clean_optional_str(payload.get("region")),
            is_active=True,
        )
        user.set_password(password)
        user.save()

        return ResponseData(
            success=True,
            message="User registered successfully",
            data={"user": user.to_dict()},
            status=status.HTTP_201_CREATED,
        ).to_response()

    except NotUniqueError:
        return ResponseData(
            success=False,
            errors="A user with this email or username already exists",
            status=status.HTTP_409_CONFLICT,
        ).to_response()
    except MongoValidationError as exc:
        return ResponseData(
            success=False,
            errors=str(exc),
            status=status.HTTP_400_BAD_REQUEST,
        ).to_response()
    except PyMongoError as exc:
        return handle_db_error(exc, "user registration")
    except Exception:
        logger.exception("Unexpected error during user registration")
        return ResponseData(
            success=False,
            errors="Internal server error",
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        ).to_response()


@router.post("/login", status_code=status.HTTP_200_OK)
def login_user(
    payload: dict[str, Any] = Body(
        ...,
        openapi_examples={
            "default": {
                "summary": "Login user payload",
                "value": {
                    "email": "alice@example.com",
                    "password": "StrongPassword123",
                },
            }
        },
    )
):
    try:
        email = clean_optional_str(payload.get("email"))
        if email:
            email = email.lower()
        username = clean_optional_str(payload.get("username"))
        password = payload.get("password") if isinstance(payload.get("password"), str) else None

        if (not email and not username) or not password:
            return ResponseData(
                success=False,
                errors="Either email or username and password are required",
                status=status.HTTP_400_BAD_REQUEST,
            ).to_response()

        user = _find_user_by_identifier(email, username)
        if not user or not user.check_password(password):
            return ResponseData(
                success=False,
                errors="Invalid credentials",
                status=status.HTTP_401_UNAUTHORIZED,
            ).to_response()

        if not user.is_active:
            return ResponseData(
                success=False,
                errors="User account is inactive",
                status=status.HTTP_403_FORBIDDEN,
            ).to_response()

        user.record_login()

        access_token = create_access_token(
            subject=str(user.id),
            extra_claims={
                "username": user.username,
                "email": user.email,
            },
        )

        return ResponseData(
            success=True,
            message="Login successful",
            data={
                "access_token": access_token,
                "token_type": "bearer",
                "user": user.to_dict(),
            },
            status=status.HTTP_200_OK,
        ).to_response()

    except PyMongoError as exc:
        return handle_db_error(exc, "user login")
    except Exception:
        logger.exception("Unexpected error during user login")
        return ResponseData(
            success=False,
            errors="Internal server error",
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        ).to_response()
