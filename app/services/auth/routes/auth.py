import logging
import re
import secrets
from typing import Any, Optional
from urllib.parse import urlencode
import httpx
from fastapi import APIRouter, Body, Query, status
from fastapi.responses import RedirectResponse
from mongoengine.errors import NotUniqueError, ValidationError as MongoValidationError
from pymongo.errors import PyMongoError

from app.shared.config import settings
from app.shared.models.user_model import User
from app.shared.security import create_access_token, verify_google_id_token
from app.shared.utils import ResponseData, clean_optional_str, handle_db_error

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["Auth"])

EMAIL_PATTERN = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")
GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"


def _find_user_by_identifier(email: str | None, username: str | None) -> User | None:
    if email:
        user = User.objects(email=email, deleted_at=None).first()
        if user:
            return user
    if username:
        return User.objects(username=username, deleted_at=None).first()
    return None


def _generate_unique_username(email: str) -> str:
    base = re.sub(r"[^a-zA-Z0-9_.-]", "", email.split("@")[0])[:200] or "user"
    if len(base) < 3:
        base = f"{base}_user"
    candidate = base
    while User.objects(username=candidate).first():
        candidate = f"{base}_{secrets.token_hex(3)}"
    return candidate


def _issue_login_response(user: User, message: str = "Login successful"):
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
        message=message,
        data={
            "access_token": access_token,
            "token_type": "bearer",
            "user": user.to_dict(),
        },
        status=status.HTTP_200_OK,
    ).to_response()


def _upsert_google_user(claims: dict[str, Any]) -> tuple[Optional[User], Any]:
    google_sub = clean_optional_str(claims.get("sub"))
    email = clean_optional_str(claims.get("email"))
    if email:
        email = email.lower()

    if not google_sub or not email:
        return None, ResponseData(
            success=False,
            errors="Google token is missing required user claims",
            status=status.HTTP_401_UNAUTHORIZED,
        ).to_response()

    if claims.get("email_verified") is False:
        return None, ResponseData(
            success=False,
            errors="Google account email is not verified",
            status=status.HTTP_401_UNAUTHORIZED,
        ).to_response()

    user = User.objects(google_id=google_sub, deleted_at=None).first()
    if not user:
        user = User.objects(email=email, deleted_at=None).first()

    if user:
        if not user.google_id:
            user.google_id = google_sub
        if not user.name and clean_optional_str(claims.get("name")):
            user.name = clean_optional_str(claims.get("name"))
        if user.auth_provider == "local":
            user.auth_provider = "google"
        return user, None

    user = User(
        username=_generate_unique_username(email),
        email=email,
        name=clean_optional_str(claims.get("name")),
        auth_provider="google",
        google_id=google_sub,
        is_active=True,
    )
    user.save()
    return user, None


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
            auth_provider="local",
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

        return _issue_login_response(user)

    except PyMongoError as exc:
        return handle_db_error(exc, "user login")
    except Exception:
        logger.exception("Unexpected error during user login")
        return ResponseData(
            success=False,
            errors="Internal server error",
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        ).to_response()


@router.post("/google", status_code=status.HTTP_200_OK)
def google_id_token_login(
    payload: dict[str, Any] = Body(
        ...,
        openapi_examples={
            "default": {
                "summary": "Google ID token login",
                "value": {
                    "id_token": "<GOOGLE_ID_TOKEN>",
                },
            }
        },
    )
):
    """Authenticate or register a user using a Google ID token."""
    token = clean_optional_str(payload.get("id_token")) or clean_optional_str(payload.get("credential"))
    if not token:
        return ResponseData(
            success=False,
            errors="id_token is required",
            status=status.HTTP_400_BAD_REQUEST,
        ).to_response()

    try:
        claims = verify_google_id_token(token)
    except ValueError as exc:
        msg = str(exc)
        err_status = (
            status.HTTP_503_SERVICE_UNAVAILABLE
            if "GOOGLE_CLIENT_ID" in msg
            else status.HTTP_401_UNAUTHORIZED
        )
        return ResponseData(
            success=False,
            errors=msg if err_status == status.HTTP_503_SERVICE_UNAVAILABLE else "Invalid Google ID token",
            status=err_status,
        ).to_response()

    try:
        user, err = _upsert_google_user(claims)
        if err:
            return err
        return _issue_login_response(user, message="Google login successful")
    except PyMongoError as exc:
        return handle_db_error(exc, "google login")
    except Exception:
        logger.exception("Unexpected error during Google login")
        return ResponseData(
            success=False,
            errors="Internal server error",
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        ).to_response()


@router.get("/google/login")
def google_oauth_login():
    """Redirect the user to Google's OAuth 2.0 consent screen."""
    if not settings.google_client_id:
        return ResponseData(
            success=False,
            errors="GOOGLE_CLIENT_ID is not configured",
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        ).to_response()

    params = urlencode(
        {
            "client_id": settings.google_client_id,
            "redirect_uri": settings.google_redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "access_type": "offline",
            "prompt": "consent",
        }
    )
    return RedirectResponse(url=f"{GOOGLE_AUTH_URL}?{params}")


@router.get("/google/callback", status_code=status.HTTP_200_OK)
def google_oauth_callback(code: Optional[str] = Query(default=None), error: Optional[str] = Query(default=None)):
    """Handle Google OAuth 2.0 callback, exchange code for ID token, and issue JWT."""
    if error:
        return ResponseData(
            success=False,
            errors=f"Google OAuth error: {error}",
            status=status.HTTP_400_BAD_REQUEST,
        ).to_response()

    if not code:
        return ResponseData(
            success=False,
            errors="Authorization code is required",
            status=status.HTTP_400_BAD_REQUEST,
        ).to_response()

    if not settings.google_client_id or not settings.google_client_secret:
        return ResponseData(
            success=False,
            errors="GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET must be configured",
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        ).to_response()

    try:
        token_res = httpx.post(
            GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "redirect_uri": settings.google_redirect_uri,
                "grant_type": "authorization_code",
            },
            timeout=10.0,
        )
        if token_res.status_code != 200:
            return ResponseData(
                success=False,
                errors="Failed to exchange Google authorization code",
                status=status.HTTP_401_UNAUTHORIZED,
            ).to_response()

        raw_id_token = token_res.json().get("id_token")
        if not raw_id_token:
            return ResponseData(
                success=False,
                errors="Google token response did not include id_token",
                status=status.HTTP_401_UNAUTHORIZED,
            ).to_response()

        claims = verify_google_id_token(raw_id_token)
        user, err = _upsert_google_user(claims)
        if err:
            return err
        return _issue_login_response(user, message="Google login successful")

    except ValueError:
        return ResponseData(
            success=False,
            errors="Invalid Google ID token",
            status=status.HTTP_401_UNAUTHORIZED,
        ).to_response()
    except httpx.HTTPError:
        logger.exception("HTTP error communicating with Google OAuth")
        return ResponseData(
            success=False,
            errors="Failed to reach Google OAuth service",
            status=status.HTTP_502_BAD_GATEWAY,
        ).to_response()
    except PyMongoError as exc:
        return handle_db_error(exc, "google oauth callback")
    except Exception:
        logger.exception("Unexpected error during Google OAuth callback")
        return ResponseData(
            success=False,
            errors="Internal server error",
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        ).to_response()
