from datetime import datetime, timedelta, timezone
import pytest
from scripts.import_company_history import gps_days, reading


def test_company_history_rejects_unverified_readings():
    assert reading("bajaj", "odometer_km", 12000) == (12, None)
    assert reading("piaggio", "speed", -999999)[0] is None
    assert reading("montra", "odometer_km", 0)[0] is None
    assert reading("euler", "soc", 0) == (0, None)


def test_map_preserves_ist_day_and_skips_ambiguous_stale_and_invalid_fixes():
    pa = pytest.importorskip("pyarrow")
    start = datetime(2026, 11, 1, 18, 30, tzinfo=timezone.utc)
    rows = [dict(_ordinal=i, latitude=lat, longitude=77., recorded_at=start+timedelta(seconds=t+age),
                 location_last_updated_at=start+timedelta(seconds=t))
            for i, (lat,t,age) in enumerate([(12.,0,0),(13.,1,0),(14.,1,0),(15.,2,301),(100.,3,0)])]
    days = gps_days(pa.Table.from_pylist(rows), "euler", start+timedelta(hours=1))
    assert list(days) == ["2026-11-02"]
    assert [p["ordinal"] for p in days["2026-11-02"]] == [0]
