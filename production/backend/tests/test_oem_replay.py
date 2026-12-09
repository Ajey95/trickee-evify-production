from datetime import datetime,timedelta
import pytest
from fastapi import HTTPException
from app.models import User
from app.models.finance import FinancePartner,FinanceAsset,FinanceIngestBatch,FinanceTelemetryEvent
from app.services.demo_replay import command,replay_view


def test_replay_is_bounded_idempotent_isolated_and_preserves_sources(db_session,monkeypatch):
    from app.config import get_settings
    for key,value in {"FINANCE_ENABLED":"true","OEM_SHOWCASE_ENABLED":"true","ENVIRONMENT":"test"}.items():monkeypatch.setenv(key,value)
    get_settings.cache_clear()
    db=db_session
    user=User(email="controller@demo.invalid",role="trickee_admin",full_name="Controller")
    partner=FinancePartner(name="Demo")
    db.add_all([user,partner]);db.flush()
    db.add(FinanceAsset(partner_id=partner.id,source="history",external_asset_id="masked",mapping={"oem_history":{"start_date":"2026-11-01","end_date":"2026-11-10"}}));db.commit()
    now=datetime(2026,12,9,6)
    first=command(db,user,partner.id,"reset-1","reset",now=now)
    assert first["as_of"]=="2026-11-01" and first["time_grain"]=="reporting-day close"
    command(db,user,partner.id,"play","start",now=now)
    assert replay_view(db,partner.id,now=now+timedelta(seconds=20))["as_of"]=="2026-11-03"
    step=command(db,user,partner.id,"step","step",days=2,now=now+timedelta(seconds=20))
    assert step["as_of"]=="2026-11-05"
    assert command(db,user,partner.id,"step","step",days=2,now=now+timedelta(seconds=30))==step
    with pytest.raises(HTTPException):command(db,user,partner.id,"step","step",days=3,now=now)
    reset=command(db,user,partner.id,"reset-2","reset",now=now+timedelta(seconds=40))
    assert reset["generation"]!=first["generation"] and db.query(FinanceIngestBatch).count()==4
    assert db.query(FinanceTelemetryEvent).count()==0
    exited=command(db,user,partner.id,"exit","exit",now=now+timedelta(seconds=50))
    assert exited["as_of"] is None and "cutoff" not in exited
    stepped=command(db,user,partner.id,"step-after-exit","step",now=now+timedelta(seconds=51))
    assert stepped["as_of"]=="2026-11-02"
    command(db,user,partner.id,"exit-again","exit",now=now+timedelta(seconds=52))
    resumed=command(db,user,partner.id,"resume","start",now=now+timedelta(seconds=60))
    assert resumed["as_of"]=="2026-11-01"
    from types import SimpleNamespace
    monkeypatch.setattr("app.services.demo_replay.get_settings",lambda:SimpleNamespace(environment="production",oem_showcase_enabled=True))
    assert replay_view(db,partner.id) is None
    with pytest.raises(HTTPException):command(db,user,partner.id,"forbidden","reset")
    get_settings.cache_clear()
