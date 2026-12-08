from datetime import datetime, timedelta
from calendar import monthrange
from decimal import Decimal
from zoneinfo import ZoneInfo

from test_finance_economics import env as env, statement
from test_financial_planning import PREFIX, goal, obligation


def test_all_28_dates_gate_the_forecast_and_immutable_corrections_update_it_once(env):
    e = env
    e.current[0] = e.user
    today = datetime.now(ZoneInfo(e.partner.timezone)).date()
    yesterday = today - timedelta(days=1)
    stamp = datetime.combine(yesterday, datetime.min.time()) + timedelta(hours=8)
    e.trip.started_at, e.trip.ended_at = stamp, stamp + timedelta(minutes=25)
    e.job.completed_at = e.trip.ended_at
    e.db.commit()
    assert (
        statement(
            e,
            dict(
                asset_id=e.asset.id,
                action_id="pilot-documented-payout-001",
                expected_revision=0,
                mode="manual",
                amount="600",
                distance_km="60",
                energy_cost="30",
            ),
        ).status_code
        == 200
    )
    month = today.replace(day=1)
    end = today.replace(day=monthrange(today.year, today.month)[1])
    body = goal(e.asset.id)
    body.update(
        month=str(month),
        effective_from=str(yesterday),
        snapshot=dict(
            close=str(yesterday), cash=0, earmarks={}, paid_at_close={"loan": "0"}
        ),
        settlements=dict(through=str(yesterday), receivables=[]),
        obligations=[obligation(amount="675", paid="0", due=str(end))],
        work_dates=[dict(day=str(today), expected_km=100, maximum_km=120)],
    )
    body["obligations"][0]["observed_on"] = str(yesterday)
    body["assumptions"].update(settlement_lag_days=0, purchase_cost_per_km="1")
    assert e.client.put(PREFIX + "/goal", json=body).status_code == 200
    params = dict(month=str(month), asset_id=e.asset.id)

    def get(**kwargs):
        response = e.client.get(PREFIX + "/forecast", params=params | kwargs)
        assert response.status_code == 200, response.text
        return response.json()["data"]

    def put(day, worked, **overrides):
        return e.client.put(
            PREFIX + "/workday",
            json=dict(
                asset_id=e.asset.id,
                expected_revision=0,
                action_id="coverage-" + str(day),
                day=str(day),
                classification="worked" if worked else "no_work",
                all_work_km=80 if worked else 0,
                all_distance_complete=True,
                earnings_complete=True,
                expenses_complete=True,
                currency="INR",
                full_energy_cost=60 if worked else 0,
                energy_reference="Full shift close",
                evidence_reference="Inclusive odometer record",
            )
            | overrides,
        )

    for n in range(27):
        assert put(yesterday - timedelta(days=n), n == 0).status_code == 200
    incomplete = get()
    assert (
        incomplete["state"] == "insufficient_data" and incomplete["required_km"] is None
    )
    assert put(yesterday - timedelta(days=27), False).status_code == 200
    original = get()
    before = original["as_of"]
    assert original["calibration"]["covered_days"] == 28
    assert Decimal(original["calibration"]["contribution_per_km"]) == Decimal("6.75")
    assert Decimal(original["required_km"]) == 100
    assert original["obligations"][0]["colour"] == "red"
    assert not original["supervision"]["journey_authorized"]
    delta = dict(
        expected_revision=1, action_id="energy-correction-final", full_energy_cost=120
    )
    assert put(yesterday, True, **delta).status_code == 200
    revised = get()
    assert Decimal(revised["calibration"]["contribution_per_km"]) == 6
    assert Decimal(revised["required_km"]) == Decimal("112.50")
    assert revised["input_hash"] != original["input_hash"]
    assert put(yesterday, True, **delta).status_code == 200
    assert get()["input_hash"] == revised["input_hash"]
    historic = get(as_of=before)
    assert historic["input_hash"] == original["input_hash"]
    assert historic["supervision"]["reason_codes"] == ["historical_budget"]
