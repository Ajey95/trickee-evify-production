from datetime import datetime, timezone

from app.services.oem_import import HistoryArchive, normalize_snapshot, read_index_claims


def test_independent_signal_time_units_and_empty_are_preserved(tmp_path):
    row = {"ckvid": "masked", "recorded_at": "2026-11-01T01:00:00Z",
           "ingested_at": "2026-11-01T01:01:00Z",
           "HMI_ICL_ODO_Act_m_signal": 12500,
           "HMI_ICL_ODO_Act_m_timestamp": "2026-11-01T00:00:00Z",
           "ESS_BMS_Soc_Est_perc_signal": 0,
           "ESS_BMS_Soc_Est_perc_timestamp": "2026-11-01T00:30:00Z"}
    signals = normalize_snapshot("bajaj", row)
    assert signals["odometer_km"]["value"] == 12.5
    assert signals["odometer_km"]["at"] == "2026-11-01T00:00:00.000000000+00:00"
    assert signals["odometer_km"]["raw_value"] == 12500
    assert signals["soc"]["value"] == 0
    assert "current" not in signals


def test_identity_conflicts_retries_and_future_updates(tmp_path):
    archive = HistoryArchive(tmp_path / "history.sqlite", "tenant", "dataset-v1")
    row = {"ckvid": "masked", "recorded_at": "2026-11-01T00:00:00Z",
           "vehicle_last_updated_at": "2026-11-01T00:00:00Z", "battery_soc": 50,
           "ingested_at": "2026-11-01T00:01:00Z"}
    first = archive.add("euler", "a" * 64, 0, row)
    assert first == "accepted"
    assert archive.add("euler", "a" * 64, 0, row) == "duplicate_delivery"
    assert archive.add("euler", "a" * 64, 1, dict(row, ingested_at="2026-11-01T00:02:00Z")) == "redelivery"
    archive.add("euler", "a" * 64, 2, dict(row, battery_soc=60))
    result = archive.observations("masked", "2026-11-01T00:00:00Z")
    assert result["soc"][0]["value"] is None
    assert result["soc"][0]["reason"] == "conflicting_same_signal_time"
    future = dict(row, vehicle_last_updated_at="2026-11-02T00:00:00Z", battery_soc=80)
    archive.add("euler", "a" * 64, 3, future)
    assert len(archive.observations("masked", "2026-11-01T23:59:59Z")["soc"]) == 1
    assert len(archive.observations("masked", "2026-11-02T00:00:00Z")["soc"]) == 2
    assert archive.receipt()["raw_rows"] == 4
    assert archive.receipt()["duplicate_snapshots"] == 1
    archive.close()


def test_invalid_clock_no_fabricated_measurement_and_tenant_binding(tmp_path):
    import pytest
    path = tmp_path / "history.sqlite"
    with HistoryArchive(path, "tenant", "v1") as archive:
        archive.add("montra", "b" * 64, 0, {"ckvid": "masked", "recorded_at": None, "soc": 0})
        assert archive.observations("masked", "2026-12-01T00:00:00Z") == {}
        assert archive.receipt()["invalid_clock_rows"] == 1
    with pytest.raises(ValueError, match="identity"):
        HistoryArchive(path, "other-tenant", "v1")


def test_unknown_signed_energy_is_retained_but_not_qualified():
    signals = normalize_snapshot("mahindra", {"ckvid": "x", "recorded_at": "2026-11-01T00:00:00Z", "kwh": -2})
    assert signals["energy_kwh"]["raw_value"] == -2
    assert signals["energy_kwh"]["value"] is None
    assert signals["energy_kwh"]["reason"] == "unknown_semantics"


def test_mapping_correction_requires_new_archive_version(tmp_path,monkeypatch):
    import pytest
    from app.services.oem_import import ADAPTERS
    path=tmp_path/'original.sqlite'
    with HistoryArchive(path,'tenant','v1'):pass
    monkeypatch.setitem(ADAPTERS['bajaj'],'odometer_km',('different_source',None,'km',1,True))
    with pytest.raises(ValueError,match='Mapping contract changed'):HistoryArchive(path,'tenant','v1')
    with HistoryArchive(tmp_path/'corrected.sqlite','tenant','v2'):pass


def test_packet_order_and_reconciliation_do_not_change_earlier_signal_evidence(tmp_path):
    row={"ckvid":"masked","recorded_at":"2026-11-01T00:00:00Z","vehicle_last_updated_at":"2026-11-01T00:00:00Z","battery_soc":50,"ingested_at":"2026-11-01T00:01:00Z"}
    later=dict(row,recorded_at="2026-11-02T00:00:00Z",ingested_at="2026-11-02T00:01:00Z")
    results=[]
    for order in [(row,later),(later,row)]:
        with HistoryArchive(tmp_path/f'{len(results)}.sqlite',"tenant","data") as archive:
            for i,value in enumerate(order):archive.add("euler","a"*64,i,value)
            results.append(archive.observations("masked","2026-11-01T23:59:59Z",knowledge_cutoff="2026-11-01T23:59:59Z")["soc"])
            assert len(list(archive.versions("masked","2026-11-01T23:59:59Z")))>0
            assert archive.receipt()["raw_rows"]==2
    assert [r[0]["value"] for r in results]==[50,50]


def test_order_qualification_rejects_unsorted_or_missing_packet_clocks():
    from collections import Counter
    from scripts.qualify_oem_order import verify_packets
    import pytest
    rows=[{"ckvid":"a","recorded_at":"2026-11-01T00:00:00Z"},{"ckvid":"a","recorded_at":"2026-11-02T00:00:00Z"}]
    counts=Counter();verify_packets(rows,{},counts);assert counts=={"a":2}
    with pytest.raises(ValueError):verify_packets(list(reversed(rows)),{},Counter())
    with pytest.raises(ValueError):verify_packets([dict(ckvid="a",recorded_at=None)],{},Counter())
