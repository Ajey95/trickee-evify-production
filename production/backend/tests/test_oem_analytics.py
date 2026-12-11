from datetime import date, datetime
from app.models.finance import FinancePartner, FinanceAsset, FinanceDailyMetric
from app.services.finance_access import FinanceScope
from app.services.oem_analytics import portfolio_history, project_history,VERSION


def test_full_scope_aggregates_unknown_and_filter_fingerprint(db_session):
    db = db_session
    partner = FinancePartner(name="Own")
    db.add(partner); db.flush()
    scope = FinanceScope("admin", partner.id, True)
    assets = [FinanceAsset(partner_id=partner.id, source="history", external_asset_id=f"masked-{i}", mapping={"oem_profile": {"oem": "a" if i < 2 else "b"}, "oem_history": {"projection_version": "oem-v1:test"}}) for i in range(3)]
    db.add_all(assets); db.flush()
    for i, asset in enumerate(assets):
        db.add(FinanceDailyMetric(partner_id=partner.id, asset_id=asset.id, local_date=date(2026, 11, 1), version="oem-v1:test", input_hash="x", payload={"distance_km": 10 if i == 0 else None, "as_of": "2026-11-02T00:00:00Z", "fields": {}, "issues": [], "dataset_version": "test", "sample_count": 3,"calculation_version":VERSION}))
    db.commit()
    all_data = portfolio_history(db, scope, date(2026, 11, 1), date(2026, 11, 2))
    assert all_data["total_assets"] == 3
    assert all_data["distance_km"] == 10
    assert all_data["eligible_assets"] == 1
    assert all_data["oems"][0]["vehicle_count"] == 2
    one = portfolio_history(db, scope, date(2026, 11, 1), date(2026, 11, 2), oem="b")
    assert one["distance_km"] is None
    assert one["scope_fingerprint"] != all_data["scope_fingerprint"]
    early = portfolio_history(db, scope, date(2026, 11, 1), date(2026, 11, 1))
    assert early["distance_km"] is None


def test_project_history_uses_own_clocks_and_generic_quality():
    observations = {
        "odometer_km": [{"at": f"2026-11-01T00:{i*5:02}:00Z", "value": 0, "reason": None} for i in range(4)],
        "speed": [{"at": f"2026-11-01T00:{i*5:02}:00Z", "value": 10, "reason": None} for i in range(4)],
        "soc": [{"at": "2026-11-01T00:00:00Z", "value": 0, "reason": None}],
    }
    days = project_history(observations, "Asia/Kolkata", "2026-11-02T00:00:00Z", "test")
    assert days["2026-11-01"]["distance_km"] is None
    assert days["2026-11-01"]["fields"]["soc"]["observed"] == 1
    assert days["2026-11-01"]["issues"][0]["rule"] == "odometer_stuck_during_movement"
    assert days["2026-11-01"]["fields"]["odometer_km"]["state"] == "suspect"
    assert days["2026-11-01"]["fields"]["odometer_km"]["eligible"]==0


def test_gap_distribution_uses_distinct_original_clocks_and_never_crosses_days():
    signals=[dict(at=stamp,value=10,reason=None) for stamp in ['2026-11-01T00:00:00Z','2026-11-01T00:00:05Z','2026-11-01T00:00:05Z','2026-11-01T00:00:35Z','2026-11-01T00:02:35Z','2026-11-01T00:10:35Z','2026-11-01T00:30:35Z','2026-11-01T02:30:35Z','2026-11-02T00:00:00Z']]
    days=project_history({'speed':signals},'UTC','2026-11-02T00:00:00Z','test')
    cadence=days['2026-11-01']['cadence']['speed']
    assert list(cadence['gap_bins'].values())==[1,1,1,1,1,1]
    assert cadence['interval_count']==6 and cadence['instants']==7
    assert days['2026-11-02']['cadence']['speed']['interval_count']==0
    earlier=project_history({'speed':signals},'UTC','2026-11-01T00:02:35Z','test')['2026-11-01']['cadence']['speed']
    assert earlier['interval_count']==3 and sum(earlier['gap_bins'].values())==3


def test_trace_decimation_never_connects_across_an_unknown_segment():
    from app.services.oem_analytics import bounded_trace
    points=[dict(time=str(i),value=None if i%3==1 else float(i)) for i in range(400)]
    result=bounded_trace(points,48)
    assert len(result)<=48
    for a,b in zip(result,result[1:]):
        if a["value"] is not None and b["value"] is not None:
            assert not any(p["value"] is None for p in points[int(a["time"])+1:int(b["time"])])
