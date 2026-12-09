from typing import Optional
from urllib.parse import quote_plus
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    app_name: str = "Auth Microservice"
    mongo_uri: Optional[str] = None
    mongo_db: str = "ecommerce"
    mongo_host: str = "localhost"
    mongo_port: int = 27017
    mongo_user: Optional[str] = None
    mongo_password: Optional[str] = None
    mongo_auth_source: str = "admin"

    jwt_secret_key: str = "change-this-secret-key-in-production"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def resolved_mongo_uri(self) -> str:
        """Return MONGO_URI if set, otherwise build a URI with URL-encoded credentials."""
        if self.mongo_uri:
            return self.mongo_uri

        if self.mongo_user and self.mongo_password:
            user = quote_plus(self.mongo_user)
            password = quote_plus(self.mongo_password)
            return (
                f"mongodb://{user}:{password}@{self.mongo_host}:{self.mongo_port}"
                f"/{self.mongo_db}?authSource={quote_plus(self.mongo_auth_source)}"
            )

        return f"mongodb://{self.mongo_host}:{self.mongo_port}/{self.mongo_db}"


settings = Settings()
