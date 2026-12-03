from ipaddress import ip_address
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from .errors import EditorialError, ErrorCode

MAX_CHARS = 60_000
MAX_BYTES = 262_144
MAX_TERMS = 100
MAX_TERM_CHARS = 128

Transport = Literal["stdio", "http"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="HUMANIZER_",
        env_file=".env",
        extra="ignore",
        hide_input_in_errors=True,
        populate_by_name=True,
    )

    transport: Transport = "stdio"
    host: str = "127.0.0.1"
    port: Annotated[int, Field(ge=1, le=65535)] = 8000
    public_url: str | None = None
    allowed_origins: list[str] = Field(default_factory=list)
    max_chars: Annotated[int, Field(ge=1, le=MAX_CHARS)] = MAX_CHARS
    max_bytes: Annotated[int, Field(ge=1, le=MAX_BYTES)] = MAX_BYTES
    max_findings: Annotated[int, Field(ge=1, le=5000)] = 1000
    max_segments: Annotated[int, Field(ge=1, le=2000)] = 512
    max_concurrent_requests: Annotated[int, Field(ge=1, le=32)] = 4
    http_body_timeout_seconds: Annotated[float, Field(gt=0, le=120)] = 10
    provider: Literal["none", "openai"] = "none"
    allow_external_rewrite: bool = False
    provider_model: Annotated[str | None, Field(max_length=128)] = None
    provider_timeout_seconds: Annotated[float, Field(gt=0, le=180)] = 45
    max_provider_concurrency: Annotated[int, Field(ge=1, le=16)] = 4
    provider_max_input_bytes: Annotated[int, Field(ge=1024, le=80_000)] = 24_000
    provider_max_output_tokens: Annotated[int, Field(ge=256, le=16_384)] = 4096
    openai_api_key: SecretStr | None = Field(default=None, validation_alias="OPENAI_API_KEY")
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    log_text: bool = False
    auth_mode: Literal["none", "static", "oauth"] = "none"
    token: SecretStr | None = None
    oauth_issuer: str | None = None
    oauth_jwks_url: str | None = None
    oauth_required_scopes: list[str] = Field(default_factory=lambda: ["humanizer:edit"])

    @field_validator("log_text")
    @classmethod
    def _no_text_logging(cls, value: bool) -> bool:
        if value:
            raise ValueError("Text logging is unavailable.")
        return value

    @property
    def body_limit(self) -> int:
        # Two documents may be encoded with supplementary Unicode surrogate pairs.
        return 24 * self.max_chars + 12 * MAX_TERMS * MAX_TERM_CHARS + 32_768


def read_settings() -> Settings:
    try:
        return Settings()
    except (ValidationError, ValueError):
        raise EditorialError(ErrorCode.INVALID_ARGUMENT, "Invalid server configuration.") from None


def is_loopback(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        return ip_address(host).is_loopback
    except ValueError:
        raise EditorialError(
            ErrorCode.INVALID_ARGUMENT, "The listen host must be an IP address or localhost."
        ) from None


def https_url(value: str | None, *, origin_only: bool = False) -> str:
    try:
        parts = urlsplit(value or "")
        port = parts.port
    except ValueError:
        parts = urlsplit("")
        port = None
    if (
        not value
        or parts.scheme != "https"
        or not parts.hostname
        or parts.username is not None
        or parts.password is not None
        or parts.query
        or parts.fragment
        or "?" in value
        or "#" in value
        or any(char.isspace() or char == "\\" for char in value)
        or (port is not None and port < 1)
        or (origin_only and parts.path not in ("", "/"))
    ):
        raise EditorialError(ErrorCode.INVALID_ARGUMENT, "A configured HTTPS URL is invalid.")
    return value.rstrip("/") if origin_only else value


def validate_http_settings(settings: Settings) -> None:
    loopback = is_loopback(settings.host)
    if not loopback and settings.auth_mode == "none":
        raise EditorialError(
            ErrorCode.AUTH_REQUIRED, "HTTP outside loopback requires authentication."
        )
    if not loopback or settings.public_url is not None or settings.auth_mode == "oauth":
        https_url(settings.public_url, origin_only=True)
    for origin in settings.allowed_origins:
        if https_url(origin, origin_only=True) != origin:
            raise EditorialError(
                ErrorCode.INVALID_ARGUMENT, "Origins must omit the trailing slash."
            )
    if settings.auth_mode == "static":
        token = settings.token.get_secret_value() if settings.token else ""
        if (
            not 32 <= len(token) <= 256
            or not token.isascii()
            or any(not (char.isalnum() or char in "-._~+/=") for char in token)
        ):
            raise EditorialError(
                ErrorCode.INVALID_ARGUMENT, "Configure a strong static bearer token."
            )
    if settings.auth_mode == "oauth":
        https_url(settings.oauth_issuer)
        https_url(settings.oauth_jwks_url)
        if not settings.oauth_required_scopes or any(
            not scope or not scope.isascii() or any(char.isspace() for char in scope)
            for scope in settings.oauth_required_scopes
        ):
            raise EditorialError(ErrorCode.INVALID_ARGUMENT, "Configure non-empty OAuth scopes.")
