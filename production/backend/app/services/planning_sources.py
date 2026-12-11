"""Read one bounded, as-known financial evidence snapshot for the actual beneficiary."""

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
import json
from zoneinfo import ZoneInfo
from types import SimpleNamespace
from app.models import FinanceChargingCost
from app.services.charging_projection import consumption_quote
from app.services.finance_charging import receipt_view

from sqlalchemy import text
from app.models import PlanningRevision as R
from app.services.finance_energy import dec
from app.services.planning_commands import scope_rows
from app.services.planning_source_queries import QUERIES, SQLITE_JOB
from app.schemas.planning import WorkdayCommand


@dataclass
class Day:
    km: Decimal = Decimal(0)
    payout: Decimal = Decimal(0)
    energy: Decimal = Decimal(0)
    other: Decimal = Decimal(0)
    purchases: Decimal = Decimal(0)
    cash: Decimal | None = None
    reasons: set = field(default_factory=set)
    payout_sources: set = field(default_factory=set)
    energy_sources: set = field(default_factory=set)
    work: WorkdayCommand | None = None
    trips: list = field(default_factory=list)
    coverage: dict = field(default_factory=dict)
    coverage_at: datetime | None = None
    work_at: datetime | None = None
    cash_unknown: bool = False


def dt(v):
    return datetime.fromisoformat(v) if isinstance(v, str) else v


def day_value(v):
    return date.fromisoformat(v) if isinstance(v, str) else v


def obj(v):
    return json.loads(v, parse_float=Decimal) if isinstance(v, str) else v


def finite(v):
    try:
        value = dec(v)
        return value if value.is_finite() else None
    except (ValueError, ArithmeticError):
        return None


def source(refs, kind, key, revision, at):
    refs[(kind, key)] = dict(
        kind=kind,
        id=key,
        revision=revision,
        recorded_at=dt(at).replace(tzinfo=timezone.utc),
    )


def inputs(db, scope, start, end, currency, at):
    tz = ZoneInfo(scope.timezone)

    def midnight(day):
        return (
            datetime.combine(day, time.min, tz)
            .astimezone(timezone.utc)
            .replace(tzinfo=None)
        )

    params = dict(
        partner=scope.partner_id,
        asset=scope.asset_id,
        driver=scope.driver_id,
        beneficiary=scope.beneficiary_id,
        start=start,
        end=end,
        currency=currency,
        as_of=at,
        lo=midnight(start),
        hi=midnight(end + timedelta(days=1)),
    )
    for name, sql in QUERIES.items():
        params["start"] = start - timedelta(days=7) if name == "receipts" else start
        if db.get_bind().dialect.name == "postgresql":
            query = f"SELECT CAST(v AS text) FROM planner_{name}(:start,:end,:currency,:as_of) v"
            yield name, [obj(row) for row in db.scalars(text(query), params)]
        else:
            bindings = {
                k: (
                    v.isoformat(" ", timespec="microseconds")
                    if isinstance(v, datetime)
                    else v.isoformat()
                    if isinstance(v, date)
                    else v
                )
                for k, v in params.items()
            }
            query = SQLITE_JOB if name == "jobs" else sql
            yield name, db.execute(text(query), bindings).mappings().all()


def pricing_receipts(rows):
    result = []
    for row in rows:
        if not row["ended_at"] or row["status"] not in {"manual", "estimated"}:
            continue
        receipt = FinanceChargingCost(
            **{
                key: row[key]
                for key in (
                    "id",
                    "user_id",
                    "driver_id",
                    "asset_id",
                    "revision",
                    "session_id",
                    "status",
                )
            },
            created_at=dt(row["created_at"]),
            basis=obj(row["basis"]),
            inputs=obj(row["inputs"]),
            payment=obj(row["payment"]),
            local_date=day_value(row["local_date"]),
        )
        try:
            view = receipt_view(receipt)
        except (KeyError, ValueError, TypeError, ArithmeticError):
            # Migrated records without a complete pricing basis do not price consumed energy.
            continue
        charge = SimpleNamespace(
            vehicle_id=row["vehicle_id"],
            trip_session_id=row["trip_session_id"],
            started_at=dt(row["started_at"]),
            ended_at=dt(row["ended_at"]),
        )
        result.append((receipt, charge, view))
    return sorted(result, key=lambda v: (v[1].ended_at, v[0].session_id))


def apply_jobs(rows, days, refs, currency, tz, priced, scope):
    seen = {}

    def local(v):
        return dt(v).replace(tzinfo=timezone.utc).astimezone(tz).date()

    for row in rows:
        work = days.get(local(row["completed_at"]))
        paid_day = days.get(local(row["bday"] or row["completed_at"]))
        first = local(row["started_at"])
        end = dt(row["ended_at"] or row["completed_at"])
        crosses_midnight = first != local(end)
        overlaps = []
        if crosses_midnight:
            # The interval is half open. Work ending at midnight occupies the prior date.
            last_occupied = local(end - timedelta(microseconds=1))
            overlaps = [
                day for when, day in days.items() if first <= when <= last_occupied
            ]
        if work is None and paid_day is None and not overlaps:
            continue
        for day in overlaps:
            day.reasons.add("cross_midnight_trip_unallocated")
        calc = obj(row["result"]) or {}
        source(refs, "job", row["id"], 1, row["created_at"])
        if row["link_id"]:
            source(refs, "ride_link", str(row["link_id"]), 1, row["linked_at"])
        if row["sid"]:
            source(refs, "statement", row["sid"], row["srev"], row["sat"])
        if row["bid"]:
            source(refs, "bill", row["bid"], row["brev"], row["bat"])
        if work:
            if crosses_midnight:
                # A completion-day statement also requires an attributable day cost.
                work.reasons.add("cross_midnight_trip_unallocated")
            if calc.get("energy_cost_source"):
                work.energy_sources.add(calc["energy_cost_source"])
            cost = (
                finite(calc.get("energy_cost"))
                if calc.get("currency") == currency
                else None
            )
            trip = SimpleNamespace(
                id=row["trip_id"],
                user_id=scope.beneficiary_id,
                driver_id=scope.driver_id,
                vehicle_id=row["vehicle_id"],
                started_at=dt(row["started_at"]),
                ended_at=dt(row["ended_at"]),
            )
            if (
                cost is None
                and calc.get("currency") == currency
                and finite(calc.get("energy_kwh")) is not None
            ):
                quote = consumption_quote(priced, trip, currency, calc["energy_kwh"])
                if quote:
                    cost = quote[0]
                    work.energy_sources.add("charging_receipt_estimate")
                    used = next(r for r, _, _ in priced if r.session_id == quote[1])
                    source(refs, "receipts", used.id, used.revision, used.created_at)
            work.trips.append(
                (trip.started_at, trip.ended_at, finite(calc.get("distance_km")), cost)
            )
        if paid_day:
            if row["ambiguous"]:
                paid_day.reasons.add("commercial_ownership_ambiguous")
                continue
            if row["bid"]:
                value = finite(row["payout"]) if row["currency"] == currency else None
            else:
                value = (
                    finite(calc.get("payout"))
                    if calc.get("currency") == currency
                    else None
                )
            commercial_key = (
                (row["source"], row["ride_id"])
                if row["ride_id"]
                else ("job", row["id"])
            )
            if commercial_key in seen:
                if seen[commercial_key] != value:
                    paid_day.reasons.add("commercial_statements_conflict")
                continue
            seen[commercial_key] = value
            paid_day.payout_sources.add(
                row["payout_basis"] or calc.get("income_source") or "unavailable"
            )
            if value is None:
                paid_day.reasons.add("payout_or_currency_unknown")
            else:
                paid_day.payout += value


def complete_day(day):
    work = day.work
    if (
        not work
        or work.classification == "incomplete"
        or not work.all_distance_complete
        or work.all_work_km is None
    ):
        day.reasons.add("all_work_distance_incomplete")
    if not work:
        return
    day.km = work.all_work_km or Decimal(0)

    # Corrections to either attestation must be visible. Resolve competing
    # declarations by recording time and withhold disputed equal-time evidence.
    def attested(field):
        declared = getattr(work, field)
        if field not in day.coverage or day.coverage_at < day.work_at:
            return declared
        if day.coverage_at == day.work_at:
            return declared and bool(day.coverage[field])
        return bool(day.coverage[field])

    if not attested("earnings_complete"):
        day.reasons.add("earnings_coverage_incomplete")
    if not attested("expenses_complete"):
        day.reasons.add("expense_coverage_incomplete")
    distance = Decimal(0)
    energy = Decimal(0)
    components_known = True
    latest_end = None
    for start, end, km, cost in sorted(day.trips, key=lambda x: x[0]):
        if end is None or end <= start or (latest_end and start < latest_end):
            day.reasons.add("trip_time_overlap_or_incomplete")
        if end:
            latest_end = max(latest_end or end, end)
        if km is not None:
            distance += km
        if cost is not None:
            energy += cost
        components_known &= km is not None and cost is not None
    if distance + (work.deadhead_km or 0) > day.km or (
        day.trips and work.classification == "no_work"
    ):
        day.reasons.add("work_distance_contradiction")
    full = work.full_energy_cost
    override = finite(day.coverage.get("energy_cost_override"))
    if full is None or (override is not None and day.coverage_at > day.work_at):
        full = override
    if full is not None:
        day.energy_sources = {"declared_full_day"}
        day.energy = full
    elif (
        components_known
        and day.km == distance
        and (day.trips or work.classification == "no_work")
    ):
        day.energy = energy
    else:
        day.reasons.add("full_work_energy_missing")
    if (
        not day.cash_unknown
        and work.classification != "incomplete"
        and attested("expenses_complete")
        and work.cash_receipts is not None
        and work.additional_cash_out is not None
    ):
        day.cash = (
            work.cash_receipts - work.additional_cash_out - day.purchases - day.other
        )


def read_days(db, scope, start, end, currency, at, *, obligation_payments=None):
    if not 0 <= (end - start).days <= 93:
        raise ValueError("Planning source window must cover 1 to 94 dates")
    days = {start + timedelta(days=i): Day() for i in range((end - start).days + 1)}
    refs = {}
    paid_charges = set()
    linked_totals = {}
    obligation_payments = obligation_payments or {}
    revisions = db.scalars(
        scope_rows(scope, "workday")
        .where(
            R.effective_from.between(start, end),
            R.created_at <= at,
            R.record_key.endswith("/" + currency),
        )
        .order_by(R.revision.desc())
    ).all()
    for rev in revisions:
        d = days[rev.effective_from]
        if d.work is None:
            d.work_at = rev.created_at
            d.work = WorkdayCommand.model_validate(rev.payload)
            source(refs, "workday", rev.id, rev.revision, rev.created_at)
    materialized = dict(inputs(db, scope, start, end, currency, at))
    priced = pricing_receipts(materialized["receipts"])
    for name, rows in materialized.items():
        if name == "jobs":
            apply_jobs(
                rows, days, refs, currency, ZoneInfo(scope.timezone), priced, scope
            )
            continue
        for row in rows:
            day = days.get(day_value(row["local_date"]))
            if day is None:
                continue
            source(
                refs,
                name,
                row["id"] or ("ambiguous-" + str(row["local_date"])),
                row["revision"],
                row["created_at"],
            )
            if name in {"coverage", "expenses"} and not row["clean"]:
                day.reasons.add("legacy_owner_ambiguous")
                day.cash_unknown = True
            elif name == "coverage":
                day.coverage = obj(row["payload"]) or {}
                day.coverage_at = dt(row["created_at"])
            elif name == "expenses" and not row["is_void"]:
                amount = finite(row["amount"])
                if amount is None:
                    day.reasons.add("expense_amount_unknown")
                    day.cash_unknown = True
                elif row["category"] == "charging":
                    day.purchases += amount
                    if row["charging_session_id"]:
                        paid_charges.add((row["charging_session_id"], row["entry_id"]))
                elif (
                    day.work
                    and row["entry_id"] in day.work.excluded_obligation_expenses
                ):
                    key = day.work.excluded_obligation_expenses[row["entry_id"]]
                    paid = obligation_payments.get(key)
                    linked_totals[key] = linked_totals.get(key, 0) + amount
                    if (
                        row["category"] != "other"
                        or paid is None
                        or linked_totals[key] > paid
                    ):
                        day.reasons.add("obligation_expense_link_unverified")
                        day.cash_unknown = True
                else:
                    if row["category"] == "other" and (
                        not day.work or not day.work.other_expenses_reviewed
                    ):
                        day.reasons.add("reconcile_other_expenses_with_obligations")
                        day.cash_unknown = True
                    day.other += amount
            elif name == "receipts":
                if row["status"] == "ambiguous":
                    day.reasons.add("receipt_ownership_ambiguous")
                    day.cash_unknown = True
                elif row["status"] == "manual":
                    payment = obj(row["payment"]) or {}
                    if (row["session_id"], payment.get("entry_id")) not in paid_charges:
                        day.cash_unknown = True
                elif row["status"] != "excluded":
                    day.cash_unknown = True
    for day in days.values():
        complete_day(day)
    return days, list(refs.values())
