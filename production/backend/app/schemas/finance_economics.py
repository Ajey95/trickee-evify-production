from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from urllib.parse import urlsplit
from pydantic import BaseModel, ConfigDict, Field, model_validator

Money = Annotated[
    Decimal,
    Field(ge=0, le=Decimal("999999999999.99"), decimal_places=2, allow_inf_nan=False),
]
Rate = Annotated[
    Decimal, Field(ge=0, le=1000000, decimal_places=4, allow_inf_nan=False)
]
Quantity = Annotated[
    Decimal, Field(ge=0, le=10000, decimal_places=6, allow_inf_nan=False)
]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Rates(Strict):
    base_fare: Rate = Decimal(0)
    per_km: Rate = Decimal(0)
    per_minute: Rate = Decimal(0)
    minimum_fare: Rate = Decimal(0)
    fee_percent: (
        Annotated[Decimal, Field(ge=0, le=100, decimal_places=4, allow_inf_nan=False)]
        | None
    ) = None
    energy_price_per_kwh: Rate | None = None
    charging_efficiency: Annotated[
        Decimal, Field(ge=Decimal(".1"), le=1, allow_inf_nan=False)
    ] = Decimal(1)
    benchmark_wh_per_km: (
        Annotated[Decimal, Field(gt=0, le=5000, allow_inf_nan=False)] | None
    ) = None
    benchmark_context: str = Field(default="", max_length=255)
    positive_current: Literal["unknown", "discharge", "charge"] = "unknown"


class RateCommand(Strict):
    partner_id: str
    name: str = Field(min_length=1, max_length=120)
    region: str = Field(min_length=1, max_length=120)
    work_type: Literal["ride", "delivery"]
    vehicle_type: str = Field(min_length=1, max_length=40)
    currency: str = Field(pattern="^[A-Z]{3}$")
    valid_from: date
    valid_to: date
    source_url: str = Field(max_length=1000)
    source_checked_on: date
    rates: Rates

    @model_validator(mode="after")
    def validate_card(self):
        url = urlsplit(self.source_url)
        if url.scheme != "https" or not url.hostname or url.username or url.password:
            raise ValueError(
                "Use a public HTTPS reference without embedded credentials"
            )
        if (
            self.valid_to < self.valid_from
            or (self.valid_to - self.valid_from).days > 366
        ):
            raise ValueError("Rate validity must cover at most 366 days")
        if not any(
            (
                self.rates.base_fare,
                self.rates.per_km,
                self.rates.per_minute,
                self.rates.minimum_fare,
            )
        ):
            raise ValueError("At least one published fare component is required")
        return self


class AssignRates(Strict):
    partner_id: str
    rate_card_ids: list[str] = Field(max_length=20)


class TripCommand(Strict):
    asset_id: str
    action_id: str = Field(min_length=1, max_length=80)
    expected_revision: int = Field(ge=0)
    mode: Literal["manual", "local_rate", "unpaid"]
    currency: str = Field(default="INR", pattern="^[A-Z]{3}$")
    amount_basis: Literal["payout", "gross"] = "payout"
    amount: Money | None = None
    platform_fee: Money | None = None
    ride_reference: str | None = Field(default=None, min_length=1, max_length=128)
    rate_card_id: str | None = None
    region: str = Field(default="", max_length=120)
    work_type: Literal["ride", "delivery"] = "ride"
    vehicle_type: str = Field(default="", max_length=40)
    distance_km: Quantity | None = None
    energy_kwh: Quantity | None = None
    energy_cost: Money | None = None
    note: str = Field(default="", max_length=255)

    @model_validator(mode="after")
    def validate_amount(self):
        if self.mode == "manual" and self.amount is None:
            raise ValueError("Enter the trip amount")
        if (
            self.amount_basis == "gross"
            and self.platform_fee is not None
            and self.amount is not None
            and self.platform_fee > self.amount
        ):
            raise ValueError("Platform fee exceeds the stated fare")
        return self


class ExpenseCommand(Strict):
    asset_id: str
    partner_id: str | None = None
    owner_key: str | None = Field(default=None, max_length=40)
    charging_session_id: str | None = Field(default=None, max_length=36)
    entry_id: str = Field(min_length=1, max_length=80)
    action_id: str = Field(min_length=1, max_length=80)
    expected_revision: int = Field(ge=0)
    local_date: date
    currency: str = Field(default="INR", pattern="^[A-Z]{3}$")
    category: Literal["charging", "toll", "parking", "maintenance", "other"]
    amount: Money
    note: str = Field(default="", max_length=255)
    is_void: bool = False


class CoverageCommand(Strict):
    asset_id: str
    partner_id: str | None = None
    owner_key: str | None = Field(default=None, max_length=40)
    action_id: str = Field(min_length=1, max_length=80)
    expected_revision: int = Field(ge=0)
    local_date: date
    currency: str = Field(default="INR", pattern="^[A-Z]{3}$")
    earnings_complete: bool
    expenses_complete: bool
    energy_cost_override: Money | None = None
    energy_reference: str = Field(default="", max_length=255)

    @model_validator(mode="after")
    def reference_required(self):
        if self.energy_cost_override is not None and not self.energy_reference:
            raise ValueError("Explain the declared work-energy cost")
        return self


class AdminAmountCommand(Strict):
    partner_id: str
    asset_id: str
    action_id: str = Field(min_length=1, max_length=80)
    expected_revision: int = Field(ge=0)
    expected_bill_revision: int = Field(ge=0)
    currency: str = Field(pattern="^[A-Z]{3}$")
    amount_basis: Literal["payout", "gross"] = "payout"
    amount: Money
    platform_fee: Money | None = None
    source_reference: str = Field(min_length=1, max_length=255)

    @model_validator(mode="after")
    def fee_valid(self):
        if (
            self.amount_basis == "gross"
            and self.platform_fee is not None
            and self.platform_fee > self.amount
        ):
            raise ValueError("Platform fee exceeds the stated fare")
        return self
