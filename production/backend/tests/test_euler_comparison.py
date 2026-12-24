from datetime import date
from types import SimpleNamespace
from app.services.euler_comparison import comparison_catalogue, for_vehicle


def test_company_examples_and_scope(monkeypatch):
    data = comparison_catalogue()
    vehicles = data["vehicles"]
    assert set(vehicles) == {"ckiv000000405","ckiv000003338","ckiv000001968"}
    for key, days in vehicles.items():
        assert days["2026-12-04"]["packets"] == 1439
        asset = SimpleNamespace(external_asset_id=key, mapping={"oem_history":{
            "dataset":"euler.parquet","source_file_hash":data["source_sha256"]}})
        selected = for_vehicle(asset, date(2026,12,4), date(2026,12,4))
        assert list(selected) == ["2026-12-04"]
        assert selected["2026-12-04"]["route_pairs"] == []
        for day in days.values():
            assert all(0 <= s[0] < 29 and (s[2] is None or 0 <= s[2] <= 50) for s in day["slots"])
            assert all(p["previous"]["date"] < p["current"]["date"] for p in day["route_pairs"])
    monkeypatch.setattr("app.services.euler_comparison.recorded_for_asset", lambda *args:{})
    assert for_vehicle(SimpleNamespace(external_asset_id=key,mapping={}),date.min,date.max) is None
