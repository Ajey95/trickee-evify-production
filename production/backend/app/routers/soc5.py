"""Scoped experimental reads. No forecast writes to operational telemetry or GPS."""
import httpx
from pydantic import BaseModel,ConfigDict,Field
from fastapi import APIRouter,Depends,HTTPException
from sqlalchemy.orm import Session
from app.config import get_settings
from app.database import get_db
from app.models import User,Vehicle
from app.models.finance import FinanceAsset
from app.services.auth import get_current_user
from app.services.finance_access import require_finance_scope,assert_finance_asset

router=APIRouter(prefix='/soc5',tags=['experimental-soc'])
finance_router=APIRouter(prefix='/finance/soc5',tags=['experimental-soc'])


def internal(path,params,body=None,*,timeout=25):
    settings=get_settings()
    if not settings.soc5_enabled or not settings.soc5_service_url or not settings.soc5_internal_key:
        return dict(status='disabled',reason='Experimental battery forecasting is off',forecasts=[],measurements=[])
    try:
        with httpx.Client(timeout=timeout) as client:
            response=client.request('POST' if body is not None else 'GET',settings.soc5_service_url.rstrip('/')+path,params=params,json=body,headers={'Authorization':'Bearer '+settings.soc5_internal_key})
        if response.status_code in (409,422,429):raise HTTPException(response.status_code,str(response.json().get('reason') or response.json().get('detail') or 'Forecast input or capacity needs review')[:300])
        if response.status_code!=200:raise HTTPException(503,'Battery forecast is temporarily unavailable')
        return response.json()
    except (httpx.HTTPError,ValueError):raise HTTPException(503,'Battery forecast is temporarily unavailable') from None


@finance_router.get('')
def finance_view(partner_id:str,asset_id:str,comparison:bool=False,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    scope=require_finance_scope(db,user,partner_id);asset=assert_finance_asset(db,scope,asset_id)
    settings=get_settings()
    if comparison and user.role!='trickee_admin':
        from app.services.finance_demo import is_demo_user
        if not (settings.soc5_demo_comparison_enabled and (is_demo_user(user) or asset.source=='dealer-demo-history')):raise HTTPException(403,'Pilot comparison access required')
    from app.schemas.api import ok
    return ok(internal('/v1/vehicle',{'tenant':partner_id,'vehicle':asset_id,'comparison':str(comparison).lower()}))


@finance_router.get('/metrics')
def finance_metrics(partner_id:str,mode:str='live',db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    require_finance_scope(db,user,partner_id)
    from app.services.finance_demo import is_demo_user
    if user.role!='trickee_admin' and not (get_settings().soc5_demo_comparison_enabled and is_demo_user(user)):raise HTTPException(403,'Pilot comparison access required')
    from app.schemas.api import ok
    return ok(internal('/v1/metrics',{'tenant':partner_id,'mode':mode}))


@router.get('/vehicles/{vehicle_id}')
def vehicle_view(vehicle_id:str,comparison:bool=False,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    from app.schemas.api import ok
    return ok(internal('/v1/vehicle',vehicle_subject(db,user,vehicle_id,comparison)))


def vehicle_subject(db,user,vehicle_id,comparison=False):
    vehicle=db.get(Vehicle,vehicle_id)
    if not vehicle or vehicle.deleted_at or user.role not in ('trickee_admin','fleet_operator') or (user.role!='trickee_admin' and user.fleet_id!=vehicle.fleet_id):raise HTTPException(404,'Vehicle unavailable')
    if comparison and user.role!='trickee_admin':raise HTTPException(403,'Pilot comparison access required')
    links=db.query(FinanceAsset).filter(FinanceAsset.operational_vehicle_id==vehicle_id,FinanceAsset.source=='dealer-demo-history',FinanceAsset.data_tag=='finance').limit(2).all()
    if len(links)>1:raise HTTPException(409,'Vehicle forecast account needs verification')
    if links:
        asset=links[0]
        require_finance_scope(db,user,asset.partner_id)
        # Dataset vehicle shells share the canonical account's archived model evidence.
        return {'tenant':asset.partner_id,'vehicle':asset.id,'comparison':str(comparison).lower()}
    return {'tenant':'fleet:'+vehicle.fleet_id,'vehicle':vehicle_id,'comparison':str(comparison).lower()}


@router.get('/vehicles/{vehicle_id}/metrics')
def vehicle_metrics(vehicle_id:str,mode:str='live',db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    if user.role!='trickee_admin':raise HTTPException(403,'Pilot comparison access required')
    subject=vehicle_subject(db,user,vehicle_id)
    from app.schemas.api import ok
    # Preserve the former Finance workspace evaluation; it is not a per-vehicle accuracy claim.
    return ok(internal('/v1/metrics',{'tenant':subject['tenant'],'mode':mode}))


class CanonicalTelemetry(BaseModel):
    model_config=ConfigDict(extra='forbid')
    events:list[dict]=Field(max_length=500)


class ForecastIssue(BaseModel):
    model_config=ConfigDict(extra='forbid')
    issued_at:str
    horizon_min:int=Field(default=5,strict=True,ge=1,le=1440)


def operational_subject(db,user,vehicle_id):
    vehicle=db.get(Vehicle,vehicle_id)
    if not vehicle or user.role not in ('trickee_admin','fleet_operator') or (user.role!='trickee_admin' and user.fleet_id!=vehicle.fleet_id):raise HTTPException(404,'Vehicle unavailable')
    return {'tenant':'fleet:'+vehicle.fleet_id,'vehicle':vehicle.id}


@router.post('/vehicles/{vehicle_id}/telemetry')
def verified_telemetry(vehicle_id:str,payload:CanonicalTelemetry,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    from app.schemas.api import ok
    return ok(internal('/v1/telemetry',{},operational_subject(db,user,vehicle_id)|payload.model_dump()))


@router.post('/vehicles/{vehicle_id}/forecast')
def issue_vehicle_forecast(vehicle_id:str,payload:ForecastIssue,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    from app.schemas.api import ok
    return ok(internal('/v1/forecast',{},operational_subject(db,user,vehicle_id)|payload.model_dump()))
