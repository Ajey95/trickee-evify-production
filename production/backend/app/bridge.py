"""Temporary CBC finance entrypoint; exported CBC models, never combined ORM on 0018."""
from datetime import datetime, timezone
import re
import os
# The bridge never offers model decisions. Keep build-time model parity checks
# active, while suppressing model initialization in the serving entrypoint.
os.environ["TRICKEE_SERVING_BRIDGE"] = "1"
from app.services.private_logging import install_private_record_factory
install_private_record_factory()

from fastapi import HTTPException
from starlette.responses import JSONResponse

from app.services import evify_adapter, telemetry_ingest, serializers

_validate = evify_adapter.validate_core_inputs


def complete_bridge_frame(payload):
    normalized = _validate(payload)
    # Every old nonnullable model signal must be observed; no legacy normalizer
    # defaults may turn an unknown signal into a stored zero or approval.
    fields = ("soc", "current", "battery_voltage", "speed", "temp_max", "soh", "charge_plug", "ignition_on", "regen_status", "throttle_status", "cycle_count", "cell_imbalance_mv", "wh_throughput")
    quality=normalized.get('input_quality') or {}
    if any(normalized.get(k) is None for k in fields) or quality.get('current_source')!='pack' or quality.get('bms_fault_active') is True:
        raise HTTPException(422, "Complete supported telemetry is required during the migration bridge")
    return {k: v for k, v in normalized.items() if k != "input_quality"}


from app.services.bridge_faults import record_bridge_faults
_single_ingest=telemetry_ingest.ingest_evify_payload
_bulk_ingest=telemetry_ingest.ingest_evify_payloads_bulk

def bridge_single_ingest(db,payload,**kwargs):
    record_bridge_faults(db,[payload])
    return _single_ingest(db,payload,**kwargs)


def bridge_bulk_ingest(db,payloads,**kwargs):
    record_bridge_faults(db,payloads)
    return _bulk_ingest(db,payloads,**kwargs)


telemetry_ingest.ingest_evify_payload=bridge_single_ingest
telemetry_ingest.ingest_evify_payloads_bulk=bridge_bulk_ingest
telemetry_ingest.normalize_evify_payload = complete_bridge_frame
for _name in ("update_inferred_trip", "update_inferred_trips_for_rows", "update_wait_event", "record_soc_rise_charging_event", "maybe_create_charging_alert", "maybe_create_driver_risk_alert"):
    setattr(telemetry_ingest, _name, lambda *args, **kwargs: None)

# Vehicle display remains readable after a nullable integrated observation. The
# bridge offers no range authority even when the old model could compute one.
serializers.compute_range_factors = lambda **kwargs: {"dynamic_range_km": None}


def safe_live_map(db, user, driver_id=None):
    from app.models import Driver, Telemetry
    from app.services.access import assert_driver_access
    if driver_id:
        drivers = [assert_driver_access(db, user, driver_id)]
    else:
        q = db.query(Driver).filter(Driver.deleted_at.is_(None))
        if user.role == "driver":
            q = q.filter(Driver.id == user.driver_id)
        elif user.role == "fleet_operator":
            q = q.filter(Driver.fleet_id == user.fleet_id)
        drivers = q.order_by(Driver.id).limit(500).all()
    points = []
    for driver in drivers:
        row = db.query(Telemetry).filter_by(driver_id=driver.id).order_by(Telemetry.recorded_at.desc()).first()
        if row and row.lat is not None and row.lng is not None:
            points.append({"driver_id": driver.id, "driver_code": driver.driver_code, "vehicle_id": row.vehicle_id, "lat": row.lat, "lng": row.lng, "soc": row.soc, "speed": row.speed, "risk_level": "unknown", "recorded_at": row.recorded_at.isoformat(), "source": "postgres_observation"})
    return {"generated_at": datetime.now(timezone.utc).isoformat(), "vehicle_points": points, "low_soc_zones": [], "frequent_stop_zones": [], "charger_points": [], "mode": "migration_bridge", "can_authorize": False}


from app.main import app  # noqa: E402
from app.routers import ws, intelligence  # noqa: E402
from app.services.ai_engine import ai_engine  # noqa: E402
def _no_inference(*args, **kwargs):
    raise HTTPException(503, "Model decisions are unavailable in the migration bridge")
ai_engine.infer_vehicle = _no_inference
ws.live_map_context = safe_live_map
intelligence.live_map_context = safe_live_map


@app.on_event("startup")
async def verify_bridge():
    from app.services.serving_access import verify_runtime
    verify_runtime({"0018_finance_charging_costs", "0026_programme_statement_clock", "0027_road_authority", "0028_finance_reports"},require_fault_ready=False)
    from app.config import get_settings
    from app.services.auth import start_identity_refresh
    start_identity_refresh(app, get_settings())


@app.on_event("shutdown")
async def stop_bridge_keys():
    from app.services.auth import stop_identity_refresh
    await stop_identity_refresh(app)


_MOBILE = re.compile(r"^/api/v1/mobile/(me|location|trips/(start|end)|charging/(submission|start|end)|waiting/(start|end)|issues)$")


@app.middleware("http")
async def bridge_gate(request, call_next):
    path, method = request.url.path, request.method
    if path == "/health":
        return JSONResponse({"status": "ok", "serving_mode": "migration_bridge", "decision_authority": "withdrawn", "finance_enabled": True})
    allowed = (path.startswith("/api/v1/auth/") or path.startswith("/api/v1/finance/") or path.startswith("/api/v1/admin/finance/") or path.startswith("/api/v1/mobile/finance/") or bool(_MOBILE.fullmatch(path)) or (method == "POST" and path in {"/api/v1/telemetry/evify", "/api/v1/telemetry/evify/bulk"}) or (method == "GET" and path == "/api/v1/intelligence/live-map") or path in {"/docs", "/openapi.json", "/redoc"})
    if not allowed:
        return JSONResponse({"success": False, "data": {"mode": "migration_bridge", "can_authorize": False, "decision_authorized": False, "is_feasible": False}, "message": "Decision unavailable during service update", "error": "migration_bridge_withdrawn"}, status_code=503, headers={"Cache-Control": "no-store"})
    return await call_next(request)
