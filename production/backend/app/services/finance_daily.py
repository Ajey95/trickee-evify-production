"""Source-aware operating earnings by company-local work day, owner and currency."""

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo
from app.models import MobileTripSession, MobileChargingSession
from app.models.finance import (
    FinancePartner,
    FinanceEarningsOutbox,
    FinanceRideEarnings,
)
from app.models.finance_economics import (
    FinanceTripStatement,
    FinanceDayCoverage,
)
from app.services.finance_access import assert_finance_asset
from app.services.finance_energy import dec, money
from app.services.finance_economics import statement_dict, expense_dict


from app.services.charging_sessions import open_charging
from app.services.charging_projection import purchase_snapshot, consumption_details


def latest(rows, key):
    result = {}
    for row in rows:
        k = key(row)
        if k not in result or row.revision > result[k].revision:
            result[k] = row
    return result


def daily_summary(db, scope, asset_id, start_date, end_date, driver_id=None):
    asset = assert_finance_asset(db, scope, asset_id)
    partner = db.get(FinancePartner, scope.partner_id)
    tz = ZoneInfo(partner.timezone)
    local_day = lambda at: at.replace(tzinfo=timezone.utc).astimezone(tz).date()
    jobs = (
        db.query(FinanceEarningsOutbox)
        .filter_by(partner_id=scope.partner_id, asset_id=asset.id)
        .all()
    )
    statements = latest(
        db.query(FinanceTripStatement)
        .filter_by(partner_id=scope.partner_id, asset_id=asset.id)
        .all(),
        lambda r: r.job_id,
    )
    bills = latest(
        db.query(FinanceRideEarnings)
        .filter_by(partner_id=scope.partner_id, asset_id=asset.id)
        .all(),
        lambda r: (r.source, r.ride_id),
    )
    coverages = latest(
        db.query(FinanceDayCoverage)
        .filter_by(partner_id=scope.partner_id, asset_id=asset.id)
        .all(),
        lambda r: (r.owner_key, r.local_date, r.currency),
    )
    receipts, expenses = purchase_snapshot(db, scope, asset, driver_id, start_date, end_date)
    charging_sessions = []
    buckets = {}
    trips = []
    counted = set()
    linked_bills = set()
    eligible_trips = {}

    def bucket(owner, day, currency):
        key = (owner, day, currency)
        if key not in buckets:
            buckets[key] = dict(
                owner_key=owner,
                date=day.isoformat(),
                currency=currency,
                asset_id=asset.id,
                asset_label=asset.label or asset.external_asset_id,
                driver_reference=(
                    asset.driver_reference
                    if owner == asset.operational_driver_id and asset.driver_verified
                    else "Asset amounts"
                    if owner == "asset"
                    else "Driver trip"
                ),
                payout=Decimal(0),
                gross=Decimal(0),
                payout_known=True,
                gross_known=True,
                energy_cost=Decimal(0),
                energy_known=True,
                other_expenses=Decimal(0),
                charging_cash_paid=Decimal(0),
                charging_estimated_cost=Decimal(0),
                missing_charging_cost_count=0,
                charging_stop_count=0,
                reported_trip_count=0,
                estimated_trip_count=0,
                documented_trip_count=0,
                unpaid_trip_count=0,
                unresolved_trip_count=0,
                energy_sources=set(),
                efficiency_parts=[],
                expenses=[],
            )
        return buckets[key]

    for job in sorted(jobs, key=lambda r: (r.completed_at, r.id)):
        trip = (
            db.get(MobileTripSession, job.origin_id)
            if job.origin == "mobile_session"
            else None
        )
        owner = trip.driver_id if trip else "asset"
        if driver_id and (owner != driver_id or trip is None or trip.user_id != scope.user_id):
            continue
        statement = statements.get(job.id)
        calculation = statement.result if statement else {}
        bill = bills.get((job.source, job.ride_id)) if job.ride_id else None
        currency = bill.currency if bill else calculation.get("currency", "INR")
        if trip:
            eligible_trips[trip.id] = (trip, currency)
        if bill:
            linked_bills.add((bill.source, bill.ride_id))
        day = local_day(job.completed_at)
        if not start_date <= day <= end_date:
            continue
        b = bucket(owner, day, currency)
        if job.driver_reference:
            b["driver_reference"] = job.driver_reference
        amount = bill.payout if bill else calculation.get("payout")
        gross = bill.gross if bill else calculation.get("gross")
        key = (job.source, job.ride_id) if job.ride_id else ("job", job.id)
        duplicate = key in counted
        counted.add(key)
        if not duplicate:
            for field, value in [("payout", amount), ("gross", gross)]:
                if value is None:
                    b[field + "_known"] = False
                else:
                    b[field] += dec(value)
            if bill:
                b[
                    (
                        "documented_trip_count"
                        if bill.evidence_level in {"documented", "provider_confirmed"}
                        else "reported_trip_count"
                    )
                ] += 1
            elif statement:
                b[
                    (
                        "estimated_trip_count"
                        if statement.command["mode"] == "local_rate"
                        else (
                            "unpaid_trip_count"
                            if statement.command["mode"] == "unpaid"
                            else "reported_trip_count"
                        )
                    )
                ] += 1
            else:
                b["unresolved_trip_count"] += 1
        cost = (
            calculation.get("energy_cost")
            if calculation.get("currency") == currency
            else None
        )
        if cost is None and calculation.get("currency") == currency:
            fallback = consumption_details(
                receipts, trip, currency, calculation.get("energy_kwh"), calculation.get("distance_km")
            )
            if fallback is not None:
                cost, charge_id = float(fallback["cost"]),fallback["session_id"]
                calculation = dict(
                    calculation,
                    energy_cost=cost,
                    energy_cost_source="declared_model_charging_receipt" if fallback["energy_model"] else "charging_receipt_estimate",
                    energy_kwh=fallback["energy_kwh"],
                    energy_model=fallback["energy_model"],
                    charging_session_id=charge_id,
                )
        if cost is None:
            b["energy_known"] = False
        else:
            b["energy_cost"] += dec(cost)
        b["energy_sources"].add(calculation.get("energy_cost_source", "unavailable"))
        b["efficiency_parts"].append(calculation)
        trips.append(
            dict(
                job_id=job.id,
                session_id=job.origin_id if trip else None,
                asset_id=asset.id,
                owner_key=owner,
                completed_at=job.completed_at.isoformat() + "Z",
                local_date=day.isoformat(),
                status=job.status,
                ride_reference=job.ride_id,
                revision=statement.revision if statement else 0,
                bill_revision=bill.revision if bill else 0,
                source_reference=bill.source_reference if bill else None,
                mode=statement.command["mode"] if statement else None,
                command=statement.command if statement else None,
                calculation=calculation or None,
                effective_payout=float(amount) if amount is not None else None,
                effective_income_source=(
                    bill.evidence_level
                    if bill
                    else calculation.get("income_source", "unavailable")
                ),
                effective_currency=currency,
                counted_once=not duplicate,
                can_edit=bool(
                    trip and (not bill or bill.evidence_level == "driver_reported")
                ),
            )
        )

    # Existing standalone documented amounts remain visible without being counted
    # again through their trip outbox linkage. They require explicit day costing.
    if not driver_id:
        for key, bill in bills.items():
            if key in linked_bills:
                continue
            day = local_day(bill.completed_at)
            if not start_date <= day <= end_date:
                continue
            b = bucket("asset", day, bill.currency)
            for field in ("payout", "gross"):
                value = getattr(bill, field)
                if value is None:
                    b[field + "_known"] = False
                else:
                    b[field] += value
            detail=(bill.raw_payload or {}).get('breakdown') or {}
            if detail.get('version')=='dataset-activity-v2' and bill.source=='dealer-demo-v1' and bill.status=='completed':
                total=detail['totals'];stock=detail['battery_ledger']
                b.update(estimated_activity=True,evidence_status='estimated',activity_revision=detail['activity_revision'],battery_ledger=stock,source_period=detail['source_period'],reporting_at=detail['reporting_at'])
                b['energy_cost']+=dec(total['consumed_energy_cost'])
                b['other_expenses']+=dec(total['other_cost'])
                b['charging_estimated_cost']+=dec(total['charging_cash'])
                b['charging_stop_count']+=len(detail['charging'])
                b['estimated_trip_count']+=total['trip_count']
                b['energy_sources'].add('estimated_activity_ledger')
                b['efficiency_parts'].append(dict(distance_km=float(total['km']),energy_kwh=float(stock['net_consumed_kwh']),efficiency={'state':'insufficient_data'}))
                continue
            b["energy_known"] = False
            b[
                (
                    "documented_trip_count"
                    if bill.evidence_level in {"documented", "provider_confirmed"}
                    else "reported_trip_count"
                )
            ] += 1

    receipt_ids = {charge.id for _, charge, _ in receipts}
    for row, charge, view in receipts:
        if start_date <= row.local_date <= end_date:
            charging_sessions.append(view)
            b = bucket(row.driver_id, row.local_date, view["currency"])
            b["charging_stop_count"] += 1
            if view["status"] == "estimated":
                b["charging_estimated_cost"] += dec(view["amount"])
            elif view["status"] in {"pending", "unavailable"}:
                b["missing_charging_cost_count"] += 1
    if eligible_trips:
        for charge in (
            db.query(MobileChargingSession)
            .filter(MobileChargingSession.trip_session_id.in_(eligible_trips), open_charging())
            .all()
        ):
            trip, currency = eligible_trips[charge.trip_session_id]
            day = local_day(charge.started_at)
            if (
                charge.ended_at is None
                and charge.id not in receipt_ids
                and charge.driver_id == trip.driver_id
                and charge.user_id == trip.user_id
                and charge.vehicle_id == trip.vehicle_id
                and trip.ended_at is not None
                and trip.started_at <= charge.started_at <= trip.ended_at
                and start_date <= day <= end_date
            ):
                old_bucket = bucket(trip.driver_id, day, currency)
                old_bucket["charging_stop_count"] += 1
    for expense in expenses:
        if (
            expense.is_void
            or (driver_id and expense.owner_key != driver_id)
            or not start_date <= expense.local_date <= end_date
        ):
            continue
        b = bucket(expense.owner_key, expense.local_date, expense.currency)
        b[
            "charging_cash_paid" if expense.category == "charging" else "other_expenses"
        ] += expense.amount
        b["expenses"].append(expense_dict(expense))
    for (owner, day, currency), coverage in coverages.items():
        if (not driver_id or driver_id == owner) and start_date <= day <= end_date:
            bucket(owner, day, currency)

    daily = []
    for key, b in sorted(
        buckets.items(), key=lambda pair: (pair[0][1], pair[0][2], pair[0][0])
    ):
        coverage = coverages.get(key)
        declaration = coverage.payload if coverage else {}
        override = declaration.get("energy_cost_override")
        if override is not None:
            b["energy_cost"] = dec(override)
            b["energy_known"] = True
            cost_source = (
                "admin_declared_day"
                if declaration.get("declared_by_role") == "trickee_admin"
                or key[0] == "asset"
                else "driver_declared_day"
            )
        else:
            cost_source = ", ".join(sorted(b["energy_sources"])) or "no_recorded_work"
        cash_complete = bool(
            (declaration.get("earnings_complete") or b.get('estimated_activity'))
            and (declaration.get("expenses_complete") or b.get('estimated_activity'))
            and b["payout_known"]
            and not b["unresolved_trip_count"]
        )
        complete = cash_complete and b["energy_known"]
        reasons = []
        if not declaration.get("earnings_complete") and not b.get('estimated_activity'):
            reasons.append("Confirm all paid trips are entered")
        if not declaration.get("expenses_complete") and not b.get('estimated_activity'):
            reasons.append("Confirm all other work expenses are entered")
        if not b["payout_known"]:
            reasons.append("One or more driver payouts are unavailable")
        if not b["energy_known"]:
            reasons.append("Work-energy cost is unavailable")
        if b["unresolved_trip_count"]:
            reasons.append("Classify the remaining trips as paid or unpaid work")
        parts = b.pop("efficiency_parts")
        adequate = bool(
            parts
            and all(
                p.get("efficiency", {}).get("state")
                in {"efficient", "within_benchmark", "needs_improvement"}
                for p in parts
            )
        )
        distance = sum(p.get("distance_km") or 0 for p in parts)
        net_energy = sum(p.get("energy_kwh") or 0 for p in parts)
        expected = sum(
            (p.get("distance_km") or 0)
            * (p.get("efficiency", {}).get("benchmark_wh_per_km") or 0)
            / 1000
            for p in parts
        )
        ratio = net_energy / expected if expected else None
        efficiency = dict(
            state=(
                "efficient"
                if adequate and ratio <= 1.1
                else (
                    "needs_improvement"
                    if adequate and ratio > 1.2
                    else "within_benchmark"
                    if adequate
                    else "insufficient_data"
                )
            ),
            wh_per_km=(
                round(net_energy / distance * 1000, 3)
                if distance
                and all(
                    p.get("energy_kwh") is not None and p.get("distance_km") is not None
                    for p in parts
                )
                else None
            ),
            distance_km=(
                round(distance, 3)
                if parts and all(p.get("distance_km") is not None for p in parts)
                else None
            ),
            net_kwh=(
                round(net_energy, 6)
                if parts and all(p.get("energy_kwh") is not None for p in parts)
                else None
            ),
            regen_kwh=(
                round(sum(p.get("regen_kwh") or 0 for p in parts), 6)
                if parts and all(p.get("regen_kwh") is not None for p in parts)
                else None
            ),
            extra_energy_cost=(
                money(sum(dec(p["efficiency"]["extra_energy_cost"]) for p in parts))
                if adequate
                and all(
                    p["efficiency"].get("extra_energy_cost") is not None for p in parts
                )
                else None
            ),
            reason=(
                "Comparison against configured comparable-work benchmarks; not a safety or insurance score"
                if adequate
                else "Comparable observed energy and distance coverage are incomplete"
            ),
        )
        payout = float(b["payout"]) if b.pop("payout_known") else None
        gross = float(b["gross"]) if b.pop("gross_known") else None
        energy = float(b["energy_cost"]) if b.pop("energy_known") else None
        other = float(b["other_expenses"])
        cash = float(b["charging_cash_paid"])
        estimate = money(b["charging_estimated_cost"])
        purchases = (
            None
            if b["missing_charging_cost_count"]
            else money(b["charging_cash_paid"] + b["charging_estimated_cost"])
        )
        b.pop("energy_sources")
        daily.append(
            {
                **b,
                "recorded_payout": money(b["payout"]),
                "payout": payout,
                "gross": gross,
                "energy_cost": energy,
                "other_expenses": other,
                "charging_cash_paid": cash,
                "charging_estimated_cost": estimate,
                "charging_cost_total": purchases,
                "estimated_cash_after_costs": money(
                    dec(payout) - dec(other) - dec(purchases)
                )
                if cash_complete and purchases is not None
                else None,
                "energy_cost_source": cost_source,
                "net": (
                    money(dec(payout) - dec(energy) - dec(other)) if complete else None
                ),
                "cash_after_recorded_costs": (
                    money(dec(payout) - dec(cash) - dec(other))
                    if cash_complete
                    else None
                ),
                "complete": complete,
                "reasons": reasons,
                "efficiency": efficiency,
                "coverage": declaration,
                "coverage_revision": coverage.revision if coverage else 0,
                "data_tag": "finance",
            }
        )
    grouped = defaultdict(list)
    currencies = defaultdict(list)
    for row in daily:
        grouped[(row["date"], row["currency"])].append(row)
        currencies[row["currency"]].append(row)

    def rollup(rows):
        values = {}
        for field in (
            "gross",
            "payout",
            "energy_cost",
            "other_expenses",
            "charging_cash_paid",
            "net",
            "cash_after_recorded_costs",
            "charging_estimated_cost",
            "charging_cost_total",
            "estimated_cash_after_costs",
        ):
            values[field] = (
                money(sum((dec(r[field]) for r in rows), Decimal(0)))
                if all(r[field] is not None for r in rows)
                else None
            )
        values["recorded_payout"] = money(
            sum((dec(r["recorded_payout"]) for r in rows), Decimal(0))
        )
        values["incomplete_rows"] = sum(not r["complete"] for r in rows)
        for field in (
            "reported_trip_count",
            "estimated_trip_count",
            "documented_trip_count",
            "unpaid_trip_count",
            "unresolved_trip_count",
            "charging_stop_count",
            "missing_charging_cost_count",
        ):
            values[field] = sum(r[field] for r in rows)
        return values

    chart = [
        dict(date=key[0], currency=key[1], **rollup(rows))
        for key, rows in sorted(grouped.items())
    ]
    totals = [
        dict(currency=currency, **rollup(rows))
        for currency, rows in sorted(currencies.items())
    ]
    return dict(
        asset_id=asset.id,
        partner_id=scope.partner_id,
        timezone=partner.timezone,
        start_date=start_date.isoformat(),
        end_date=end_date.isoformat(),
        daily=daily,
        chart_daily=chart,
        totals=totals,
        trips=trips,
        charging_sessions=charging_sessions,
        calculation_version="net-earnings-v1",
        automatic_bill_collection="blocked",
        note="Estimated operating take-home before EMI/insurance. Charging cash and consumed-energy cost are separate; recovered energy is already included once.",
    )
