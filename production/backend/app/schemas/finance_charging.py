from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from urllib.parse import urlsplit
from pydantic import Field, model_validator
from app.schemas.finance_economics import Money, Quantity, Rate, Strict

Action = Annotated[str, Field(min_length=1, max_length=80)]
Latitude = Annotated[float, Field(ge=-90, le=90, allow_inf_nan=False)]
Longitude = Annotated[float, Field(ge=-180, le=180, allow_inf_nan=False)]
Currency = Annotated[str, Field(pattern="^[A-Z]{3}$")]
Station = Annotated[str, Field(min_length=1, max_length=255)]


def has_charging_reason(note: str | None) -> bool:
    value = (note or "").strip()
    return len(value) >= 3 and any(char.isalnum() for char in value)


class ChargingCostCommand(Strict):
    asset_id: str
    partner_id: str | None = None
    action_id: Action
    expected_revision: int = Field(ge=0)
    mode: Literal["estimate", "manual", "exclude"]
    amount: Money | None = None
    currency: Currency = "INR"
    charged_kwh: Quantity | None = None
    tariff_id: str | None = None
    station_name: Station | None = None
    station_place_id: Station | None = None
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    note: str | None = Field(default=None, max_length=255)
    replace_manual: bool = False

    @model_validator(mode="after")
    def check_command(self):
        if (self.latitude is None) != (self.longitude is None) or len(
            self.model_fields_set & {"latitude", "longitude"}
        ) == 1:
            raise ValueError("Supply both charging coordinates")
        if self.mode == "manual" and self.amount is None:
            raise ValueError("Supply the amount paid")
        if self.mode != "manual" and self.amount is not None:
            raise ValueError("Amounts apply to manual payments only")
        if self.mode in {"manual", "exclude"} and len(self.note or "") < 3:
            raise ValueError("Explain this correction")
        return self


class ChargingTariffCommand(Strict):
    partner_id: str
    action_id: Action
    supersedes_tariff_id: str | None = None
    name: str = Field(min_length=1, max_length=120)
    region: str = Field(min_length=1, max_length=120)
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    radius_m: int = Field(ge=1, le=25000)
    station_place_id: Station | None = None
    currency: Currency
    unit_price_per_kwh: Rate
    session_fee: Money = Decimal(0)
    charging_efficiency: Decimal = Field(
        default=Decimal(1), ge=Decimal(".1"), le=1, allow_inf_nan=False
    )
    valid_from: date
    valid_to: date
    source_url: str = Field(max_length=1000)
    source_checked_on: date

    @model_validator(mode="after")
    def check_tariff(self):
        if (self.latitude is None) != (self.longitude is None) or (
            self.latitude is None and not self.station_place_id
        ):
            raise ValueError("Supply a station identifier or a complete geofence")
        url = urlsplit(self.source_url)
        if url.scheme != "https" or not url.hostname or url.username or url.password:
            raise ValueError(
                "Use a public HTTPS tariff reference without embedded credentials"
            )
        if not 0 <= (self.valid_to - self.valid_from).days <= 366:
            raise ValueError("Choose a valid tariff period of up to 366 days")
        return self


class RetireTariffCommand(Strict):
    partner_id: str
    action_id: Action
    note: str = Field(min_length=3, max_length=255)


class ChargingLocation(Strict):
    operator: str | None = None
    latitude: Latitude | None
    longitude: Longitude | None
    area: str | None
    station_name: str | None
    place_id: str | None
    maps_url: str | None


class ChargingCostView(Strict):
    costing: dict | None = None
    bill: dict | None = None
    session_id: str
    asset_id: str
    owner_key: str
    revision: int
    local_date: date
    status: Literal["pending", "unavailable", "estimated", "manual", "excluded"]
    amount: float | None
    estimated_amount: float | None
    estimated_currency: Currency | None = None
    currency: Currency
    energy_kwh: float | None
    energy_source: (
        Literal["driver_reported", "charging_telemetry", "battery_capacity_soc", "engineering_model"] | None
    )
    unit_price_per_kwh: float | None
    session_fee: float | None
    charging_efficiency: float | None
    source: Literal[
        "manual", "reviewed_tariff", "google_search", "unavailable", "pending"
    ]
    source_url: str | None
    source_checked_on: date | None
    source_quote: str | None
    location: ChargingLocation
    reason: str | None
    correction_note: str | None
    can_edit: bool
    can_estimate: bool
    tariff_id: str | None
    google_search_html: None = None
    linked_expense_id: str | None = None
