"""Driver reports append the existing charging/expense ledgers; estimates are not payments."""
from datetime import datetime,timedelta,timezone,date
from zoneinfo import ZoneInfo
from decimal import Decimal
from uuid import uuid5,NAMESPACE_URL,uuid4
from pydantic import BaseModel,ConfigDict,Field,model_validator
from fastapi import HTTPException
from sqlalchemy import func,select
from app.models import User,FinanceChargingCost,MobileChargingSession
from app.models.finance import FinanceAsset,FinanceIngestBatch,FinancePartner
from app.models.finance_economics import FinanceExpense
from app.schemas.finance_charging import ChargingCostCommand
from app.schemas.finance_economics import ExpenseCommand
from app.services.charging_costing import CostInputs,cost_snapshot
from app.services.charging_bills import bill_row,metadata
from app.services.finance_ingest import digest
from app.services.finance_economics import lock_financial_asset,check_revision,record_expense
from app.services.finance_charging import require_receipt,receipt_view,append_revision,initial_receipt,enrolled,payment_snapshot,historical_charges
from app.services.charging_sessions import lock_charging_driver,not_cancelled


class ReportCommand(BaseModel):
    model_config=ConfigDict(extra='forbid')
    asset_id:str
    session_id:str|None=None
    action_id:str=Field(min_length=1,max_length=80)
    expected_revision:int=Field(ge=0)
    cost:CostInputs
    bill_id:str|None=None
    replace_reported:bool=False
    note:str=Field(default='Driver charging-cost report',min_length=3,max_length=255)

    @model_validator(mode='after')
    def evidence(self):
        if self.cost.source_kind=='driver_reported' and self.cost.evidence_kind=='bill_photo' and not self.bill_id:raise ValueError('Attach the bill photo')
        if self.bill_id and (self.cost.source_kind!='driver_reported' or self.cost.evidence_kind!='bill_photo'):raise ValueError('A bill photo belongs to a driver-reported amount')
        return self


def pricing_basis(snapshot,command):
    ref=snapshot['reference_estimate'];inputs=command.cost
    return dict(status='estimated' if ref else 'unavailable',estimated_amount=float(ref['amount']) if ref else None,currency='INR',energy_kwh=float(snapshot['wall_kwh']),energy_source='driver_reported' if inputs.meter_kwh is not None else 'engineering_model',unit_price_per_kwh=float(ref['unit_price']) if ref else None,session_fee=float(Decimal(ref['amount'])-Decimal(ref['energy_charge'])) if ref else None,charging_efficiency=float(inputs.energy.charging_efficiency),source='reviewed_tariff' if ref else 'unavailable',source_url=ref['source_url'] if ref else None,source_checked_on=ref['source_checked_on'] if ref else None,source_quote=None,location=snapshot['location']|dict(area='Kerala' if ref else None,place_id=None),reason=snapshot['reference_note'],tariff_id=None,google_search_html=None,costing=snapshot)


def record_report(db,scope,user,command):
    if user.role!='driver' or user.access_mode=='read_only':raise HTTPException(403,'Only the assigned driver records a charging report')
    lock_charging_driver(db,user.driver_id)
    asset=lock_financial_asset(db,scope,command.asset_id,user)
    actor=db.query(User).filter_by(id=user.id).with_for_update().populate_existing().first()
    if not actor or actor.role!='driver' or not actor.is_active or actor.deleted_at or actor.access_mode=='read_only':raise HTTPException(403,'Driver access has changed')
    user=actor;hashed=digest(command.model_dump(mode='json'))
    old=db.query(FinanceChargingCost).filter_by(created_by=user.id,action_id=command.action_id).first()
    if old:
        if old.asset_id!=asset.id or old.basis.get('report_hash')!=hashed:raise HTTPException(409,'This submission was used for different charging details')
        return receipt_view(old,True,enrolled(asset,db.get(MobileChargingSession,old.session_id)))
    try:snapshot=cost_snapshot(command.cost)
    except ValueError as exc:raise HTTPException(422,str(exc))
    start=command.cost.started_at.astimezone(timezone.utc).replace(tzinfo=None);end=start+timedelta(minutes=float(command.cost.duration_minutes))
    if end>datetime.now(timezone.utc).replace(tzinfo=None) or (asset.enrolled_at and start<asset.enrolled_at):raise HTTPException(422,'Use a completed charge during your finance assignment')
    if command.bill_id:bill=bill_row(db,scope,user,command.bill_id,asset.id)
    else:bill=None
    if command.session_id:
        charge=db.get(MobileChargingSession,command.session_id)
        if not charge or charge.user_id!=user.id or charge.driver_id!=user.driver_id or not enrolled(asset,charge) or not charge.ended_at:raise HTTPException(404,'Charging stop not found')
        if charge.started_at!=start or charge.ended_at!=end:raise HTTPException(422,'Keep the original time of this charging stop')
    else:
        if command.expected_revision:raise HTTPException(409,'A new charging stop starts at revision zero')
        overlap=db.query(MobileChargingSession.id).filter(MobileChargingSession.driver_id==user.driver_id,MobileChargingSession.started_at<end,(MobileChargingSession.ended_at.is_(None))|(MobileChargingSession.ended_at>start),not_cancelled()).first()
        if overlap:raise HTTPException(409,'A charging stop overlaps this time; open that stop to update it')
        charge=MobileChargingSession(id=str(uuid5(NAMESPACE_URL,f'finance-charge:{user.id}:{command.action_id}')),user_id=user.id,driver_id=user.driver_id,vehicle_id=asset.operational_vehicle_id,started_at=start,ended_at=end,duration_seconds=int((end-start).total_seconds()),confidence=0,context={'financial_report_only':True,'source':'driver_reported_time'})
        db.add(charge);db.flush()
    if not enrolled(asset,charge):raise HTTPException(403,'This charge is outside your current finance assignment')
    row=require_receipt(db,scope,asset.id,charge.id,user) if command.session_id else initial_receipt(db.get(FinancePartner,scope.partner_id),asset.id,charge)
    check_revision(row,command.expected_revision)
    inputs=dict(latitude=command.cost.latitude,longitude=command.cost.longitude,station_name=command.cost.station_name,station_place_id=None,charged_kwh=float(command.cost.meter_kwh) if command.cost.meter_kwh is not None else None,currency='INR')
    basis=pricing_basis(snapshot,command)|dict(report_hash=hashed)
    photo=metadata(bill) if bill else None
    if command.cost.source_kind=='driver_reported':
        payment=row.payment or {}
        entry=payment.get('entry_id') or 'charge-'+str(uuid4())
        expense_data=record_expense(db,scope,ExpenseCommand(asset_id=asset.id,charging_session_id=charge.id if command.session_id else None,entry_id=entry,local_date=row.local_date,currency='INR',category='charging',amount=command.cost.reported_amount,note=command.note,expected_revision=payment.get('revision',0),action_id='cost-payment-'+digest([user.id,command.action_id])[:48]),user,row.driver_id,sync_receipt=False)
        expense=db.get(FinanceExpense,expense_data['id'])
        expense.charging_session_id=charge.id
        payment=payment_snapshot(expense,inputs['charged_kwh'],basis)|dict(bill=photo)
        row=append_revision(db,row,status='manual',basis=basis|dict(bill=photo),inputs=inputs,payment=payment,user_id=user.id,action_id=command.action_id,hashed=hashed,note=command.note)
    else:
        if row.payment:
            if not command.replace_reported:raise HTTPException(409,'Confirm replacing the driver-reported amount with an estimate')
            payment=row.payment
            record_expense(db,scope,ExpenseCommand(asset_id=asset.id,entry_id=payment['entry_id'],local_date=row.local_date,currency='INR',category='charging',amount=Decimal(str(payment['amount'])),note=command.note,expected_revision=payment['revision'],is_void=True,action_id='cost-void-'+digest([user.id,command.action_id])[:50]),user,row.driver_id,sync_receipt=False)
        row=append_revision(db,row,status='estimated',basis=basis,inputs=inputs,payment=None,user_id=user.id,action_id=command.action_id,hashed=hashed,note=command.note)
    return receipt_view(row,True,True)


def list_reports(db,scope,*,asset_id=None,start=None,end=None,driver_id=None,cutoff=None):
    today=(cutoff or datetime.now(timezone.utc)).astimezone(ZoneInfo(db.get(FinancePartner,scope.partner_id).timezone)).date()
    start=start or today.replace(day=1);end=end or today
    if end<start or (end-start).days>93:raise HTTPException(422,'Choose a period of at most 94 days')
    rank=select(FinanceChargingCost.id,func.row_number().over(partition_by=(FinanceChargingCost.asset_id,FinanceChargingCost.session_id),order_by=FinanceChargingCost.revision.desc()).label('rank')).where(FinanceChargingCost.partner_id==scope.partner_id)
    if cutoff:rank=rank.where(FinanceChargingCost.created_at<=cutoff.astimezone(timezone.utc).replace(tzinfo=None))
    if asset_id:rank=rank.where(FinanceChargingCost.asset_id==asset_id)
    if driver_id:rank=rank.where(FinanceChargingCost.driver_id==driver_id,FinanceChargingCost.user_id==scope.user_id)
    ranked=rank.subquery();rows=db.query(FinanceChargingCost).join(ranked,ranked.c.id==FinanceChargingCost.id).filter(ranked.c.rank==1,FinanceChargingCost.local_date.between(start,end)).order_by(FinanceChargingCost.local_date.desc()).limit(1001).all()
    if len(rows)>1000:raise HTTPException(422,'Choose a shorter period or one vehicle')
    items=[]
    for row in rows:
        charge=db.get(MobileChargingSession,row.session_id)
        if not charge or (charge.context or {}).get('cancelled_at'):continue
        view=receipt_view(row,bool(driver_id and enrolled(db.get(FinanceAsset,row.asset_id),charge)),bool(driver_id and enrolled(db.get(FinanceAsset,row.asset_id),charge)))
        view.update(started_at=charge.started_at.isoformat()+'Z',ended_at=charge.ended_at.isoformat()+'Z' if charge.ended_at else None,duration_minutes=(charge.ended_at-charge.started_at).total_seconds()/60 if charge.ended_at else None)
        items.append(view)
    # Legacy completed stops can precede the pricing worker and have no receipt row.
    # Existing trip attribution establishes their company and historical owner.
    if asset_id:
        tz=ZoneInfo(db.get(FinancePartner,scope.partner_id).timezone)
        begin=datetime.combine(start,datetime.min.time(),tz).astimezone(timezone.utc).replace(tzinfo=None)
        finish=datetime.combine(end+timedelta(days=1),datetime.min.time(),tz).astimezone(timezone.utc).replace(tzinfo=None)
        legacy=historical_charges(db,scope.partner_id,asset_id).filter(MobileChargingSession.ended_at>=begin,MobileChargingSession.ended_at<finish)
        if driver_id:legacy=legacy.filter(MobileChargingSession.user_id==scope.user_id,MobileChargingSession.driver_id==driver_id)
        if cutoff:legacy=legacy.filter(MobileChargingSession.created_at<=cutoff.astimezone(timezone.utc).replace(tzinfo=None))
        seen={item['session_id'] for item in items}
        for charge in legacy.limit(1001).all():
            if charge.id in seen:continue
            row=initial_receipt(db.get(FinancePartner,scope.partner_id),asset_id,charge)
            current=bool(driver_id and enrolled(db.get(FinanceAsset,asset_id),charge))
            view=receipt_view(row,current,current)
            view.update(started_at=charge.started_at.isoformat()+'Z',ended_at=charge.ended_at.isoformat()+'Z',duration_minutes=(charge.ended_at-charge.started_at).total_seconds()/60)
            items.append(view)
        if len(items)>1000:raise HTTPException(422,'Choose a shorter period or one vehicle')
    items.sort(key=lambda item:(item['local_date'],item.get('started_at') or '',item['session_id']),reverse=True)
    return dict(items=items,total=len(items),start=str(start),end=str(end))
