from datetime import date,datetime
from app.services.oem_projection import snapshots
from app.services.oem_analytics import portfolio_history,VERSION
from app.services.finance_access import FinanceScope
from app.models.finance import FinancePartner,FinanceAsset,FinanceDailyMetric


def signal(key,time,value,available=None):
    return dict(observation_key=key,field="odometer_km",at=time,value=value,raw_value=value,reason=None,available_at=available or time,unit="km",source_reference=key)


def test_later_endpoint_revises_previous_day_without_lookahead_or_lost_midnight_distance(db_session):
    versions=[signal("a","2026-11-01T18:29:00Z",10),signal("b","2026-11-01T18:31:00Z",12,"2026-11-01T18:32:00Z")]
    revisions=list(snapshots(versions,date(2026,11,1),date(2026,11,2),"Asia/Kolkata","data"))
    prior=[p for day,cutoff,h,p in revisions if day==date(2026,11,1)]
    assert len(prior)==2 and prior[0]["distance_km"] is None and prior[1]["distance_km"]==1
    db=db_session;partner=FinancePartner(name="Own")
    db.add(partner);db.flush()
    prefix="oem-v1:test"
    asset=FinanceAsset(partner_id=partner.id,source="history",external_asset_id="masked",mapping={"oem_history":{"projection_version":prefix,"as_of":"2026-11-02T18:30:00Z"}})
    db.add(asset);db.flush()
    for day,cutoff,h,payload in revisions:
        db.add(FinanceDailyMetric(partner_id=partner.id,asset_id=asset.id,local_date=day,version=prefix+":"+cutoff.strftime("%Y%m%d"),input_hash=h,payload=payload))
    db.commit();scope=FinanceScope("admin",partner.id,True)
    now=portfolio_history(db,scope,date(2026,11,1),date(2026,11,2))
    assert now["distance_km"]==2
    earlier=portfolio_history(db,scope,date(2026,11,1),date(2026,11,2),as_of="2026-11-01T18:30:00Z")
    assert earlier["distance_km"] is None


def test_conflicting_later_value_preserves_the_earlier_signal_interpretation():
    versions=[signal("a","2026-11-01T12:00:00Z",10),signal("a","2026-11-01T12:00:00Z",20,"2026-11-02T12:00:00Z")]
    output=list(snapshots(versions,date(2026,11,1),date(2026,11,2),"Asia/Kolkata","data"))
    first=[p for day,c,h,p in output if day==date(2026,11,1)]
    assert first[0]["fields"]["odometer_km"]["observed"]==1
    assert first[-1]["fields"]["odometer_km"]["observed"]==0
    assert first[-1]["fields"]["odometer_km"]["state"]=="suspect"


def test_eligible_cumulative_trace_keeps_unsupported_intervals_as_gaps():
    from app.services.oem_analytics import project_history
    values=[signal(str(i),time,value) for i,(time,value) in enumerate([("2026-11-01T01:00:00Z",10),("2026-11-01T01:01:00Z",11),("2026-11-01T02:00:00Z",15),("2026-11-01T02:01:00Z",16)])]
    data=project_history({"odometer_km":values},"Asia/Kolkata","2026-11-02T00:00:00Z","test")["2026-11-01"]
    assert data["distance_km"]==2
    points=data["series"]["eligible_distance_km"]
    assert points[-1]["value"]==2 and any(p["value"] is None for p in points)
    assert data["cadence"]["odometer_km"]["gaps_over_10min"]==1


def test_unconfirmed_source_units_remain_present_but_cannot_contribute_distance():
    values=[signal("a","2026-11-01T00:00:00Z",10),signal("b","2026-11-01T00:01:00Z",11)]
    result=list(snapshots(values,date(2026,11,1),date(2026,11,1),"Asia/Kolkata","test",withheld_fields={"odometer_km":"unit_unconfirmed"}))[0][3]
    assert result["distance_km"] is None
    assert result["fields"]["odometer_km"]["present"]==2
    assert result["fields"]["odometer_km"]["eligible"]==0
    assert result["fields"]["odometer_km"]["state"]=="unknown_semantics"
