from datetime import timedelta
from decimal import Decimal


def routine(serviced_on, baseline_km, today, observed_km, days, interval_km):
    due_on = serviced_on + timedelta(days=days) if serviced_on else None
    due_km = (
        Decimal(str(baseline_km)) + Decimal(str(interval_km))
        if baseline_km is not None
        else None
    )
    axes = []
    if due_on:
        axes.append((today - due_on).days)
    if (
        due_km is not None
        and observed_km is not None
        and Decimal(str(observed_km)) >= Decimal(str(baseline_km))
    ):
        axes.append(Decimal(str(observed_km)) - due_km)
    state = (
        "overdue"
        if any(x > 0 for x in axes)
        else "due"
        if 0 in axes
        else "current"
        if len(axes) == 2
        else "unknown"
    )
    return dict(
        state=state,
        next_date=due_on.isoformat() if due_on else None,
        next_odometer_km=str(due_km) if due_km is not None else None,
    )
