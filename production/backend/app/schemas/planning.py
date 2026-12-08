"""Driver-declared planning contracts. Monetary JSON fields serialize as decimal strings."""

from calendar import monthrange
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Annotated, Literal
from pydantic import Field, model_validator
from app.schemas.finance_economics import Money, Quantity, Rate, Strict

Currency = Literal["INR", "USD", "EUR", "GBP"]
Key = Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[a-zA-Z0-9_-]+$")]
Provenance = Literal["driver_declared", "demo"]
Kind = Literal["essentials", "emi", "fixed", "annual_insurance", "savings"]


class Write(Strict):
    asset_id: Key
    action_id: Key
    expected_revision: int = Field(ge=0)


class WorkDate(Strict):
    day: date
    expected_km: Quantity
    maximum_km: Quantity | None = None

    @model_validator(mode="after")
    def capacity(self):
        if self.maximum_km is not None and self.expected_km > self.maximum_km:
            raise ValueError("Expected distance exceeds declared capacity")
        return self


class Obligation(Strict):
    id: Key
    kind: Kind
    amount: Money
    due: date
    paid: Money | None
    observed_on: date | None = None
    payment_reference: str | None = Field(default=None, max_length=120)
    payment_funding: Literal["tracked_cash", "unknown"] = "unknown"
    scheduled_plan_id: Key | None = None

    @model_validator(mode="after")
    def payment(self):
        if (self.paid is None) != (self.observed_on is None):
            raise ValueError("A cumulative payment needs its observation date")
        if self.paid is not None and self.paid > self.amount:
            raise ValueError("Reported payment exceeds face amount")
        if self.scheduled_plan_id and self.kind != "emi":
            raise ValueError("A finance plan can evidence an EMI schedule")
        return self


class Snapshot(Strict):
    close: date
    cash: Money
    earmarks: dict[Key, Money]
    paid_at_close: dict[Key, Money | None]

    @model_validator(mode="after")
    def reconcile(self):
        if sum(self.earmarks.values()) > self.cash:
            raise ValueError("Earmarks must be included in available cash")
        return self


class Receivable(Strict):
    id: Key
    amount: Money
    expected_on: date | None


class Settlements(Strict):
    through: date
    receivables: list[Receivable] = Field(max_length=120)

    @model_validator(mode="after")
    def reconcile(self):
        if len({r.id for r in self.receivables}) != len(self.receivables):
            raise ValueError("Use unique outstanding receipt references")
        if any(
            r.expected_on and r.expected_on <= self.through for r in self.receivables
        ):
            raise ValueError("Use a revised future receipt date or unknown")
        return self


class Assumptions(Strict):
    buffer: Money
    downside_payout_factor: Annotated[Decimal, Field(ge=0, le=1, decimal_places=4)]
    settlement_lag_days: int | None = Field(default=None, ge=0, le=62)
    purchase_cost_per_km: Rate | None = None


class GoalCommand(Write):
    month: date
    effective_from: date
    currency: Currency
    provenance: Provenance = "driver_declared"
    snapshot: Snapshot
    settlements: Settlements | None = None
    obligations: list[Obligation] = Field(max_length=120)
    work_dates: list[WorkDate] = Field(max_length=31)
    assumptions: Assumptions

    @model_validator(mode="after")
    def dates_and_keys(self):
        last = self.month.replace(day=monthrange(self.month.year, self.month.month)[1])
        if (
            self.month.day != 1
            or not self.month - timedelta(days=1) <= self.snapshot.close <= last
        ):
            raise ValueError(
                "Use month start and a closing cash date within the budget period or its eve"
            )
        if self.effective_from > last:
            raise ValueError("Effective date exceeds the budget period")
        dates = [x.day for x in self.work_dates]
        if len(set(dates)) != len(dates) or any(
            d < self.month or d > last for d in dates
        ):
            raise ValueError("Use distinct work dates in the budget month")
        keys = {x.id for x in self.obligations}
        if (
            len(keys) != len(self.obligations)
            or self.snapshot.earmarks.keys() - keys
            or self.snapshot.paid_at_close.keys() != keys
        ):
            raise ValueError(
                "Give each obligation a unique ID and an explicit paid-at-close amount or null"
            )
        for item in self.obligations:
            months_out = (item.due.year - last.year) * 12 + item.due.month - last.month
            if item.due < self.month or (
                months_out > (11 if item.kind == "annual_insurance" else 0)
            ):
                raise ValueError(
                    "Use dated period obligations or annual premium due within its annual cycle"
                )
            baseline = self.snapshot.paid_at_close[item.id]
            if baseline is not None and baseline > item.amount:
                raise ValueError("Payment at close exceeds face amount")
            if (
                item.observed_on
                and item.observed_on <= self.snapshot.close
                and baseline != item.paid
            ):
                raise ValueError(
                    "Closing cash must absorb previously observed payments"
                )
        return self


class WorkdayCommand(Write):
    day: date
    currency: Currency
    provenance: Provenance = "driver_declared"
    classification: Literal["worked", "no_work", "incomplete"]
    all_work_km: Quantity | None
    all_distance_complete: bool
    deadhead_km: Quantity | None = None
    other_expenses_reviewed: bool = False
    full_energy_cost: Money | None = None
    energy_reference: str | None = Field(default=None, max_length=120)
    earnings_complete: bool
    expenses_complete: bool
    cash_receipts: Money | None = None
    # Explicitly attest actual cash movements for closed days. Expense and charging
    # ledger rows are deducted separately; this field is additional outflows only.
    additional_cash_out: Money | None = None
    excluded_obligation_expenses: dict[Key, Key] = Field(
        default_factory=dict, max_length=120
    )
    evidence_reference: str = Field(min_length=1, max_length=120)

    @model_validator(mode="after")
    def distance_and_cost(self):
        if self.classification == "no_work" and (
            self.all_work_km != 0 or not self.all_distance_complete
        ):
            raise ValueError(
                "A no-work declaration requires explicit zero total distance"
            )
        if (
            self.classification == "worked"
            and self.all_distance_complete
            and not self.all_work_km
        ):
            raise ValueError("Worked distance must be positive when complete")
        if self.deadhead_km is not None and (
            self.all_work_km is None or self.deadhead_km > self.all_work_km
        ):
            raise ValueError("Deadhead is a component of all-work distance")
        if self.full_energy_cost is not None and not self.energy_reference:
            raise ValueError("Provide full-day energy evidence")
        return self


class SharingCommand(Write):
    granted: bool


class Revision(Strict):
    revision: int
    recorded_at: datetime
    command_hash: str


class GoalView(Revision):
    goal: GoalCommand


class WorkdayView(Revision):
    workday: WorkdayCommand


class SharingView(Revision):
    active: bool
    granted: bool
    share_id: str | None
    scope: Literal["budget_summary"]
    shared_fields: list[str]


class Slot(Strict):
    day: date
    required_km: Decimal


class ObligationView(Strict):
    id: str
    kind: Kind
    due: date
    scheduled_due: date
    period_required_amount: Decimal
    amount: Decimal
    reported_paid: Decimal | None
    payment_source: Literal["driver_declared"]
    bank_settlement: Literal["unverified"]
    observed_on: date | None
    payment_reference: str | None
    scheduled_plan_id: str | None
    outstanding: Decimal | None
    earmarked: Decimal
    unfunded: Decimal | None
    base_available: Decimal | None
    downside_available: Decimal | None
    colour: Literal["unknown", "red", "amber", "green"] | None
    reasons: list[str]


class Budget(Strict):
    state: Literal["available", "insufficient_data", "negative_margin", "infeasible"]
    capacity: Literal["sufficient", "insufficient", "unknown", "no_extra_km"]
    remaining_gap: Decimal | None
    required_km: Decimal | None
    daily: list[Slot]
    weekly: list[Slot]
    obligations: list[ObligationView]
    unallocated_km: Decimal | None
    first_shortage: date | None
    reasons: list[str]


class Supervision(Strict):
    mode: str
    source: str | None
    expires_at: datetime | None
    reason_codes: list[str]
    operational_availability: Literal["available", "unavailable"]
    journey_authorized: Literal[False] = False


class SharedForecast(Strict):
    month: date
    currency: Currency
    policy_version: str
    as_of: datetime
    state: str
    capacity: str
    required_km: Decimal | None
    emi_colours: list[str]
    shared_fields: list[str]


class Source(Strict):
    kind: str
    id: str
    revision: int
    recorded_at: datetime


class Calibration(Strict):
    issues_by_date: dict[str, list[str]]
    workday_provenance: list[Provenance]
    start: date
    end: date
    covered_days: int
    worked_days: int
    all_work_km: Decimal
    payout: Decimal
    energy_consumed_cost: Decimal
    other_variable_cost: Decimal
    payout_per_km: Decimal | None
    payout_sources: list[str]
    energy_sources: list[str]
    contribution_per_km: Decimal | None
    reasons: list[str]


class Forecast(Budget):
    month: date
    currency: Currency
    as_of: datetime
    goal_revision: int
    policy_version: str
    input_hash: str
    data_through: datetime
    sources: list[Source]
    calibration: Calibration
    snapshot: Snapshot
    settlements: Settlements | None
    finance_data_through: datetime | None
    achieved_since_close: Decimal | None
    assumptions: Assumptions
    provenance: Provenance
    supervision: Supervision
