"""Owner-requested assessment using only attribution-qualified materialized speed exposure."""

from datetime import timezone
from sqlalchemy import text
from app.models.programmes import ProgrammeTrip
from app.services.programme_views import owned, month_end
from app.services.finance_ingest import digest
from app.services.insurer_rules import supported, normalized, quote
from app.services.driving_score import driving_score

PLAN_SQL = """SELECT p.id,p.rules,p.premium,p.currency,p.source_reference,a.driver_verified FROM finance_insurance_plans p
    JOIN finance_assets a ON a.id=p.asset_id AND a.partner_id=p.partner_id WHERE p.partner_id=:partner AND p.asset_id=:asset
    AND p.effective_at<=:at ORDER BY p.effective_at DESC,p.id DESC LIMIT 1"""


def assess_driver(db, sc, month, now):
    import json
    from datetime import datetime, time, timedelta
    from zoneinfo import ZoneInfo

    zone = ZoneInfo(sc.timezone)
    last = month_end(month)
    lo = (
        datetime.combine(month, time.min, zone)
        .astimezone(timezone.utc)
        .replace(tzinfo=None)
    )
    hi = (
        datetime.combine(last + timedelta(days=1), time.min, zone)
        .astimezone(timezone.utc)
        .replace(tzinfo=None)
    )
    params = dict(asset=sc.asset_id, partner=sc.partner_id, at=now)
    if db.get_bind().dialect.name == "postgresql":
        plan = db.scalar(text("SELECT programme_driver_plan(:at)"), params)
    else:
        plan = db.execute(text(PLAN_SQL), params).mappings().first()
    rules = plan["rules"] if plan else None
    if isinstance(rules, str):
        rules = json.loads(rules)
    result = dict(
        state="insufficient_data",
        purpose="driving_behaviour",
        proposed_premium=None,
        driving_score=None,
        policy_id=plan["id"] if plan else None,
        approved=False,
        beneficiary_id=sc.beneficiary_id,
        month=str(month),
        rule_version=None,
        evidence_digest=None,
        exposure_seconds=0,
        eligible_pairs=0,
        distinct_days=0,
        source_reference=plan["source_reference"] if plan else None,
    )
    if (
        not rules
        or not supported(rules, "driving_behaviour")
        or not sc.active_assignment
        or not plan["driver_verified"]
    ):
        return result
    rules = normalized(rules)
    pairs = seconds = events = braking = acceleration = trips = considered = 0
    days = set()
    hashes = []
    for row in db.scalars(
        owned(ProgrammeTrip, sc).where(
            ProgrammeTrip.ended_at >= lo, ProgrammeTrip.ended_at < hi
        )
    ):
        if row.pending:
            return result
        p = row.snapshot or {}
        s = p.get("safety", {})
        if not p.get("counted"):
            continue
        considered += 1
        if s.get("state") != "available":
            continue
        trips += 1
        days.add(p["day"])
        pairs += s["pairs"]
        seconds += s["moving_seconds"]
        events += s["braking_events"] + s["acceleration_events"]
        braking += s["braking_events"]
        acceleration += s["acceleration_events"]
        hashes.append(row.digest)
    result.update(
        rule_version=rules["version"],
        provenance=rules.get("provenance", "supplied"),
        exposure_seconds=seconds,
        eligible_pairs=pairs,
        distinct_days=len(days),
        evidence_digest=digest(sorted(hashes)),
        currency=plan["currency"],
        driving_score=driving_score(braking,acceleration,seconds,trips,qualified=bool(trips and trips*5>=4*considered),provenance='qualified_programme_trips'),
    )
    if (
        pairs < rules["min_samples"]
        or len(days) < rules["min_days"]
        or seconds < rules["min_moving_seconds"]
    ):
        return result
    rate = events * 3600 / seconds
    result.update(state="review_required", harsh_events_per_moving_hour=rate)
    for c in rules["conditions"]:
        if rate >= c["threshold"] if c["op"] == "gte" else rate <= c["threshold"]:
            result.update(state=c["outcome"], reason=c["reason"])
            if plan["premium"] is not None and c.get("premium_multiplier") is not None:
                result["proposed_premium"] = str(
                    quote(plan["premium"], c["premium_multiplier"])
                )
            break
    return result
