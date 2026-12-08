from datetime import date
from decimal import Decimal


from test_finance_economics import env as env

PREFIX = "/api/v1/mobile/finance/planning"
JUNE = date(2026, 6, 1)


def obligation(key="loan", kind="emi", amount="1000", due="2026-06-04", paid="300"):
    return dict(
        id=key,
        kind=kind,
        amount=amount,
        due=due,
        paid=paid,
        observed_on="2026-06-01" if paid is not None else None,
    )


def goal(asset="asset"):
    return dict(
        asset_id=asset,
        action_id="plan-june-2026-001",
        expected_revision=0,
        month="2026-06-01",
        effective_from="2026-06-01",
        currency="INR",
        snapshot=dict(
            close="2026-06-01",
            cash="500",
            earmarks={"loan": "200"},
            paid_at_close={"loan": "300"},
        ),
        settlements=dict(through="2026-06-01", receivables=[]),
        obligations=[obligation()],
        work_dates=[dict(day="2026-06-03", expected_km=10, maximum_km=50)],
        assumptions=dict(
            buffer="40",
            downside_payout_factor="0.75",
            settlement_lag_days=2,
            purchase_cost_per_km="1",
        ),
    )


def calculate(body, *, day=JUNE, rate="10", income="12"):
    from app.schemas.planning import GoalCommand
    from app.services.planning_budget import budget

    return budget(
        GoalCommand.model_validate(body),
        day,
        Decimal(rate),
        Decimal(income),
        Decimal("1"),
    )


def test_earmark_paid_and_free_cash_are_allocated_once_and_late_deposit_cannot_pay_thursday():
    result = calculate(goal())
    assert result["remaining_gap"] == Decimal("200")
    assert result["required_km"] == Decimal("20")
    emi = result["obligations"][0]
    assert emi["outstanding"] == Decimal("700")
    assert emi["colour"] == "red"
    assert emi["base_available"] == Decimal("480")


def test_shared_cash_zero_gap_negative_margin_and_no_capacity():
    data = goal()
    data["snapshot"].update(
        cash="100", earmarks={}, paid_at_close={"food": 0, "loan": 0}
    )
    data["obligations"] = [
        obligation("food", "essentials", "100", paid="0"),
        obligation(amount="100", paid="0"),
    ]
    assert calculate(data)["remaining_gap"] == Decimal("100")
    assert calculate(data, rate="-1")["state"] == "negative_margin"
    data["work_dates"] = []
    assert calculate(data)["state"] == "infeasible"
    assert calculate(data)["unallocated_km"] == Decimal("10")
    data["snapshot"]["cash"] = "200"
    assert calculate(data, rate="-1")["required_km"] == 0


def test_ambiguous_and_tracked_payment_and_downside_inside_buffer():
    body = goal()
    emi = body["obligations"][0]
    emi.update(paid="400", observed_on="2026-06-02")
    assert (
        calculate(body, day=date(2026, 6, 2))["obligations"][0]["colour"] == "unknown"
    )
    emi["payment_funding"] = "tracked_cash"
    result = calculate(body, day=date(2026, 6, 2))
    assert result["remaining_gap"] == 200
    assert result["obligations"][0]["outstanding"] == 600
    assert result["obligations"][0]["earmarked"] == 100
    emi.update(paid="200")
    assert (
        calculate(body, day=date(2026, 6, 2))["obligations"][0]["colour"] == "unknown"
    )
    body = goal()
    body["assumptions"]["settlement_lag_days"] = 0
    body["snapshot"]["cash"] = "650"
    result = calculate(body)
    assert result["obligations"][0]["colour"] == "amber"


def test_annual_reserve_already_funded_and_unknown_payment():
    data = goal()
    data["obligations"] = [obligation("premium", "annual_insurance", "1200", paid="0")]
    data["snapshot"].update(
        cash="1200", earmarks={"premium": "1200"}, paid_at_close={"premium": "0"}
    )
    assert calculate(data)["remaining_gap"] == 0
    data = goal()
    data["obligations"][0].update(paid=None, observed_on=None)
    assert calculate(data)["obligations"][0]["colour"] == "unknown"


def test_billed_unsettled_income_needs_explicit_date_and_is_never_a_payment():
    data = goal()
    data["work_dates"] = []
    data["settlements"]["receivables"] = [
        dict(id="earned-payout", amount=400, expected_on=None)
    ]
    row = calculate(data)["obligations"][0]
    assert row["colour"] == "unknown" and row["reported_paid"] == 300
    data["settlements"]["receivables"][0]["expected_on"] = "2026-06-04"
    row = calculate(data)["obligations"][0]
    assert row["colour"] == "green" and row["reported_paid"] == 300
    data["settlements"]["receivables"][0]["expected_on"] = "2026-06-05"
    assert calculate(data)["obligations"][0]["colour"] == "red"


def test_required_km_is_distinct_from_expected_driving_and_weeks_reconcile():
    data = goal()
    data["obligations"][0]["due"] = "2026-06-12"
    data["work_dates"] += [dict(day="2026-06-10", expected_km=0, maximum_km=25)]
    data["assumptions"]["settlement_lag_days"] = None
    result = calculate(data)
    assert result["required_km"] == Decimal("20")
    assert result["obligations"][0]["colour"] == "unknown"
    assert [w["day"] for w in result["weekly"]] == [date(2026, 6, 1), date(2026, 6, 8)]
    assert sum(w["required_km"] for w in result["weekly"]) == Decimal("20.00")
    data["assumptions"]["settlement_lag_days"] = 0
    assert calculate(data)["obligations"][0]["colour"] == "red"


def test_snapshot_absorbs_cumulative_payment_correction_only_when_refreshed(env):
    from app.services.planning_access import authorize
    from app.services.planning_commands import save
    from app.services.financial_planner import forecast, instant
    from app.schemas.planning import GoalCommand

    e = env
    sc = authorize(e.db, e.user.id, asset=e.asset.id)
    data = goal(e.asset.id)

    def append():
        return save(e.db, sc, GoalCommand.model_validate(data), "goal")

    append()
    emi = data["obligations"][0]
    emi.update(paid=400, observed_on="2026-06-02", payment_funding="tracked_cash")
    data.update(expected_revision=1, action_id="observed-emi-payment-002")
    append()
    emi.update(paid=300, payment_funding="unknown")
    data.update(expected_revision=2, action_id="corrected-emi-payment-003")
    append()
    result = forecast(e.db, sc, JUNE, "INR", instant(None))
    assert "refresh_cash_snapshot" in result["reasons"]
    data["snapshot"]["close"] = "2026-06-02"
    data["snapshot"]["cash"] = 400
    data.update(expected_revision=3, action_id="closing-cash-refresh-004")
    append()
    assert (
        "refresh_cash_snapshot"
        not in forecast(e.db, sc, JUNE, "INR", instant(None))["reasons"]
    )


def test_scheduled_plan_must_cover_the_installment_date_and_cannot_prove_payment(env):
    from datetime import datetime
    from app.models.finance import FinanceInsurancePlan

    e = env
    e.current[0] = e.user
    plan = FinanceInsurancePlan(
        asset_id=e.asset.id,
        partner_id=e.partner.id,
        loan_monthly=1000,
        currency="INR",
        policy_reference="pilot-policy-june",
        insurer="Driver supplied schedule",
        effective_at=datetime(2026, 6, 5),
        source_reference="Pilot plan fixture",
    )
    e.db.add(plan)
    e.db.commit()
    data = goal(e.asset.id)
    data["obligations"][0].update(
        scheduled_plan_id=plan.id, paid=None, observed_on=None
    )
    data["snapshot"]["paid_at_close"]["loan"] = None
    assert e.client.put(PREFIX + "/goal", json=data).status_code == 422
    # June 4 in Kolkata ends on June 4 at 18:30 UTC.
    plan.effective_at = datetime(2026, 6, 4, 18, 29)
    e.db.commit()
    saved = e.client.put(PREFIX + "/goal", json=data)
    assert saved.status_code == 200, saved.text
    assert saved.json()["data"]["goal"]["obligations"][0]["paid"] is None


def test_owner_write_replay_conflict_and_consent_remap(env):
    e = env
    e.current[0] = e.user
    params = dict(asset_id=e.asset.id, month="2026-06-01")
    body = goal(e.asset.id)

    def put(path, values):
        return e.client.put(PREFIX + path, json=values)

    saved = put("/goal", body)
    assert saved.status_code == 200, saved.text
    assert put("/goal", body).json() == saved.json()
    assert put("/goal", {**body, "action_id": "plan-june-2026-002"}).status_code == 409
    assert e.client.get(PREFIX + "/goal", params=params).json()["data"]["revision"] == 1
    e.outsider.driver_id = e.user.driver_id
    e.db.commit()
    e.current[0] = e.outsider
    assert e.client.get(PREFIX + "/goal", params=params).status_code == 404
    e.current[0] = e.user
    share = dict(
        asset_id=e.asset.id,
        granted=True,
        expected_revision=0,
        action_id="budget-grant-june-001",
    )
    result = put("/sharing", share)
    assert result.status_code == 200, result.text
    handle = result.json()["data"]["share_id"]
    path = f"/api/v1/finance/planning/{handle}/forecast"
    q = dict(partner_id=e.partner.id, month="2026-06-01")
    assert (
        e.client.get(PREFIX + "/sharing", params={"asset_id": e.asset.id}).json()[
            "data"
        ]["active"]
        is True
    )
    e.current[0] = e.admin
    assert e.client.get(path, params={**q, "partner_id": e.other.id}).status_code == 404
    shared = e.client.get(path, params=q)
    assert shared.status_code == 200, shared.text
    assert "obligations" not in shared.json()["data"]
    from app.models import User
    from app.models.finance import FinanceMembership

    viewer = User(
        email="budget-reviewer@example.test",
        full_name="Budget reviewer",
        role="finance_partner",
    )
    e.db.add(viewer)
    e.db.flush()
    membership = FinanceMembership(
        partner_id=e.partner.id, user_id=viewer.id, is_active=True
    )
    e.db.add(membership)
    e.db.commit()
    e.current[0] = viewer
    history = {**q, "as_of": shared.json()["data"]["as_of"]}
    assert e.client.get(path, params=history).status_code == 200
    membership.is_active = False
    e.db.commit()
    assert e.client.get(path, params=history).status_code == 404
    e.current[0] = e.admin
    for driver in (None, e.driver.id):
        e.asset.operational_driver_id = driver
        e.db.commit()
    assert e.client.get(path, params=history).status_code == 404
    e.current[0] = e.user
    assert (
        e.client.get(PREFIX + "/sharing", params={"asset_id": e.asset.id}).json()[
            "data"
        ]["active"]
        is False
    )
    e.asset.operational_driver_id = None
    e.db.commit()
    e.current[0] = e.user
    assert (
        put(
            "/sharing",
            {
                **share,
                "granted": False,
                "expected_revision": 1,
                "action_id": "budget-revoke-june-002",
            },
        ).status_code
        == 200
    )
