from datetime import date
from types import SimpleNamespace
from hashlib import sha256
import gzip,json
import pytest
from app.services.scorecard_factor import factor
from app.services.activity_metrics import _pace_summary

def test_pace_uses_matching_intervals_excludes_gaps_and_preserves_missing(tmp_path):
    base=dict(start='2026-12-06T10:00:00+05:30',end='2026-12-06T10:01:00+05:30',distance_km=1,status='accepted',timing_confidence='inferred',daily_allocation='same_business_day')
    rows=[base,{**base,'status':'excluded'},{**base,'end':'2026-12-06T12:00:00+05:30'},{**base,'timing_confidence':'unresolved'},{**base,'distance_km':0},{**base,'start':'2026-12-05T23:59:00+05:30','end':'2026-12-06T00:01:00+05:30'}]
    raw=gzip.compress(json.dumps(rows).encode());p=tmp_path/'intervals.json.gz';p.write_bytes(raw)
    result=_pace_summary(str(p),len(raw),0,sha256(raw).hexdigest(),180)
    assert result==dict(km=1,moving_seconds=60,intervals=1)
    with pytest.raises(ValueError):_pace_summary(str(p),len(raw),0,'wrong',180)

def test_factor_is_explainable_variable_and_does_not_write_driver_calibration(monkeypatch):
    from app.services import scorecard_factor
    asset=SimpleNamespace(mapping={'recorded_activity':{}},external_asset_id='v')
    begin=date(2026,12,1);end=date(2026,12,6)
    missing=factor(asset,[],begin,end);assert missing['value'] is None
    days=[dict(date=str(end),trips=[dict(km=10,moving_minutes=30)])]
    a=factor(asset,days,begin,end);days[0]['trips'][0]['moving_minutes']=40;b=factor(asset,days,begin,end)
    assert a['value']==1.1 and b['value']==1.4667 and b==factor(asset,days,begin,end)
    asset.mapping['recorded_activity']={'revision':'source'}
    monkeypatch.setattr(scorecard_factor,'recorded_stationary',lambda *a,**k:dict(pace_summary=[dict(km=10,moving_seconds=1800,intervals=30)]))
    assert factor(asset,[],begin,end)['value']==1.1
    assert asset.mapping=={'recorded_activity':{'revision':'source'}}
