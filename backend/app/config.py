import os
from typing import Optional
from pydantic_settings import BaseSettings

_cur_dir = os.path.dirname(os.path.abspath(__file__))
_possible_envs = [
    os.path.join(os.getcwd(), ".env"),
    os.path.join(os.getcwd(), "backend", ".env"),
    os.path.abspath(os.path.join(_cur_dir, "..", ".env")),
    os.path.abspath(os.path.join(_cur_dir, "..", "..", "backend", ".env")),
    os.path.abspath(os.path.join(_cur_dir, "..", "..", ".env"))
]
_active_env = next((p for p in _possible_envs if os.path.isfile(p)), ".env")

DEFAULT_PRODUCTION_FRONTEND_URL = "https://emamuk.vercel.app"


def _normalize_origin_url(raw_url: str) -> str:
    value = (raw_url or "").strip().rstrip("/")
    if not value:
        return ""
    if value.startswith(("https://", "http://")):
        return value
    return f"https://{value.lstrip('/')}"


def _resolve_frontend_base_url(cfg: Optional["Settings"] = None) -> str:
    frontend_url = (getattr(cfg, "FRONTEND_URL", "") if cfg is not None else os.getenv("FRONTEND_URL", "")) or ""
    normalized_frontend = _normalize_origin_url(frontend_url)
    if normalized_frontend:
        return normalized_frontend

    allowed_origins = (getattr(cfg, "ALLOWED_ORIGINS", "") if cfg is not None else os.getenv("ALLOWED_ORIGINS", "")) or ""
    for origin in allowed_origins.split(","):
        candidate = origin.strip().rstrip("/")
        if not candidate or candidate == "*":
            continue
        if candidate.startswith(("https://", "http://")) and "localhost" not in candidate and "127.0.0.1" not in candidate:
            return candidate

    vercel_url = (
        os.getenv("VERCEL_PROJECT_PRODUCTION_URL", "")
        or os.getenv("VERCEL_URL", "")
    ).strip()
    if vercel_url and "localhost" not in vercel_url and "127.0.0.1" not in vercel_url:
        return _normalize_origin_url(vercel_url)

    return DEFAULT_PRODUCTION_FRONTEND_URL


def resolve_portal_url(path: str, cfg: Optional["Settings"] = None) -> str:
    """Resolves a relative or portal path into a complete HTTPS URL for external emails."""
    raw = (path or "").strip()
    if not raw:
        return _resolve_frontend_base_url(cfg)
    if raw.startswith(("https://", "http://")) and not raw.startswith(("https:///", "http:///")):
        return raw

    cleaned_path = "/" + raw.lstrip("/")
    if raw.startswith("http:///"):
        cleaned_path = "/" + raw[len("http:///"):].lstrip("/")
    elif raw.startswith("https:///"):
        cleaned_path = "/" + raw[len("https:///"):].lstrip("/")

    base = _resolve_frontend_base_url(cfg).rstrip("/")
    return f"{base}{cleaned_path}"


class Settings(BaseSettings):
    MONGODB_URI: str = os.getenv("MONGODB_URI") or os.getenv("MONGO_URI") or os.getenv("MONGODB_URL") or os.getenv("MONGO_URL") or "mongodb://localhost:27017"
    MONGODB_DB_NAME: str = os.getenv("MONGODB_DB_NAME") or os.getenv("MONGO_DB_NAME") or "alarabia_db"
    
    SMTP_SERVER: str = os.getenv("SMTP_SERVER", "")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", 587))
    SMTP_USERNAME: str = os.getenv("SMTP_USERNAME", "")
    SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "")
    EMAIL_FROM: str = os.getenv("EMAIL_FROM", "info.emam.uk@gmail.com")
    INSTITUTE_NOTIFICATION_EMAIL: str = os.getenv("INSTITUTE_NOTIFICATION_EMAIL", "tahami@emam.uk")
    ADMIN_ALERT_EMAIL: str = os.getenv("ADMIN_ALERT_EMAIL", "tahami@emam.uk")
    
    WHATSAPP_API_URL: str = os.getenv("WHATSAPP_API_URL", "")
    WHATSAPP_API_TOKEN: str = os.getenv("WHATSAPP_API_TOKEN", "")
    INSTITUTE_WHATSAPP_NUMBER: str = os.getenv("INSTITUTE_WHATSAPP_NUMBER", "+92 317 3141721")
    
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", os.getenv("VERCEL_ENV", "development"))

    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "")
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24
    ADMIN_USERNAME: str = os.getenv("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD: str = os.getenv("ADMIN_PASSWORD", "")

    # Cloudinary configuration (optional, falls back gracefully to safe handling)
    CLOUDINARY_CLOUD_NAME: str = os.getenv("CLOUDINARY_CLOUD_NAME", "")
    CLOUDINARY_API_KEY: str = os.getenv("CLOUDINARY_API_KEY", "")
    CLOUDINARY_API_SECRET: str = os.getenv("CLOUDINARY_API_SECRET", "")

    # CORS configuration
    ALLOWED_ORIGINS: str = os.getenv("ALLOWED_ORIGINS", "")

    # Enterprise Infrastructure & Observability (Optional / Gradual Rollout)
    UPSTASH_REDIS_REST_URL: str = os.getenv("UPSTASH_REDIS_REST_URL", "")
    UPSTASH_REDIS_REST_TOKEN: str = os.getenv("UPSTASH_REDIS_REST_TOKEN", "")
    RESEND_API_KEY: str = os.getenv("RESEND_API_KEY", "")
    EMAIL_PROVIDER: str = os.getenv("EMAIL_PROVIDER", "auto")  # auto | resend | smtp
    EMAIL_MAX_RETRIES: int = int(os.getenv("EMAIL_MAX_RETRIES", 2))
    RATE_LIMIT_MAX_BUCKETS: int = int(os.getenv("RATE_LIMIT_MAX_BUCKETS", 10000))
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

    # Portal URLs for credential notices
    FRONTEND_URL: str = os.getenv("FRONTEND_URL", "")
    STUDENT_PORTAL_URL: str = os.getenv("STUDENT_PORTAL_URL") or f"{_resolve_frontend_base_url()}/student/login"
    INSTRUCTOR_PORTAL_URL: str = os.getenv("INSTRUCTOR_PORTAL_URL") or f"{_resolve_frontend_base_url()}/instructor/login"

    # Institute Fee Payment Instructions Configuration
    FEE_BANK_NAME: str = os.getenv("FEE_BANK_NAME", "Meezan Bank")
    FEE_ACCOUNT_TITLE: str = os.getenv("FEE_ACCOUNT_TITLE", "Emam")
    FEE_ACCOUNT_NUMBER: str = os.getenv("FEE_ACCOUNT_NUMBER", "01020108924018")
    FEE_IBAN: str = os.getenv("FEE_IBAN", "PK64MEZN0001020108924018")
    FEE_RAAST_ID: str = os.getenv("FEE_RAAST_ID", "+92 317 3141721")
    FEE_EASYPAISA_JAZZCASH: str = os.getenv("FEE_EASYPAISA_JAZZCASH", "+92 331 89675343 (Emam)")
    FEE_VERIFICATION_WHATSAPP: str = os.getenv("FEE_VERIFICATION_WHATSAPP", "+92 317 3141721")
    FEE_VERIFICATION_EMAIL: str = os.getenv("FEE_VERIFICATION_EMAIL", "info.emam.uk@gmail.com")

    class Config:
        env_file = _active_env
        extra = "ignore"

def validate_production_config(cfg: Settings) -> None:
    """
    Strictly validates configuration integrity.
    Fails safely and immediately if critical secrets are insecure in production.
    """
    is_prod = cfg.ENVIRONMENT.lower() in ["production", "prod"]
    jwt_secret = cfg.JWT_SECRET_KEY.strip() if cfg.JWT_SECRET_KEY else ""

    if is_prod:
        if not jwt_secret:
            raise RuntimeError(
                "CRITICAL SECURITY CONFIGURATION ERROR: JWT_SECRET_KEY is missing or empty in production."
            )
        if jwt_secret.lower() in ["secret", "changeme", "admin", "jwtsecret", "default", "12345678"]:
            raise RuntimeError(
                "CRITICAL SECURITY CONFIGURATION ERROR: JWT_SECRET_KEY is set to a trivial/insecure default."
            )
        if len(jwt_secret) < 32:
            raise RuntimeError(
                "CRITICAL SECURITY CONFIGURATION ERROR: JWT_SECRET_KEY must be at least 32 characters in production."
            )
        if not cfg.ALLOWED_ORIGINS.strip():
            print("[SECURITY WARNING] ALLOWED_ORIGINS is not configured in production. Configure explicit frontend origins to lock down CORS.")
        if not cfg.CLOUDINARY_CLOUD_NAME.strip():
            print("[INFRA WARNING] CLOUDINARY_CLOUD_NAME is not configured in production. Ephemeral local uploads will not persist on serverless hosts.")
        if not cfg.RESEND_API_KEY.strip() and (not cfg.SMTP_USERNAME.strip() or not cfg.SMTP_PASSWORD.strip()):
            print("[INFRA WARNING] Neither RESEND_API_KEY nor SMTP credentials are configured in production. Emails will run in mock mode.")
    else:
        # Development fallback with warning
        if not jwt_secret or jwt_secret.lower() == "secret":
            print("[SECURITY WARNING] Running with development JWT secret key. DO NOT USE IN PRODUCTION.")
            if not cfg.JWT_SECRET_KEY:
                import secrets
                cfg.JWT_SECRET_KEY = secrets.token_hex(32)
        if not cfg.ADMIN_PASSWORD:
            cfg.ADMIN_PASSWORD = os.getenv("DEFAULT_ADMIN_PASSWORD", "")

settings = Settings()
validate_production_config(settings)

