import logging
from app.services.private_logging import install_private_record_factory
install_private_record_factory()

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.gzip import GZipMiddleware

from app.config import get_settings
from app.routers import admin, alerts, assistant, auth, battery, chargers, drivers, fleet, gps_pilot, intelligence, mobile, notifications, predictions, routes, telemetry, vehicles, ws
from app.services.ai_engine import FEATURE_COLS, SEQ_LEN, ai_engine
from app.services.security import SecurityMiddleware, http_exception_handler, unhandled_exception_handler
from app.services.ws_manager import manager
from app.routers import charging_costs, planning, programmes
from app.routers.finance import router as finance_router, admin_router as finance_admin_router, driver_router as finance_driver_router
from app.routers.finance_economics import router as economics_router, admin_router as economics_admin_router, driver_router as economics_driver_router

from app.services.decision_latency import DecisionLatencyMiddleware
from app.services.database_admission import DatabaseAdmissionMiddleware

settings = get_settings()
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

app = FastAPI(title=settings.app_name, version="1.0.0")

app.add_middleware(SecurityMiddleware)
app.add_middleware(DatabaseAdmissionMiddleware)
# Include database admission queue time in the existing decision deadline.
app.add_middleware(DecisionLatencyMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)
# Compress the final body after deadline/fault middleware can withdraw guidance.
app.add_middleware(GZipMiddleware, minimum_size=1200, compresslevel=3)
app.add_exception_handler(HTTPException, http_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)

app.include_router(auth.router, prefix=settings.api_prefix)
app.include_router(vehicles.router, prefix=settings.api_prefix)
app.include_router(drivers.router, prefix=settings.api_prefix)
app.include_router(intelligence.router, prefix=settings.api_prefix)
app.include_router(telemetry.router, prefix=settings.api_prefix)
from app.routers import soc5
app.include_router(soc5.router, prefix=settings.api_prefix)
app.include_router(soc5.finance_router, prefix=settings.api_prefix)
app.include_router(predictions.router, prefix=settings.api_prefix)
app.include_router(routes.router, prefix=settings.api_prefix)
from app.routers import road
app.include_router(road.router,prefix=settings.api_prefix)
app.include_router(alerts.router, prefix=settings.api_prefix)
app.include_router(admin.router, prefix=settings.api_prefix)
app.include_router(gps_pilot.router, prefix=settings.api_prefix)
app.include_router(notifications.router, prefix=settings.api_prefix)
app.include_router(assistant.router, prefix=settings.api_prefix)
app.include_router(battery.router, prefix=settings.api_prefix)
app.include_router(chargers.router, prefix=settings.api_prefix)
app.include_router(fleet.router, prefix=settings.api_prefix)
app.include_router(mobile.router, prefix=settings.api_prefix)
app.include_router(finance_router, prefix=settings.api_prefix)
app.include_router(finance_admin_router, prefix=settings.api_prefix)
app.include_router(finance_driver_router, prefix=settings.api_prefix)
app.include_router(charging_costs.driver, prefix=settings.api_prefix)
app.include_router(charging_costs.admin, prefix=settings.api_prefix)
app.include_router(charging_costs.finance, prefix=settings.api_prefix)
app.include_router(economics_router, prefix=settings.api_prefix)
app.include_router(economics_admin_router, prefix=settings.api_prefix)
app.include_router(economics_driver_router, prefix=settings.api_prefix)
app.include_router(planning.driver, prefix=settings.api_prefix)
app.include_router(planning.partner, prefix=settings.api_prefix)
for programme_router in (programmes.driver, programmes.partner, programmes.admin):
    app.include_router(programme_router, prefix=settings.api_prefix)
# WebSocket router is registered without the /api/v1 prefix so the
# endpoint lives at  wss://<host>/ws/live-map  (no version segment).
app.include_router(ws.router)


@app.on_event("startup")
async def startup_live_broadcast() -> None:
    import asyncio
    from app.services.serving_access import verify_runtime
    verify_runtime()
    from app.services.road_release import configure_serving
    configure_serving()
    from app.database import engine
    from app.services import road_authority
    if engine.dialect.name == "postgresql" and road_authority.runtime is not None:
        from sqlalchemy import text
        with engine.connect() as connection:
            ready=connection.scalar(text("SELECT coalesce(has_function_privilege(current_user,to_regprocedure('road_current_snapshot(text)'),'EXECUTE'),false)"))
            if not ready:raise RuntimeError("Current road scope capability is unavailable")
    # Materialize the pinned FastAPI lazy route/dependency contexts before traffic.
    app.openapi()
    from app.services.decision_runtime import prepare_memory
    prepare_memory()
    if engine.dialect.name=='postgresql':
        from app.database import warm_database_pool
        await asyncio.wait_for(asyncio.to_thread(warm_database_pool),10)
    if settings.serving_worker_count > 1:
        from app.services.redis_clients import warm_async_pool, warm_sync_pool
        await asyncio.wait_for(warm_async_pool(settings.redis_url, 32), 10)
        await asyncio.wait_for(asyncio.to_thread(warm_sync_pool, settings.redis_url, 16), 10)
    await manager.start_redis_listener(settings.redis_url)
    if settings.serving_worker_count > 1 and not await manager.wait_for_redis_ready():
        raise RuntimeError("Shared serving state is unavailable")
    from app.services.auth import start_identity_refresh
    start_identity_refresh(app, settings)


@app.on_event("shutdown")
async def shutdown_identity_refresh():
    from app.services.auth import stop_identity_refresh
    await stop_identity_refresh(app)
    await manager.drain_vehicle_points()
    await manager.stop_redis_listener()
    from app.services.redis_clients import close_async_clients
    await close_async_clients()


@app.get("/health")
def health():
    return {
        "status": "ok",
        "model": "V4.1",
        "model_ready": ai_engine.ready,
        "model_authorization_configured": settings.supervisor_model_cadence_seconds is not None,
        "seq_len": SEQ_LEN,
        "feature_count": len(FEATURE_COLS),
        "delta_soc_input": False,
        "redis_configured": bool(settings.redis_url),
        "shared_event_transport_ready": manager.redis_ready,
        "serving_workers": settings.serving_worker_count,
        "live_state_redis_enabled": settings.live_state_redis_enabled,
        "version": "1.0.0",
        "finance_enabled": settings.finance_enabled,
        "automatic_bill_collection": "blocked",
    }
