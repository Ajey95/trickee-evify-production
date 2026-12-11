"""Dated cash and operating budgets. Forecasts use Decimal throughout."""

from calendar import monthrange
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

ZERO = Decimal(0)
CENT = Decimal(".01")
ORDER = {"essentials": 0, "emi": 1, "fixed": 2, "annual_insurance": 2, "savings": 3}


def display(value):
    return None if value is None else value.quantize(CENT, rounding=ROUND_HALF_UP)


def schedule_amount(item, month_end):
    if item.kind != "annual_insurance" or item.due <= month_end:
        return item.amount
    months_left = (
        (item.due.year - month_end.year) * 12 + item.due.month - month_end.month
    )
    # Pay the rounding remainder in the due month. Prior funded reserves are carried in cash.
    return display(item.amount / 12) * (12 - months_left)


def balance_rows(goal, month_end):
    rows = []
    cash = goal.snapshot.cash
    ambiguity = []
    for item in sorted(
        goal.obligations, key=lambda x: (min(x.due, month_end), ORDER[x.kind], x.id)
    ):
        reserve = goal.snapshot.earmarks.get(item.id, ZERO)
        baseline = goal.snapshot.paid_at_close[item.id]
        if item.paid is None:
            ambiguity.append("payment_unentered")
        elif baseline != item.paid:
            if (
                baseline is None
                or item.paid < baseline
                or item.payment_funding != "tracked_cash"
                or item.observed_on <= goal.snapshot.close
            ):
                ambiguity.append("refresh_cash_snapshot")
            else:
                increment = item.paid - baseline
                cash -= increment
                reserve = max(ZERO, reserve - increment)
        principal = (
            None
            if item.paid is None
            else max(ZERO, schedule_amount(item, month_end) - item.paid)
        )
        rows.append(
            dict(
                id=item.id,
                kind=item.kind,
                due=min(item.due, month_end),
                amount=item.amount,
                scheduled_due=item.due,
                period_required_amount=schedule_amount(item, month_end),
                reported_paid=item.paid,
                payment_source="driver_declared",
                bank_settlement="unverified",
                observed_on=item.observed_on,
                payment_reference=item.payment_reference,
                scheduled_plan_id=item.scheduled_plan_id,
                outstanding=principal,
                earmarked=reserve,
                unfunded=None,
                base_available=None,
                downside_available=None,
                colour="unknown" if item.kind == "emi" else None,
                reasons=[],
            )
        )
    free = cash - sum(r["earmarked"] for r in rows)
    if free < ZERO:
        ambiguity.append("refresh_cash_snapshot")
    return rows, free, ambiguity


def scenarios(goal, available_dates, income, other, today):
    flows = defaultdict(lambda: [ZERO, ZERO])
    unknown = []
    policy = goal.assumptions
    # This declaration is the remaining receivable balance after all observed cash
    # through the prior close. An old schedule could already have been deposited.
    cutoff = max(goal.snapshot.close, today - timedelta(days=1))
    if goal.settlements is None or goal.settlements.through < cutoff:
        unknown.append((today, "projected_settlement_unknown"))
    else:
        for receipt in goal.settlements.receivables:
            if receipt.expected_on is None:
                unknown.append((today, "projected_settlement_unknown"))
            else:
                flows[receipt.expected_on][0] += receipt.amount
                flows[receipt.expected_on][1] += (
                    receipt.amount * policy.downside_payout_factor
                )
    for slot in available_dates:
        if slot.expected_km == 0:
            continue
        if policy.purchase_cost_per_km is None or other is None:
            unknown.append((slot.day, "cash_work_cost_unknown"))
        else:
            cost = slot.expected_km * (policy.purchase_cost_per_km + other)
            for index in (0, 1):
                flows[slot.day][index] -= cost
        if policy.settlement_lag_days is None or income is None:
            unknown.append((slot.day, "projected_settlement_unknown"))
        else:
            receipt = slot.day + timedelta(days=policy.settlement_lag_days)
            payout = slot.expected_km * income
            flows[receipt][0] += payout
            flows[receipt][1] += min(payout, payout * policy.downside_payout_factor)
    return flows, unknown


def affordability(
    rows, goal, slots, free, actual_cash_change, income, other, ambiguity, today
):
    flows, unknown = scenarios(goal, slots, income, other, today)
    balance = [free + (actual_cash_change or ZERO)] * 2
    events = iter(sorted(flows.items()))
    event = next(events, None)
    reasons = list(ambiguity)
    if actual_cash_change is None:
        reasons.append("post_snapshot_cash_incomplete")
    for row in rows:
        due, principal = row["due"], row["outstanding"]
        while event and event[0] <= due:
            for i in (0, 1):
                balance[i] += event[1][i]
            event = next(events, None)
        if principal is None:
            reasons.append("earlier_obligation_payment_unknown")
        if row["kind"] == "emi":
            local_reasons = set(reasons)
            pending = {reason for day, reason in unknown if day <= due}
            if due < today:
                local_reasons.add("historical_deadline_no_settlement_proof")
            # Missing receipt timing cannot impair coverage already met without that income.
            if (
                min(balance) + row["earmarked"]
                < (principal or ZERO) + goal.assumptions.buffer
            ):
                local_reasons |= pending
            local_reasons |= pending - {"projected_settlement_unknown"}
            if local_reasons:
                row["reasons"] = sorted(local_reasons)
            else:
                base, downside = (b + row["earmarked"] for b in balance)
                threshold = principal + goal.assumptions.buffer
                if base < principal:
                    colour, reason = "red", "base_shortfall"
                elif min(base, downside) < threshold:
                    colour, reason = "amber", "downside_or_buffer_shortfall"
                else:
                    colour, reason = "green", "scenarios_cover_configured_buffer"
                row.update(
                    colour=colour,
                    reasons=[reason],
                    base_available=display(base),
                    downside_available=display(downside),
                )
        if principal is not None:
            # Excess earmarks remain reserved and cannot finance a different obligation.
            for i in (0, 1):
                balance[i] -= max(ZERO, principal - row["earmarked"])


def allocate_km(rows, slots, rate):
    assigned = {slot.day: ZERO for slot in slots}
    capacity = "sufficient"
    for row in rows:
        need = row["unfunded"] / rate
        if not need:
            continue
        eligible = [s for s in slots if s.day <= row["due"]]
        if not eligible:
            capacity = "insufficient"
            continue
        unknown = any(s.maximum_km is None for s in eligible)
        weights = [
            need if s.maximum_km is None else max(ZERO, s.maximum_km - assigned[s.day])
            for s in eligible
        ]
        total = sum(weights)
        if total < need:
            capacity = "insufficient"
        elif unknown and capacity != "insufficient":
            capacity = "unknown"
        take = min(need, total)
        if total:
            left = take
            for i, slot in enumerate(eligible):
                part = left if i == len(eligible) - 1 else take * weights[i] / total
                assigned[slot.day] += part
                left -= part
    # Round cumulative distance so daily and week buckets exactly reconcile.
    weekly = defaultdict(lambda: ZERO)
    cumulative = rounded = ZERO
    daily = []
    for day, distance in assigned.items():
        cumulative += distance
        delta = display(cumulative) - rounded
        rounded += delta
        daily.append(dict(day=day, required_km=delta))
        weekly[day - timedelta(days=day.weekday())] += delta
    return (
        capacity,
        daily,
        [dict(day=day, required_km=km) for day, km in weekly.items()],
    )


def budget(
    goal,
    today,
    rate,
    income,
    other,
    *,
    achieved=ZERO,
    cash_change=ZERO,
    refresh_required=False,
):
    last = goal.month.replace(day=monthrange(goal.month.year, goal.month.month)[1])
    rows, free, ambiguity = balance_rows(goal, last)
    if refresh_required:
        ambiguity.append("refresh_cash_snapshot")
    slots = sorted(
        (s for s in goal.work_dates if s.day >= today and s.day > goal.snapshot.close),
        key=lambda s: s.day,
    )
    affordability(rows, goal, slots, free, cash_change, income, other, ambiguity, today)
    available = free + (achieved or ZERO)
    known = not ambiguity and achieved is not None
    if achieved is None:
        ambiguity.append("post_snapshot_contribution_incomplete")
    gap, shortage = ZERO, None
    for row in rows:
        if known and row["outstanding"] is not None:
            due = max(ZERO, row["outstanding"] - row["earmarked"])
            assigned = min(due, max(ZERO, available))
            available -= assigned
            row["unfunded"] = due - assigned
            gap += row["unfunded"]
            if row["unfunded"] and shortage is None:
                shortage = row["due"]
    # A realized work loss increases the amount required to restore the cash pool.
    if known and available < 0 and rows:
        rows[0]["unfunded"] -= available
        gap -= available
    state, cap, km = "insufficient_data", "unknown", None
    daily, weekly = [], []
    if known and not gap:
        state, cap, km = "available", "no_extra_km", ZERO
    elif known and not slots and rate is None:
        state, cap = "infeasible", "insufficient"
    elif known and rate is not None:
        if rate <= 0:
            state = "negative_margin"
        else:
            km = display(gap / rate)
            cap, daily, weekly = allocate_km(rows, slots, rate)
            state = "infeasible" if cap == "insufficient" else "available"
    return dict(
        state=state,
        capacity=cap,
        required_km=km,
        remaining_gap=display(gap) if known else None,
        unallocated_km=None
        if km is None
        else km - sum((r["required_km"] for r in daily), ZERO),
        first_shortage=shortage,
        daily=daily,
        weekly=weekly,
        obligations=rows,
        reasons=sorted(set(ambiguity)),
    )
