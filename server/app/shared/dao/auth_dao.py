from server.app.shared.models.user_model import User
import re
import secrets
from server.app.shared.utils import ResponseData, clean_optional_str
from server.app.shared.security import create_access_token
from fastapi import status
from typing import Any, Optional
import logging
_logger = logging.getLogger(__name__)
from mongoengine import ValidationError


class UserDao:

    def __init__(self):
        self.user_model = User


    def get_user_by_email_username(self, email: str, username: str):
        try:
            if email:
                user = User.objects(email=email, deleted_at=None).first()
                if user:
                    return user
            if username:
                return User.objects(username=username, deleted_at=None).first()
        except self.user_model.DoesNotExist:
            _logger.error(f"User with Email {email} or username {username} does not exist or has been deleted.")
            return None
        except ValidationError as ve:
            _logger.error(f"Validation error during user get: {str(ve)}")
            return None
        except Exception as e:
            _logger.exception(f"Unexpected error in UserDAO get: {str(e)}")
            return None

    def _generate_unique_username(self, email: str) -> str:
        try:
            base = re.sub(r"[^a-zA-Z0-9_.-]", "", email.split("@")[0])[:200] or "user"
            if len(base) < 3:
                base = f"{base}_user"
            candidate = base
            while User.objects(username=candidate).first():
                candidate = f"{base}_{secrets.token_hex(3)}"
            return candidate

        except Exception as e:
            print(f"Error generating unique username: {str(e)}")
            raise

    def _issue_login_response(self, user: User, message: str = "Login successful"):
        try:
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

        except Exception as e:
            print(f"Error issuing login response: {str(e)}")

            return ResponseData(
                success=False,
                errors="Something went wrong while processing login",
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            ).to_response()

    def _upsert_google_user(self, claims: dict[str, Any]) -> tuple[Optional[User], Any]:
        try:
            google_sub = clean_optional_str(claims.get("sub"))
            email = clean_optional_str(claims.get("email"))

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

            email = email.lower()
            user = User.objects(google_id=google_sub, deleted_at=None).first()
            user = user or User.objects(email=email, deleted_at=None).first()

            if user:
                user.google_id = user.google_id or google_sub
                user.name = user.name or clean_optional_str(claims.get("name"))
                if user.auth_provider == "local":
                    user.auth_provider = "google"
                user.save()
            else:
                user = User(
                    username=self._generate_unique_username(email),
                    email=email,
                    name=clean_optional_str(claims.get("name")),
                    auth_provider="google",
                    google_id=google_sub,
                    is_active=True,
                )
                user.save()

            return user, None

        except Exception as e:
            print(f"Error processing Google user: {e}")
            return None, ResponseData(
                success=False,
                errors="Failed to process Google login",
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            ).to_response()
