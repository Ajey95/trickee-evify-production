from datetime import date, datetime
from typing import Literal
from decimal import Decimal
from pydantic import Field
from app.schemas.finance_economics import Strict
from app.schemas.planning import Key

PURPOSE = "programme_summary"
SHARED_FIELDS = ["safety", "maintenance", "carbon", "pending_trips", "source_through"]


class Action(Strict):
    asset_id: Key
    action_id: Key


class Reserve(Action):
    benefit: Literal["pilot_badge"]


class Service(Action):
    record_key: Key
    expected_revision: int = Field(ge=0)
    serviced_on: date
    odometer_km: Decimal | None = Field(None, ge=0, le=9999999, decimal_places=3)
    service_type: Literal["routine", "commissioning", "odometer_observation"]
    source: str = Field(min_length=1, max_length=120)
    is_void: bool = False


class Meter(Action):
    trip_id: Key
    receipt_reference: str = Field(min_length=1, max_length=120)
    expected_revision: int = Field(ge=0)
    wall_kwh: Decimal = Field(ge=0, le=10000, decimal_places=6)
    allocation: Literal["entire_meter_reading_exclusively_for_this_trip"]
    is_void: bool = False


class Credit(Action):
    case_id: Key
    month: date
    transition: Literal["draft", "submit", "review", "reject", "issue", "sell"]
    expected_revision: int = Field(ge=0)
    evidence_reference: str = Field(min_length=1, max_length=160)
    registry_reference: str | None = Field(None, min_length=1, max_length=120)


class Policy(Strict):
    asset_id: Key
    partner_id: Key
    effective_at: datetime
    vehicle_class: Literal["scooter", "car"]
    fuel: Literal["petrol", "diesel"]
    km_per_litre: Decimal = Field(gt=0, le=150, decimal_places=3)
    efficiency: Decimal = Field(gt=0, le=1, decimal_places=4)
    award_points: int = Field(ge=0, le=1000)
    badge_cost: int = Field(ge=1, le=10000)
    service_days: int = Field(ge=1, le=730)
    service_km: int = Field(ge=1, le=100000)
    comparator_reference: str = Field(min_length=1, max_length=160)
    provenance: Literal["synthetic_demo_assumptions"]


class Sharing(Strict):
    revision: int
    recorded_at: datetime
    command_hash: str
    active: bool
    granted: bool
    share_id: str | None
    scope: Literal["programme_summary"]
    shared_fields: list[str]


class Safety(Strict):
    driving_score: dict | None = None
    state: str
    eligible_trips: int
    moving_seconds: float
    braking_events: int
    acceleration_events: int
    events_per_hour: float | None
    overspeed: Literal["unavailable"]


class Carbon(Strict):
    pending_trips: int | None
    source_through: datetime | None
    coverage_basis: Literal["as_known_at_cutoff", "posting_history_only"]
    month: date
    as_of: datetime
    state: str
    eligible_trips: int
    missing_trips: int
    known_km: Decimal
    fuel_kg_co2: Decimal
    grid_kg_co2: Decimal
    avoided_kg_co2: Decimal
    unit: Literal["kgCO2"]
    scope: str
    provenance: str
    evidence_digest: str


class Maintenance(Strict):
    state: str
    routine: dict
    service_action: str
    policy_id: str | None
    provenance: str | None
    health: dict
    safety: dict


class SharedSummary(Strict):
    pending_trips: int
    source_through: datetime | None
    safety: Safety
    maintenance: Maintenance
    carbon: Carbon


class Benefit(Strict):
    id: str
    cost: int
    provenance: str
    inventory: str


class Rewards(Strict):
    balance: int
    benefits: list[Benefit]


class CreditAvailability(Strict):
    issuance_enabled: Literal[False]
    sales_enabled: Literal[False]
    registry_connected: Literal[False]


class Summary(SharedSummary):
    rewards: Rewards
    credit: CreditAvailability


class RewardAction(Strict):
    id: str
    operation: Literal["reserve", "consume", "release"]
    benefit: Literal["pilot_badge"]
    points: int
    balance_after: int
    policy_id: str
    provenance: Literal["noncash_demo"]
    fulfilment: Literal["local_only"]


class ServiceView(Strict):
    id: str
    record_key: str
    revision: int
    previous_id: str | None
    service_type: str
    serviced_on: date
    odometer_km: Decimal | None
    source: str
    is_void: bool


class CreditView(Strict):
    state: str
    revision: int
    actor: str
    digest: str
    month: date
    evidence_reference: str
    registry_reference: str | None
    provenance: Literal["internal_pilot_review"]
    issued_units: Literal[0]
    avoided_kg_co2: Decimal


class CreditCase(CreditView):
    current_state: str
    case_id: str
    issuance_enabled: Literal[False]
    sales_enabled: Literal[False]
    audit: list[dict]


class MeterView(Strict):
    id: str
    revision: int


class PolicyView(Strict):
    id: str
    settings: dict


class InsuranceView(Strict):
    driving_score: dict | None = None
    state: str
    purpose: Literal["driving_behaviour"]
    proposed_premium: Decimal | None
    policy_id: str | None
    approved: Literal[False]
    beneficiary_id: str
    month: date
    rule_version: str | None
    evidence_digest: str | None
    exposure_seconds: float
    eligible_pairs: int
    distinct_days: int
    source_reference: str | None
    provenance: str | None = None
    currency: str | None = None
    harsh_events_per_moving_hour: float | None = None
    reason: str | None = None


class Page(Strict):
    entries: list[dict]
    next_offset: int | None
