from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Request, Response, Query, HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from fastapi.exceptions import RequestValidationError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import User
from app.schemas.api import ok
from app.services.ai_features import fleet_summary
from app.services.auth import require_roles
from app.services.rate_limit import check_rate_limit

router = APIRouter(prefix="/fleet", tags=["fleet"])

from app.services.fleet_week_plan import WeekTerms, TZ
from app.services import fleet_week_data
from datetime import timezone
from app.services.day_soc_forecast import DayForecastInput
from app.services.journey_forecast import JourneyInput


@router.get('/planning/journey/context')
def journey_context(vehicle_id: str,start: date,end: date,response: Response,db: Session=Depends(get_db),user: User=Depends(require_roles('fleet_operator','trickee_admin'))):
    from app.services.journey_forecast import context
    response.headers['Cache-Control']='no-store'
    try:return ok(context(db,user,vehicle_id,start,end))
    except ValueError as error:raise HTTPException(422,str(error)) from error


def journey_query(request: Request):
    # FastAPI 0.110 in the retained production image predates query-model support.
    # Validate with the canonical model while keeping its fields in OpenAPI.
    try:return JourneyInput.model_validate(dict(request.query_params))
    except ValidationError as error:
        raise RequestValidationError([{**e,'loc':('query',*e['loc'])} for e in error.errors()]) from error


_journey_schema=JourneyInput.model_json_schema()
_journey_parameters=[dict(name=name,**{'in':'query'},required=name in _journey_schema.get('required',[]),schema=value) for name,value in _journey_schema['properties'].items()]


@router.get('/planning/journey/preview',openapi_extra={'parameters':_journey_parameters})
async def journey_preview(request: Request,response: Response,payload: JourneyInput=Depends(journey_query),db: Session=Depends(get_db),user: User=Depends(require_roles('fleet_operator','trickee_admin'))):
    from app.services.journey_forecast import preview
    from starlette.concurrency import run_in_threadpool
    response.headers['Cache-Control']='no-store'
    await check_rate_limit(request=request,namespace='journey-preview',limit=60,window_seconds=3600,subject='user:'+user.id)
    try:return ok(await run_in_threadpool(preview,db,user,payload))
    except ValueError as error:raise HTTPException(422,str(error)) from error


@router.get('/planning/day/preview')
def day_soc_preview(response: Response,payload: DayForecastInput=Depends(),db: Session=Depends(get_db),user: User=Depends(require_roles('fleet_operator','trickee_admin'))):
    from app.services.day_soc_forecast import forecast
    response.headers['Cache-Control']='no-store'
    try:return ok(forecast(db,user,payload))
    except ValueError as error:raise HTTPException(422,str(error)) from error


@router.get('/planning/week/catalog')
def week_catalog(start: date, end: date, response: Response, db: Session=Depends(get_db), user: User=Depends(require_roles('fleet_operator','trickee_admin'))):
    response.headers['Cache-Control']='no-store'
    return ok(fleet_week_data.catalog(db,user,start,end))


@router.get('/planning/week/context')
def week_context(vehicle_id: str, start: date, end: date, response: Response, db: Session=Depends(get_db), user: User=Depends(require_roles('fleet_operator','trickee_admin'))):
    response.headers['Cache-Control']='no-store'
    if end<start or (end-start).days>365 or not 1<=len(vehicle_id)<=64:raise HTTPException(422,'Choose a vehicle and up to 366 days of source history')
    terms=WeekTerms(vehicle_id=vehicle_id,start_date=datetime.now(TZ).date(),history_start=start,history_end=end)
    return ok(fleet_week_data.context(db,user,terms))


@router.post('/planning/week/preview')
def week_preview(payload: WeekTerms, response: Response, db: Session=Depends(get_db), user: User=Depends(require_roles('fleet_operator','trickee_admin'))):
    # Pure calculation: allowed for view-only accounts, with no database writes.
    response.headers['Cache-Control']='no-store'
    return ok(fleet_week_data.preview(db,user,payload))


@router.post('/planning/week/saved')
def week_save(payload: WeekTerms, response: Response, db: Session=Depends(get_db), user: User=Depends(require_roles('fleet_operator','trickee_admin'))):
    response.headers['Cache-Control']='no-store'
    return ok(fleet_week_data.save(db,user,payload))


@router.get('/planning/week/saved')
def week_saved_list(vehicle_id: str, response: Response, db: Session=Depends(get_db), user: User=Depends(require_roles('fleet_operator','trickee_admin'))):
    response.headers['Cache-Control']='no-store'
    return ok(fleet_week_data.saved_list(db,user,vehicle_id))


@router.get('/planning/week/saved/{identifier}')
def week_saved(identifier: str, response: Response, db: Session=Depends(get_db), user: User=Depends(require_roles('fleet_operator','trickee_admin'))):
    response.headers['Cache-Control']='no-store'
    return ok(fleet_week_data.saved(db,user,identifier))


class FleetSummaryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fleet_id: str | None = Field(default=None, max_length=64)
    summary_type: Literal["realtime", "daily"] = "realtime"
    timestamp: datetime | None = None


@router.post("/summary")
async def create_fleet_summary(
    payload: FleetSummaryRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("trickee_admin", "fleet_operator")),
):
    settings = get_settings()
    fleet_id = payload.fleet_id or current_user.fleet_id
    if current_user.role == "fleet_operator" and payload.fleet_id and payload.fleet_id != current_user.fleet_id:
        from fastapi import HTTPException, status

        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Fleet not in user's scope")
    await check_rate_limit(
        request=request,
        namespace="fleet-summary",
        limit=settings.fleet_summary_rate_limit_per_hour,
        window_seconds=3600,
        subject=f"user:{current_user.id}",
    )
    result = fleet_summary(db, current_user, fleet_id, payload.summary_type)
    db.commit()
    return ok(result)


@router.get('/dataset')
def fleet_dataset(request: Request, response: Response, start: date, end: date, db: Session = Depends(get_db), current_user: User = Depends(require_roles('trickee_admin', 'fleet_operator'))):
    from app.services.fleet_dataset import dataset_view
    from starlette.responses import JSONResponse
    import gzip
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Vary'] = 'Accept-Encoding'
    data = ok(dataset_view(db, current_user, start, end, include_alerts=True, include_signals=True))
    # Fleet includes the complete shared work ledger; compress only this new read.
    for item in request.headers.get('accept-encoding', '').split(','):
        parts = [part.strip().lower() for part in item.split(';')]
        if parts[0] != 'gzip':
            continue
        try:
            quality = float(next((part[2:] for part in parts[1:] if part.startswith('q=')), '1'))
        except ValueError:
            quality = 0
        if quality > 0:
            body = gzip.compress(JSONResponse(data).body, compresslevel=5)
            return Response(body, media_type='application/json', headers={'Cache-Control':'no-store','Vary':'Accept-Encoding','Content-Encoding':'gzip'})
    return JSONResponse(data, headers={'Cache-Control':'no-store','Vary':'Accept-Encoding'})


@router.get('/dataset/chargers')
def fleet_chargers(start: date, end: date, response: Response, radius_m: int = Query(10000, ge=1000, le=25000), vehicle_id: str | None = Query(None, max_length=64), db: Session = Depends(get_db), current_user: User = Depends(require_roles('trickee_admin', 'fleet_operator'))):
    from app.services.fleet_dataset import dataset_view
    from app.services.fleet_charging_stations import nearby_stations
    data = dataset_view(db, current_user, start, end, vehicle_id=vehicle_id)
    response.headers['Cache-Control'] = 'no-store'
    return ok(nearby_stations(data['vehicles'], start, end, radius_m))


@router.get('/dataset/activity/{vehicle_id}')
def fleet_activity(vehicle_id: str, report_date: date, response: Response, trip_id: str | None = None, db: Session = Depends(get_db), current_user: User = Depends(require_roles('trickee_admin','fleet_operator'))):
    from app.services.fleet_dataset import dataset_view
    data=dataset_view(db,current_user,report_date,report_date,vehicle_id=vehicle_id,include_activity=True)
    vehicle=data['vehicles'][0];day=next(iter(vehicle['days']),None)
    if not day:raise HTTPException(404,'No work ledger is available for that date')
    response.headers['Cache-Control']='no-store'
    if trip_id:
        trip=next((t for t in day['trips'] if t['reference']==trip_id),None)
        if not trip:raise HTTPException(404,'Trip is outside the selected vehicle and day')
        recorded=trip.get('recorded_path') or []
        assumed=[dict(lat=p['latitude'],lng=p['longitude'],evidence_status=p.get('evidence_status','estimated')) for p in [trip.get('origin') or {},trip.get('destination') or {}] if p.get('latitude') is not None and p.get('longitude') is not None]
        return ok(dict(trip=trip,path=recorded or assumed,source='provider_coordinate_samples' if recorded else 'estimated_locations',activity_version=day.get('activity_version'),source_quality=vehicle.get('source_quality'),source_period=day.get('source_period'),geographic_note=vehicle.get('geographic_note'),coordinate_count=len(recorded),activity=day.get('activity'),distance_km=trip['km']))
    from app.services.hourly_battery import hourly_battery,vehicle_provider_context
    from app.services.soc_history import history_for_day
    provider=vehicle_provider_context(db,current_user,vehicle_id,report_date)
    battery=hourly_battery(day,provider['points'])
    return ok(dict(vehicle_id=vehicle_id,vehicle_label=vehicle['source_vehicle'],day=day,hourly_battery=battery,soc_history=history_for_day(report_date,provider),source_quality=vehicle.get('source_quality'),provider_period=vehicle.get('provider_period'),activity_revision=vehicle.get('activity_revision'),reporting_at=vehicle.get('reporting_at'),geographic_note=vehicle.get('geographic_note')))


@router.get('/dataset/history/{vehicle_id}')
def trip_activity_history(vehicle_id: str, report_date: date, response: Response,
        trip_id: str | None = Query(None,min_length=1,max_length=256), scope: Literal['trip','day']='trip',
        db: Session=Depends(get_db), current_user: User=Depends(require_roles('trickee_admin','fleet_operator'))):
    from app.services.fleet_dataset import dataset_view
    from app.services.hourly_battery import vehicle_provider_context
    from app.services.activity_metrics import application_intervals
    from app.services.trip_activity_history import timeline
    data=dataset_view(db,current_user,report_date,report_date,vehicle_id=vehicle_id)
    vehicle=data['vehicles'][0]
    day=next(iter(vehicle['days']),{})
    trip=next((t for t in day.get('trips',[]) if t['reference']==trip_id),None)
    if trip_id and not trip:raise HTTPException(404,'Trip is outside the selected vehicle and day')
    if scope=='trip' and not trip_id:raise HTTPException(422,'Select a trip allocation or open Full day.')
    provider=vehicle_provider_context(db,current_user,vehicle_id,report_date,include_activity=True)
    result=timeline(report_date,provider,trip=trip,scope=scope,
        application=application_intervals(db,[vehicle_id],report_date,report_date))
    response.headers['Cache-Control']='no-store'
    return ok(dict(**result,vehicle_id=vehicle_id,vehicle=vehicle['source_vehicle'],oem=vehicle['oem'],trip_id=trip_id))


@router.get('/dataset/trip-replay/{vehicle_id}')
def inferred_replay(vehicle_id:str,report_date:date,response:Response,db:Session=Depends(get_db),current_user:User=Depends(require_roles('trickee_admin','fleet_operator'))):
    from app.services.inferred_trip_replay import preview
    response.headers['Cache-Control']='no-store'
    return ok(preview(db,current_user,vehicle_id,report_date))


@router.post('/dataset/trip-replay/{vehicle_id}')
def ingest_inferred_replay(vehicle_id:str,report_date:date,response:Response,db:Session=Depends(get_db),current_user:User=Depends(require_roles('trickee_admin','fleet_operator'))):
    from app.services.inferred_trip_replay import ingest
    response.headers['Cache-Control']='no-store'
    return ok(ingest(db,current_user,vehicle_id,report_date))


@router.get('/dataset/impact')
def fleet_impact(report_date: date,response: Response,vehicle_id:str|None=Query(None,max_length=64),fleet_id:str|None=Query(None,max_length=64),comparison_kmh: float = Query(18,ge=1,le=60),db: Session = Depends(get_db),current_user: User = Depends(require_roles('trickee_admin','fleet_operator'))):
    from app.services.fleet_dataset import dataset_view
    from app.services.activity_ledger_views import impact_projection
    data=dataset_view(db,current_user,report_date,report_date,vehicle_id=vehicle_id,fleet_id=fleet_id,include_charging=True,include_history=True);response.headers['Cache-Control']='no-store'
    return ok(impact_projection(data['vehicles'],report_date,comparison_kmh,db))


@router.get('/dataset/charts')
def fleet_charts(start:date,end:date,response:Response,days:int=Query(7,ge=1,le=366),db:Session=Depends(get_db),current_user:User=Depends(require_roles('trickee_admin','fleet_operator')),vehicle_id:str|None=Query(None,max_length=64),fleet_id:str|None=Query(None,max_length=64)):
    from app.services.fleet_dataset import dataset_view
    from app.services.activity_ledger_views import chart_projection
    first=max(start,end-timedelta(days=days-1))
    data=dataset_view(db,current_user,start,end,include_charging=True,include_history=True,include_wait_signals=True,wait_signal_start=first,vehicle_id=vehicle_id,fleet_id=fleet_id);response.headers['Cache-Control']='no-store'
    return ok(chart_projection(data['vehicles'],start,end,days,db))


@router.get('/dataset/charging-activity')
def fleet_charging_activity(start:date,end:date,response:Response,vehicle_id:str|None=Query(None,max_length=64),fleet_id:str|None=Query(None,max_length=64),db:Session=Depends(get_db),current_user:User=Depends(require_roles('trickee_admin','fleet_operator'))):
    from app.services.fleet_dataset import dataset_view
    from app.services.charging_activity import charging_projection
    data=dataset_view(db,current_user,start,end,vehicle_id=vehicle_id,fleet_id=fleet_id,include_charging=True)
    response.headers['Cache-Control']='no-store'
    return ok(charging_projection(data['vehicles'],start,end))


@router.get('/dataset/decision-history')
def fleet_decision_history(start:date,end:date,response:Response,vehicle_id:str|None=Query(None,max_length=64),fleet_id:str|None=Query(None,max_length=64),group:str|None=Query(None,max_length=40),offset:int=Query(0,ge=0,le=100000),limit:int=Query(10,ge=1,le=50),db:Session=Depends(get_db),current_user:User=Depends(require_roles('trickee_admin','fleet_operator'))):
    from app.services.fleet_dataset import dataset_view
    from app.services.decision_history import decision_history
    data=dataset_view(db,current_user,start,end,vehicle_id=vehicle_id,fleet_id=fleet_id,include_charging=True,include_history=True,include_movements=bool(vehicle_id),include_wait_signals=True)
    response.headers['Cache-Control']='no-store'
    return ok(decision_history(db,data['vehicles'],start,end,group=group,offset=offset,limit=limit))


@router.get('/dataset/metrics')
def fleet_activity_metrics(start:date,end:date,response:Response,vehicle_id:str|None=Query(None,max_length=64),fleet_id:str|None=Query(None,max_length=64),db:Session=Depends(get_db),current_user:User=Depends(require_roles('trickee_admin','fleet_operator'))):
    from app.services.fleet_dataset import dataset_view
    from app.services.activity_metrics import dataset_metrics,COMPATIBILITY
    data=dataset_view(db,current_user,start,end,vehicle_id=vehicle_id,fleet_id=fleet_id,include_charging=True,include_history=True)
    response.headers['Cache-Control']='no-store'
    return ok(dict(period=dict(start=str(start),end=str(end),timezone='Asia/Kolkata'),metric_evidence=dataset_metrics(data['vehicles'],start,end,db),compatibility=COMPATIBILITY))


@router.get('/dataset/closing-battery')
def closing_battery_details(report_date:date,response:Response,band:str=Query('all',pattern='^(all|low|medium|high|unknown)$'),offset:int=Query(0,ge=0,le=500),limit:int=Query(100,ge=1,le=500),vehicle_id:str|None=Query(None,max_length=64),fleet_id:str|None=Query(None,max_length=64),db:Session=Depends(get_db),current_user:User=Depends(require_roles('trickee_admin','fleet_operator'))):
    from app.services.fleet_dataset import dataset_view
    from app.services.closing_battery import dataset_records,details
    data=dataset_view(db,current_user,report_date,report_date,vehicle_id=vehicle_id,fleet_id=fleet_id)
    response.headers['Cache-Control']='no-store'
    return ok(details(db,list(dataset_records(data['vehicles'],report_date,report_date)),band,offset,limit))
