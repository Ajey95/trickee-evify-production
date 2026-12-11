from datetime import date
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.routers.finance import finance_gate
from app.models import User, Vehicle
from app.models.finance import FinanceAsset
from app.services.auth import get_current_user
from app.services.finance_access import require_finance_scope
from app.services.soc_energy_planning import asset_plan
from app.schemas.api import ok

router=APIRouter(tags=['energy-planning'])

@router.get('/finance/energy-plan', dependencies=[Depends(finance_gate)])
def finance_energy_plan(partner_id:str,asset_id:str,route_km:float=Query(10,ge=0,le=500),reserve_pct:float=Query(15,ge=0,le=50),end:date|None=None,comparison_km:list[float]=Query(default=[],max_length=8),db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    import math
    if any(not math.isfinite(km) or not 0<=km<=500 for km in comparison_km):raise HTTPException(422,'Choose valid route distances')
    scope=require_finance_scope(db,user,partner_id)
    return ok(asset_plan(db,scope,asset_id,route_km,reserve_pct,end=end,compare_km=comparison_km))

@router.get('/fleet/energy-plan', dependencies=[Depends(finance_gate)])
def fleet_energy_plan(vehicle_id:str,route_km:float=Query(10,ge=0,le=500),reserve_pct:float=Query(15,ge=0,le=50),end:date|None=None,comparison_km:list[float]=Query(default=[],max_length=8),db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    if user.role not in {'fleet_operator','trickee_admin'}:raise HTTPException(403,'Fleet access required')
    query=db.query(FinanceAsset).join(Vehicle,FinanceAsset.operational_vehicle_id==Vehicle.id).filter(Vehicle.id==vehicle_id,Vehicle.deleted_at.is_(None),FinanceAsset.source=='dealer-demo-history')
    if user.role=='fleet_operator':query=query.filter(Vehicle.fleet_id==user.fleet_id)
    asset=query.first()
    if not asset:raise HTTPException(404,'Vehicle is outside this fleet')
    scope=require_finance_scope(db,user,asset.partner_id)
    import math
    if any(not math.isfinite(km) or not 0<=km<=500 for km in comparison_km):raise HTTPException(422,'Choose valid route distances')
    return ok(asset_plan(db,scope,asset.id,route_km,reserve_pct,end=end,compare_km=comparison_km))
