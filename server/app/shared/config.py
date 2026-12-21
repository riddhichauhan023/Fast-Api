from pathlib import Path
from typing import Optional
from urllib.parse import quote_plus
from pydantic_settings import BaseSettings, SettingsConfigDict
import logging
_logger = logging.getLogger(__name__)

ENV_FILE_PATH = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):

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

    google_client_id: Optional[str] = None
    google_client_secret: Optional[str] = None
    google_redirect_uri: str = "http://localhost:8000/auth/google/callback"

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE_PATH),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def resolved_mongo_uri(self) -> str:
        if self.mongo_uri:
            url = self.mongo_uri
        elif self.mongo_user and self.mongo_password:
            user = quote_plus(self.mongo_user)
            password = quote_plus(self.mongo_password)
            url = (
                f"mongodb://{user}:{password}@{self.mongo_host}:{self.mongo_port}"
                f"/{self.mongo_db}?authSource={quote_plus(self.mongo_auth_source)}"
            )
        else:
            url = f"mongodb://{self.mongo_host}:{self.mongo_port}/{self.mongo_db}"

        _logger.info("--------url----- %s", url)
        return url


settings = Settings()
