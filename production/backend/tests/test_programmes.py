from datetime import date, datetime, timedelta
from decimal import Decimal as D
from types import SimpleNamespace
import pytest
from test_finance_economics import env as env, statement

PREFIX = "/api/v1/mobile/programmes"
START = datetime(2026, 1, 1)


def samples(speeds):
    return [
        SimpleNamespace(
            captured_at=START + timedelta(seconds=i),
            received_at=START + timedelta(seconds=i),
            speed_mps=speed,
            accuracy_m=5,
        )
        for i, speed in enumerate(speeds)
    ]


def test_safety_episodes_and_unobserved_exposure():
    from app.services.driving_safety import assess_speed

    points = samples([15] * 31 + [11, 7, 3] + [3] * 35)
    out = assess_speed(points, START, START + timedelta(seconds=69))
    assert out["state"] == "available" and out["braking_events"] == 1
    assert out["moving_seconds"] == 68 and out["overspeed"] == "unavailable"
    assert (
        assess_speed(points[:12], START, START + timedelta(seconds=69))[
            "events_per_hour"
        ]
        is None
    )
    points[32].source = "unmatched_source"
    assert (
        assess_speed(points, START, START + timedelta(seconds=69))["events_per_hour"]
        is None
    )
    del points[32].source
    points[32].accuracy_m = 120
    assert (
        assess_speed(points, START, START + timedelta(seconds=69))["rejected"][
            "accuracy"
        ]
        == 2
    )


@pytest.mark.parametrize(
    "fuel,energy,boundary",
    [("petrol", "1", "battery"), ("diesel", "1", "wall"), ("petrol", "2", "wall")],
)
def test_comparable_emissions(fuel, energy, boundary):
    from app.services.carbon_accounting import avoided

    result = avoided("17.78", energy, boundary, fuel, "45", "0.9")
    fuel_factor = {"petrol": D("8.887"), "diesel": D("10.18")}[fuel]
    wall = D(energy) / D(".9") if boundary == "battery" else D(energy)
    assert abs(
        D(result["avoided_kg_co2"])
        - (D("17.78") / 45 * fuel_factor / D("3.785411784") - wall * D(".71"))
    ) < D("0.000001")
    assert avoided("5", "-1", boundary, fuel, "45", ".9")["state"] == "unavailable"


def test_service_axes_and_fault():
    from app.services.maintenance import routine

    base = date(2026, 1, 1)
    assert (
        routine(base, 100, base + timedelta(days=90), None, 90, 3000)["state"] == "due"
    )
    assert routine(base, 100, base, 3101, 90, 3000)["state"] == "overdue"
    assert routine(base, None, base, None, 90, 3000)["state"] == "unknown"


def test_reads_never_post_and_budget_share_cannot_read_programmes(env):
    e = env
    e.current[0] = e.user
    q = {"asset_id": e.asset.id, "month": "2026-12-01"}
    response = e.client.get(PREFIX + "/summary", params=q)
    assert response.status_code == 200, response.text
    assert response.json()["data"]["rewards"]["balance"] == 0
    cmd = dict(
        asset_id=e.asset.id,
        action_id="budget-consent",
        expected_revision=0,
        granted=True,
    )
    handle = e.client.put("/api/v1/mobile/finance/planning/sharing", json=cmd).json()[
        "data"
    ]["share_id"]
    e.current[0] = e.admin
    assert (
        e.client.get(
            "/api/v1/finance/programmes/" + handle + "/summary",
            params=dict(partner_id=e.partner.id, month=q["month"]),
        ).status_code
        == 404
    )


def test_worker_corrects_ledger_and_spent_award(env):
    from app.models.entities import MobileLocationPoint
    from app.services.programme_worker import reconcile
    from app.models.programmes import ProgrammePolicy

    e = env
    e.trip.ended_at = e.trip.started_at + timedelta(seconds=70)
    e.db.add(ProgrammePolicy.demo(e.partner.id, e.asset.id, START))
    for i in range(70):
        stamp = e.trip.started_at + timedelta(seconds=i)
        e.db.add(
            MobileLocationPoint(
                user_id=e.user.id,
                driver_id=e.driver.id,
                vehicle_id=e.trip.vehicle_id,
                lat=0,
                lng=0,
                accuracy_m=5,
                speed_mps=8,
                captured_at=stamp,
                received_at=stamp,
            )
        )
    e.db.commit()
    args = dict(
        asset_id=e.asset.id,
        action_id="programme-trip-a",
        expected_revision=0,
        mode="manual",
        amount="100.00",
        distance_km="10",
        energy_kwh="0.1",
    )
    assert statement(e, args).status_code == 200
    assert reconcile(e.db, e.partner.id, 20) == 1
    assert reconcile(e.db, e.partner.id, 20) == 0

    def summary():
        return e.client.get(
            PREFIX + "/summary", params=dict(asset_id=e.asset.id, month="2026-12-01")
        ).json()["data"]

    assert summary()["rewards"]["balance"] == 10
    cmd = dict(asset_id=e.asset.id, action_id="reserve-demo", benefit="pilot_badge")
    res = e.client.post(PREFIX + "/rewards/reserve", json=cmd)
    assert res.status_code == 200, res.text
    assert e.client.post(PREFIX + "/rewards/reserve", json=cmd).json() == res.json()
    reservation = res.json()["data"]["id"]
    release = dict(asset_id=e.asset.id, action_id="release-demo")
    released = e.client.post(
        PREFIX + "/rewards/" + reservation + "/release", json=release
    )
    assert released.status_code == 200 and summary()["rewards"]["balance"] == 10
    assert (
        e.client.post(
            PREFIX + "/rewards/" + reservation + "/release", json=release
        ).json()
        == released.json()
    )
    assert (
        e.client.post(
            PREFIX + "/rewards/" + reservation + "/release",
            json=release | {"action_id": "repeat-release"},
        ).status_code
        == 409
    )
    res = e.client.post(
        PREFIX + "/rewards/reserve", json=cmd | {"action_id": "reserve-again"}
    )
    assert res.status_code == 200
    reservation = res.json()["data"]["id"]
    assert (
        e.client.post(
            PREFIX + "/rewards/" + reservation + "/consume",
            json=dict(asset_id=e.asset.id, action_id="consume-demo"),
        ).status_code
        == 200
    )
    assert summary()["rewards"]["balance"] == 0
    stamp = e.trip.started_at + timedelta(seconds=19)
    e.db.add(
        MobileLocationPoint(
            user_id=e.user.id,
            driver_id=e.driver.id,
            vehicle_id=e.trip.vehicle_id,
            lat=0,
            lng=0,
            accuracy_m=2,
            speed_mps=2,
            captured_at=stamp,
            received_at=stamp,
        )
    )
    e.trip.status = "cancelled"
    e.db.commit()
    assert summary()["pending_trips"] == 1
    assert reconcile(e.db, e.partner.id, 20) == 1
    assert summary()["rewards"]["balance"] == -10
    assert D(summary()["carbon"]["avoided_kg_co2"]) == 0
    assert (
        e.client.post(
            PREFIX + "/rewards/reserve", json=cmd | {"action_id": "new-reserve"}
        ).status_code
        == 409
    )


def test_programme_summary_rejects_unqualified_replay_clocks(env):
    e=env
    e.current[0]=e.user
    params={"asset_id":e.asset.id,"month":"2026-12-01"}
    for cutoff in ("2026-12-01T00:00:00","2099-01-01T00:00:00Z"):
        response=e.client.get(PREFIX+"/summary",params={**params,"as_of":cutoff})
        assert response.status_code==422
    assert e.client.get(PREFIX+"/summary",params={**params,"as_of":"2026-12-01T00:00:00Z"}).status_code==200
