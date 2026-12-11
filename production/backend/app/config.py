from functools import lru_cache
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_SECRET_KEY = "change-me-generate-with-secrets-token-hex"


class Settings(BaseSettings):
    app_name: str = "Trickee EV Intelligence API"
    api_prefix: str = "/api/v1"
    database_url: str = "sqlite:///./trickee.db"
    secret_key: str = DEFAULT_SECRET_KEY
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    allowed_origins: str = "http://localhost:3000"
    model_dir: str = "models_ml"
    demo_seed: bool = False
    oem_showcase_enabled: bool = False
    demo_admin_password: str | None = None
    demo_fleet_password: str | None = None
    demo_driver_password: str | None = None
    openweather_api_key: str | None = None
    google_maps_api_key: str | None = None
    google_places_api_key: str | None = None
    external_api_timeout_seconds: float = 6.0
    external_context_redis_cache_enabled: bool = True
    external_context_stale_cache_seconds: int = 86_400
    external_context_h3_enabled: bool = True
    external_context_h3_resolution: int = 10
    external_context_weather_h3_resolution: int = 6
    google_external_daily_limit: int = 1_500
    openweather_external_daily_limit: int = 1_000
    notification_provider: str = "dashboard"
    notification_webhook_url: str | None = None
    firebase_project_id: str | None = None
    firebase_service_account_path: str | None = None
    firebase_service_account_json: str | None = None
    firebase_auth_enabled: bool = False
    firebase_fcm_enabled: bool = False
    supabase_jwt_secret: str | None = None
    supabase_url: str | None = None
    supabase_anon_key: str | None = None
    supabase_jwks_url: str | None = None
    supabase_jwt_audience: str = "authenticated"
    google_oauth_client_ids: str | None = None
    google_oauth_hosted_domain: str | None = None
    auth_required_provider: str = "legacy"
    finance_enabled: bool = False
    finance_demo_login_enabled: bool = False
    soc5_service_url: str | None = None
    soc5_internal_key: str | None = None
    soc5_enabled: bool = False
    soc5_demo_comparison_enabled: bool = False
    legacy_auth_enabled: bool = True
    refresh_token_expire_days: int = 30
    llm_provider: str = "gemini"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.5-flash"
    charging_google_search_enabled: bool = False
    groq_api_key: str | None = None
    groq_model: str = "llama-3.1-8b-instant"
    ai_request_timeout_seconds: float = 15.0
    ai_max_retries: int = 1
    ai_max_input_chars: int = 4_000
    ai_max_output_tokens: int = 220
    assistant_rate_limit_per_hour: int = 20
    notification_personalization_rate_limit_per_hour: int = 10
    charger_recommendation_rate_limit_per_hour: int = 30
    route_explanation_rate_limit_per_hour: int = 30
    fleet_summary_rate_limit_per_hour: int = 20
    coaching_rate_limit_per_day: int = 10
    resend_api_key: str | None = None
    report_email_provider: str = 'resend'
    report_gmail_client_id: str | None = None
    report_gmail_client_secret: str | None = None
    report_gmail_refresh_token: str | None = None
    report_from_email: str | None = None
    report_to_emails: str | None = None
    redis_url: str | None = None
    redis_namespace: str = Field(default="trickee", min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    serving_worker_count: int = Field(default=1, ge=1, le=8)
    live_state_redis_enabled: bool = True
    live_state_ttl_seconds: int = 300
    environment: str = "development"
    max_request_body_bytes: int = 2_000_000
    global_rate_limit_per_minute: int = 600
    auth_rate_limit_per_minute: int = 20
    telemetry_rate_limit_per_minute: int = 120
    intelligence_rate_limit_per_minute: int = 90
    ai_rate_limit_per_minute: int = 20
    websocket_ticket_rate_limit_per_minute: int = 30
    gps_pilot_monitoring_url: str = ""
    gps_pilot_monitoring_audience: str = ""
    gps_pilot_request_timeout_seconds: float = 6.0

    # Deployment policy values require vehicle/model validation before live use.
    supervisor_max_age_seconds: float = Field(default=15, gt=0, le=600)
    supervisor_max_gap_seconds: float = Field(default=10, gt=0, le=600)
    supervisor_clock_skew_seconds: float = Field(default=2, ge=0, le=10)
    supervisor_prediction_max_age_seconds: float = Field(default=15, gt=0, le=600)
    supervisor_model_cadence_seconds: float | None = Field(default=None, gt=0, le=600)
    supervisor_anchor_max_age_seconds: float = Field(default=120, gt=0, le=600)
    supervisor_gps_max_age_seconds: float = Field(default=5, gt=0, le=30)
    supervisor_gps_max_gap_seconds: float = Field(default=10, gt=0, le=60)
    supervisor_hot_battery_c: float = Field(default=60, ge=40, le=80)
    decision_worker_count: int = Field(default=2, ge=1, le=4)
    decision_concurrency_limit: int = Field(default=4, ge=1, le=32)
    database_request_concurrency: int = Field(default=8, ge=1, le=12)
    database_request_queue: int = Field(default=64, ge=0, le=256)
    database_request_wait_ms: float = Field(default=100, gt=0, le=200)
    decision_deadline_ms: float = Field(default=200, gt=0, le=200)
    decision_target_p90_ms: float = Field(default=100, gt=0)
    decision_target_p95_ms: float = Field(default=200, gt=0)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        protected_namespaces=("settings_",),
        hide_input_in_errors=True,
    )

    @model_validator(mode="after")
    def validate_production_secrets(self):
        if self.serving_worker_count > 1 and (not self.redis_url or not self.live_state_redis_enabled):
            raise ValueError("Multiple serving workers require shared Redis limits and live state")
        if self.serving_worker_count > 1 and self.environment.lower() in {"production", "prod"}:
            url = urlsplit(self.redis_url)
            query = parse_qs(url.query)
            if (url.scheme != "rediss" or not url.password
                    or query.get("ssl_cert_reqs") != ["required"]
                    or query.get("ssl_check_hostname") != ["true"]
                    or not query.get("ssl_ca_certs")):
                raise ValueError("Production shared Redis requires AUTH, TLS CA and hostname verification")
        if not self.decision_target_p90_ms <= self.decision_target_p95_ms <= self.decision_deadline_ms:
            raise ValueError("Decision targets must satisfy p90 <= p95 <= deadline")
        if not self.database_url.startswith("sqlite") and self.secret_key == DEFAULT_SECRET_KEY:
            raise ValueError("SECRET_KEY must be set to a non-default value for non-SQLite deployments")
        if self.environment.lower() in {"production", "prod"} and self.database_url.startswith("sqlite"):
            raise ValueError("DATABASE_URL must point to Postgres in production")
        # Legacy auth is needed for the mobile driver app's email/password login.
        # if self.environment.lower() in {"production", "prod"} and self.legacy_auth_enabled:
        #     raise ValueError("LEGACY_AUTH_ENABLED must remain false in production")
        return self

    @property
    def sqlalchemy_database_url(self) -> str:
        if self.database_url.startswith("postgres://"):
            return self.database_url.replace("postgres://", "postgresql://", 1)
        return self.database_url

    @property
    def allowed_origin_list(self) -> list[str]:
        origins = [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]
        production_origins = [
            "https://trickee-evify-live.vercel.app",
        ]
        return list(dict.fromkeys([*origins, *production_origins]))

    @property
    def report_to_email_list(self) -> list[str]:
        if not self.report_to_emails:
            return []
        return [email.strip() for email in self.report_to_emails.split(",") if email.strip()]

    @property
    def model_path(self) -> Path:
        return Path(self.model_dir) / "battery_model_v4_1.pth"

    @property
    def scaler_path(self) -> Path:
        return Path(self.model_dir) / "scaler_v4_1.joblib"

    @property
    def y_scaler_path(self) -> Path:
        return Path(self.model_dir) / "y_scaler_v4_1.joblib"


@lru_cache
def get_settings() -> Settings:
    return Settings()
