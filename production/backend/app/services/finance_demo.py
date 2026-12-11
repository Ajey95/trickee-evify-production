"""Password access for the isolated local showcase, never a production identity."""
from app.config import get_settings

DEMO_USER_ID = "showcase-emi-demo"
DEMO_EMAIL = "emi.demo@showcase.example.com"
DEALER_DEMO_PARTNER = "dealer-finance-demo"
DEMO_PARTNERS = frozenset({"showcase-isolated", "isolated-programme-demo", DEALER_DEMO_PARTNER})


def enabled(settings=None):
    settings = settings or get_settings()
    return (settings.finance_demo_login_enabled and settings.finance_enabled
            and settings.environment.lower() == "demo"
            and settings.database_url.startswith("sqlite:"))


def is_demo_user(user):
    return (enabled() and user.id == DEMO_USER_ID and user.email == DEMO_EMAIL
            and user.role == "finance_partner" and user.auth_provider == "demo"
            and not user.driver_id and not user.fleet_id and not user.google_sub)
