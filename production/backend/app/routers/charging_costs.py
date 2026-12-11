from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import FinanceChargingTariff, User, MobileChargingSession
from app.models.finance import FinanceAsset
from app.routers.finance import finance_gate
from app.routers.finance_economics import mobile_gate, saved
from app.schemas.api import ApiResponse, ok
from app.schemas.finance_charging import (
    ChargingCostCommand,
    ChargingCostView,
    ChargingTariffCommand,
    RetireTariffCommand,
)
from app.services.auth import get_current_user, require_roles
from app.services.charging_tariffs import publish_tariff, retire_tariff, tariff_view
from app.services.finance_access import require_finance_scope
from app.services.finance_charging import (
    require_receipt,
    receipt_view,
    record_charging,
    enrolled,
)
from app.services.finance_economics import driver_scope

driver = APIRouter(
    prefix="/mobile/finance/economics", dependencies=[Depends(mobile_gate)]
)
admin = APIRouter(
    prefix="/admin/finance/economics",
    dependencies=[Depends(finance_gate), Depends(require_roles("trickee_admin"))],
)
finance = APIRouter(prefix="/finance/economics", dependencies=[Depends(finance_gate)])


@driver.get("/charging/{session_id}", response_model=ApiResponse[ChargingCostView])
def read_charge(
    session_id: str,
    asset_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scope = driver_scope(db, user, asset_id)
    row = require_receipt(db, scope, asset_id, session_id, user)
    current = enrolled(
        db.get(FinanceAsset, asset_id),
        db.get(MobileChargingSession, session_id),
    )
    return ok(receipt_view(row, current, current))


@driver.post("/charging/{session_id}", response_model=ApiResponse[ChargingCostView])
def driver_charge(
    session_id: str,
    command: ChargingCostCommand,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scope = driver_scope(db, user, command.asset_id, write=True)
    if command.partner_id not in {None, scope.partner_id}:
        raise HTTPException(403, "Company does not match your finance asset")
    return saved(
        db,
        user,
        scope.partner_id,
        "finance_driver_charging_cost",
        lambda: record_charging(db, scope, session_id, command, user),
    )


@admin.post("/charging/{session_id}", response_model=ApiResponse[ChargingCostView])
def admin_charge(
    session_id: str,
    command: ChargingCostCommand,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not command.partner_id:
        raise HTTPException(422, "Select the finance company")
    scope = require_finance_scope(db, user, command.partner_id)
    return saved(
        db,
        user,
        scope.partner_id,
        "finance_admin_charging_cost",
        lambda: record_charging(db, scope, session_id, command, user),
    )


@admin.get("/charging-tariffs")
@finance.get("/charging-tariffs")
def list_tariffs(
    partner_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_finance_scope(db, user, partner_id)
    return ok(
        [
            tariff_view(row)
            for row in db.query(FinanceChargingTariff)
            .filter_by(partner_id=partner_id)
            .order_by(FinanceChargingTariff.created_at.desc())
        ]
    )


@admin.post("/charging-tariffs")
def create_tariff(
    command: ChargingTariffCommand,
    partner_id: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if partner_id is not None and partner_id != command.partner_id:
        raise HTTPException(422, "Company must match the tariff publication")
    require_finance_scope(db, user, command.partner_id)
    return saved(
        db,
        user,
        command.partner_id,
        "finance_charging_tariff_published",
        lambda: publish_tariff(db, command, user),
    )


@admin.post("/charging-tariffs/{tariff_id}/retire")
def retire(
    tariff_id: str,
    command: RetireTariffCommand,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_finance_scope(db, user, command.partner_id)
    return saved(
        db,
        user,
        command.partner_id,
        "finance_charging_tariff_retired",
        lambda: retire_tariff(db, tariff_id, command, user),
    )


# Website entry and finance review use the same typed costing result as driver reports.
from datetime import date
from pydantic import BaseModel,ConfigDict,Field
from app.services.charging_costing import CostInputs,cost_snapshot
from app.services.charging_reports import ReportCommand,record_report,list_reports
from app.services.charging_bills import store_bill,read_bill
from app.services.finance_access import assert_finance_asset


@driver.get('/price-catalogue')
@finance.get('/price-catalogue')
def published_price_catalogue():
    from app.services.charging_costing import price_catalogue
    return ok(price_catalogue())

class PreviewCommand(BaseModel):
    model_config=ConfigDict(extra='forbid')
    asset_id:str
    partner_id:str|None=None
    cost:CostInputs

class BillUpload(BaseModel):
    model_config=ConfigDict(extra='forbid')
    asset_id:str
    partner_id:str|None=None
    filename:str=Field(min_length=1,max_length=200)
    content_base64:str=Field(max_length=2800000)


def entry_scope(db,user,asset_id,partner_id=None,write=False):
    if user.role=='driver':
        scope=driver_scope(db,user,asset_id,write=write)
        if partner_id and partner_id!=scope.partner_id:raise HTTPException(422,'Company must match your finance vehicle')
        return scope
    if not partner_id:raise HTTPException(422,'Choose the finance company')
    scope=require_finance_scope(db,user,partner_id);assert_finance_asset(db,scope,asset_id)
    return scope


@driver.post('/cost-preview')
@finance.post('/cost-preview')
def preview_report(body:PreviewCommand,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    entry_scope(db,user,body.asset_id,body.partner_id)
    try:return ok(cost_snapshot(body.cost))
    except ValueError as exc:raise HTTPException(422,str(exc))


@driver.post('/cost-reports')
def create_driver_report(body:ReportCommand,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    scope=driver_scope(db,user,body.asset_id,write=True)
    return saved(db,user,scope.partner_id,'driver_charging_report',lambda:record_report(db,scope,user,body))


@driver.post('/bill-photos')
@admin.post('/bill-photos')
def upload_bill(body:BillUpload,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    scope=entry_scope(db,user,body.asset_id,body.partner_id,write=True)
    return saved(db,user,scope.partner_id,'charging_bill_uploaded',lambda:store_bill(db,scope,user,body.asset_id,body.content_base64,body.filename))


@driver.get('/bill-photos/{bill_id}')
@finance.get('/bill-photos/{bill_id}')
def view_bill(bill_id:str,asset_id:str,partner_id:str|None=None,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    scope=entry_scope(db,user,asset_id,partner_id)
    from app.services.charging_bills import bill_row
    bill_row(db,scope,user,bill_id,asset_id)
    data=read_bill(db,scope,user,bill_id)
    db.expire_all();entry_scope(db,user,asset_id,partner_id)
    return ok(data)


@driver.get('/cost-reports')
@finance.get('/cost-reports')
def charging_reports(asset_id:str|None=None,partner_id:str|None=None,start:date|None=None,end:date|None=None,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    if user.role=='driver':
        if not asset_id:raise HTTPException(422,'Choose your finance vehicle')
        scope=driver_scope(db,user,asset_id)
    else:
        if not partner_id:raise HTTPException(422,'Choose the finance company')
        scope=require_finance_scope(db,user,partner_id)
        if asset_id:assert_finance_asset(db,scope,asset_id)
    from app.services.demo_replay import replay_view
    from datetime import datetime,timezone
    replay=replay_view(db,scope.partner_id) if user.role!='driver' else None
    cutoff=datetime.fromisoformat(replay['cutoff']) if replay and replay.get('cutoff') else None
    data=list_reports(db,scope,asset_id=asset_id,start=start,end=end,driver_id=user.driver_id if user.role=='driver' else None,cutoff=cutoff)
    if scope.partner_id=='dealer-finance-demo':
        from app.models.finance import FinanceIngestBatch
        from app.services.finance_demo_alignment import aligned_cost_reports
        covered,aligned=aligned_cost_reports(db,scope.partner_id,asset_id=asset_id,start=data['start'],end=data['end'],cutoff=cutoff)
        data['items'].extend(aligned)
        rows=db.query(FinanceIngestBatch).filter_by(partner_id=scope.partner_id,source='dealer-demo-cost-v3').all() if user.role!='driver' else []
        for row in rows:
            if cutoff and row.created_at>cutoff.astimezone(timezone.utc).replace(tzinfo=None):continue
            item=row.summary['item']
            if (item['asset_id'],item['local_date']) in covered:continue
            if (not asset_id or item['asset_id']==asset_id) and data['start']<=item['local_date']<=data['end']:
                data['items'].append(item)
        data['items'].sort(key=lambda item:(item['local_date'],item.get('started_at') or '',item['session_id']),reverse=True)
        data['total']=len(data['items'])
    return ok(data)


@driver.get('/cost-reports.csv')
@finance.get('/cost-reports.csv')
def export_charging_reports(asset_id:str|None=None,partner_id:str|None=None,start:date|None=None,end:date|None=None,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    import csv,io
    from fastapi import Response
    from app.services.oem_reports import csv_cell
    data=charging_reports(asset_id,partner_id,start,end,db,user)['data']
    out=io.StringIO();writer=csv.writer(out)
    writer.writerow(['date','asset','source','evidence','amount','currency','wall_kwh','quantity_basis','station','operator','latitude','longitude','map_url','published_price_url','price_published_on','price_checked_on','net_battery_kwh','regen_kwh','charging_loss_kwh','basis'])
    for item in data['items']:
        cost=item.get('costing')
        if not cost:
            loc=item.get('location') or {}
            source='driver_reported' if item['status']=='manual' else 'location_estimate' if item['status']=='estimated' else 'needs_input'
            writer.writerow([csv_cell(v) for v in [item['local_date'],item['asset_id'],source,'legacy_record',item['amount'] if item['amount'] is not None else '',item['currency'],item.get('energy_kwh') or '',item.get('energy_source') or '',loc.get('station_name') or '', '',loc.get('latitude') if loc.get('latitude') is not None else '',loc.get('longitude') if loc.get('longitude') is not None else '',loc.get('maps_url') or '',item.get('source_url') or '','',item.get('source_checked_on') or '','','','',item['status']]])
            continue
        loc=cost['location'];ref=cost.get('reference_estimate') or {};energy=cost['energy']
        writer.writerow([csv_cell(v) for v in [item['local_date'],item['asset_id'],cost['source_kind'],cost['evidence_kind'],cost['amount'],cost['currency'],cost['wall_kwh'],cost['quantity_basis'],loc['station_name'],loc['operator'],loc['latitude'],loc['longitude'],loc['maps_url'],ref.get('source_url',''),ref.get('source_published_on',''),ref.get('source_checked_on',''),energy['net_battery_kwh'],energy['regen_kwh'],energy['charging_loss_kwh'],cost['verification']]])
    db.expire_all()
    if user.role=='driver':driver_scope(db,user,asset_id)
    else:require_finance_scope(db,user,partner_id)
    return Response(out.getvalue(),media_type='text/csv',headers={'Content-Disposition':'attachment; filename="charging-costs.csv"','Cache-Control':'no-store'})
