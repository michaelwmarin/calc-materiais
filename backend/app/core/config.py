"""Application configuration loaded from environment variables."""

from functools import lru_cache
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

MIN_SECRET_KEY_LENGTH = 32
# Date of the texts at /privacidade and /termos: change it whenever they change
LEGAL_VERSION = "2026-12-27"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "CalcMateriais"
    app_version: str = "1.0.0"
    environment: str = Field(default="production", alias="ENVIRONMENT")
    base_path: str = Field(default="", alias="BASE_PATH")
    # Interactive API docs; always available outside production
    enable_api_docs: bool = Field(default=False, alias="ENABLE_API_DOCS")

    database_url: str = Field(
        default="sqlite:///./calcmateriais.db",
        alias="DATABASE_URL",
    )
    redis_url: str | None = Field(default=None, alias="REDIS_URL")
    redis_host: str = Field(default="redis", alias="REDIS_HOST")
    redis_port: int = Field(default=6379, alias="REDIS_PORT")
    redis_password: str = Field(default="", alias="REDIS_PASSWORD")
    redis_db: int = Field(default=0, alias="REDIS_DB")

    secret_key: str = Field(default="change-me-in-production-min-32-chars", alias="SECRET_KEY")
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=480, alias="ACCESS_TOKEN_EXPIRE_MINUTES")
    twofa_token_expire_minutes: int = 5
    reset_token_expire_minutes: int = 60

    cookie_name: str = "calcmateriais_session"
    cookie_secure: bool = Field(default=True, alias="COOKIE_SECURE")

    cors_origins: str = Field(
        default="http://localhost:3000,https://localhost",
        alias="CORS_ORIGINS",
    )
    public_app_url: str = Field(default="https://localhost", alias="PUBLIC_APP_URL")

    # Public self sign-up (POST /api/auth/register), while the panel has no choice of its own
    allow_public_registration: bool = Field(default=False, alias="ALLOW_PUBLIC_REGISTRATION")
    # Quick calculator without an account (POST /api/public/calculate); 404 unless explicitly enabled
    public_calculator_enabled: bool = Field(default=False, alias="PUBLIC_CALCULATOR_ENABLED")

    # Who runs this instance, shown to anyone in the footer, /privacidade and /termos; empty values are hidden
    legal_operator_name: str = Field(default="", alias="LEGAL_OPERATOR_NAME")
    legal_contact_email: str = Field(default="", alias="LEGAL_CONTACT_EMAIL")
    legal_document: str = Field(default="", alias="LEGAL_DOCUMENT")
    # Recorded with each public sign-up; the limit is the size of users.terms_version
    legal_version: str = Field(default=LEGAL_VERSION, max_length=32, alias="LEGAL_VERSION")

    smtp_host: str = Field(default="", alias="SMTP_HOST")
    smtp_port: int = Field(default=587, alias="SMTP_PORT")
    smtp_user: str = Field(default="", alias="SMTP_USER")
    smtp_password: str = Field(default="", alias="SMTP_PASSWORD")
    smtp_from: str = Field(default="noreply@calcmateriais.com", alias="SMTP_FROM")
    smtp_use_tls: bool = Field(default=True, alias="SMTP_USE_TLS")

    @field_validator("legal_operator_name", "legal_contact_email", "legal_document", "legal_version")
    @classmethod
    def _strip_legal_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("legal_version")
    @classmethod
    def _default_legal_version(cls, value: str) -> str:
        # Compose passes an empty text when the variable is not in the .env
        return value or LEGAL_VERSION

    @model_validator(mode="after")
    def _reject_unsafe_settings(self) -> "Settings":
        if "*" in self.cors_origin_list:
            raise ValueError("CORS_ORIGINS não aceita '*': informe cada origem autorizada.")
        if self.is_production and (
            len(self.secret_key) < MIN_SECRET_KEY_LENGTH or "change-me" in self.secret_key
        ):
            raise ValueError(
                "SECRET_KEY ausente, curta ou de exemplo. Gere uma com: openssl rand -hex 32"
            )
        return self

    @property
    def is_production(self) -> bool:
        return self.environment.strip().lower() == "production"

    @property
    def api_docs_enabled(self) -> bool:
        return self.enable_api_docs or not self.is_production

    @property
    def trusted_origins(self) -> set[str]:
        """Origins allowed to send state-changing requests, besides the API's own host."""
        public = urlsplit(self.public_app_url)
        origins = {origin.lower().rstrip("/") for origin in self.cors_origin_list}
        return origins | {f"{public.scheme}://{public.netloc}".lower()}

    @property
    def normalized_base_path(self) -> str:
        path = self.base_path.strip().rstrip("/")
        if not path or path == "/":
            return ""
        return path if path.startswith("/") else f"/{path}"

    @property
    def cookie_path(self) -> str:
        return self.normalized_base_path or "/"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
