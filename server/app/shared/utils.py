import logging
from typing import Any, Optional
from bson import ObjectId
from fastapi import FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pymongo.errors import OperationFailure, PyMongoError

logger = logging.getLogger(__name__)


class ResponseData:
    """Standardized JSON response envelope for API endpoints."""

    def __init__(
        self,
        success: bool = True,
        data: Any = None,
        message: Optional[str] = None,
        errors: Any = None,
        status: int = 200,
    ) -> None:
        self.success = success
        self.data = data
        self.message = message
        self.errors = errors
        self.status = status

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "success": self.success,
            "status": self.status,
        }
        if self.message is not None:
            payload["message"] = self.message
        if self.data is not None:
            payload["data"] = self.data
        if self.errors is not None:
            payload["errors"] = self.errors
        return payload

    def to_response(self) -> JSONResponse:
        return JSONResponse(status_code=self.status, content=self.to_dict())


def clean_optional_str(value: Any) -> str | None:
    """Strip a string value and return None when empty or not a string."""
    if isinstance(value, str):
        cleaned = value.strip()
        return cleaned or None
    return None


def parse_object_id(value: str) -> ObjectId | None:
    """Return an ObjectId when valid, otherwise None."""
    if ObjectId.is_valid(value):
        return ObjectId(value)
    return None


def handle_db_error(exc: PyMongoError, action: str) -> JSONResponse:
    """Map PyMongo failures to consistent error responses and logs."""
    if isinstance(exc, OperationFailure) and exc.code in (13, 18):
        reason = "authentication" if exc.code == 18 else "authorization"
        logger.error(
            "MongoDB %s failed during %s. Check MONGO_USER/MONGO_PASSWORD/MONGO_AUTH_SOURCE or MONGO_URI in .env.",
            reason,
            action,
        )
        return ResponseData(
            success=False,
            errors=f"Database {reason} error. Check MongoDB credentials configuration.",
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        ).to_response()

    logger.exception("MongoDB error during %s", action)
    return ResponseData(
        success=False,
        errors="Database error",
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    ).to_response()


def configure_logging(level: int = logging.INFO) -> None:
    """Configure root logging so INFO+ logs from all microservices appear in stdout."""
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        force=True,
    )
    logging.getLogger().setLevel(level)


def configure_cors(app: FastAPI) -> None:
    """Enable CORS for local frontend and containerized UI origins."""
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
