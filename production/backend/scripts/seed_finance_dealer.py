"""Build the isolated dealer demo from qualified history plus declared finance inputs."""
import argparse,copy,csv,io,sys
from calendar import monthrange
from datetime import datetime,date,time,timedelta,timezone
from decimal import Decimal
from pathlib import Path
from uuid import uuid5,NAMESPACE_URL
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.models import User
from app.models.finance import FinancePartner,FinanceAsset,FinanceDailyMetric,FinanceRideEarnings,FinanceMembership
from app.services.finance_demo import DEMO_USER_ID,DEALER_DEMO_PARTNER
from app.services.finance_emi import StatementCsv,import_statement,latest
from app.services.finance_ingest import digest
from app.services.finance_dealer_daily import demo_workday
from app.services.finance_dealer_seed import seed_cost_records,seed_chart_inputs
from app.services.finance_loan_estimate import VERSION,default_estimate

NAMES=['Asha R.','Ravi K.','Meena S.','Imran A.','Priya M.','Sandeep P.','Neha V.','Karthik R.','Lakshmi D.','Arjun N.','Divya S.','Rahul B.','Anita J.','Farhan K.','Kavya M.','Naveen R.','Pooja S.','Vijay T.','Rekha A.','Sanjay P.']
def key(value):return str(uuid5(NAMESPACE_URL,'dealer-demo:'+value))
def shifted(day,months):
    year,month=divmod(day.year*12+day.month-1+months,12)
    return date(year,month+1,min(day.day,monthrange(year,month+1)[1]))


def stage(db,today,admin):
    head=latest(db,DEALER_DEMO_PARTNER)
    reference=f'Dealer demo price-based EMI {VERSION} {today}'
    if head and head.summary.get('source_ref')==reference:
        seed_chart_inputs(db,today);db.commit();return {'status':'already_present'}
    sources=db.query(FinanceAsset).filter_by(partner_id='showcase-isolated',source='provider-oem-history').order_by(FinanceAsset.external_asset_id).all()
    if not sources:raise ValueError('Qualified provider history is required')
    company=db.get(FinancePartner,DEALER_DEMO_PARTNER)
    if not company:db.add(FinancePartner(id=DEALER_DEMO_PARTNER,name='Trickee Finance Demo',timezone='Asia/Kolkata'));db.flush()
    elif company.name!='Trickee Finance Demo':raise ValueError('Unexpected demo company identity')
    out=io.StringIO();writer=csv.writer(out)
    writer.writerow(['asset_id','account_ref','instalment_ref','due_date','currency','scheduled_amount','confirmed_paid','verification','receipt_ref','owner','follow_up_date'])
    for i,source in enumerate(sources):
        identity=key(source.id);asset=db.get(FinanceAsset,identity)
        if not asset:
            asset=FinanceAsset(id=identity,partner_id=DEALER_DEMO_PARTNER,source='dealer-demo-history',external_asset_id=source.external_asset_id,label=source.external_asset_id,driver_verified=False,enrollment_active=False,mapping={})
            db.add(asset);db.flush()
        mapping=copy.deepcopy(source.mapping);mapping.get('oem_history',{}).pop('simulated_driver_id',None)
        loan_estimate=default_estimate(mapping,assumed_on=str(today))
        if loan_estimate is None:raise ValueError('Add an explicit price assumption for this vehicle before seeding')
        amount=Decimal(loan_estimate['emi']);owner=['Riya','Akhil','Suresh'][i%3]
        payment_dates={};account=f'TF-{1001+i}'
        for offset in (-2,-1,0,1):
            period=shifted(today.replace(day=1),offset)
            due=period.replace(day=min(5+i%12,monthrange(period.year,period.month)[1]))
            state='reconciled';paid=amount
            if offset==0:
                category=i%10
                due=today-timedelta(days=2+category) if category<4 else today if category==4 else today+timedelta(days=2 if category==5 else 5 if category==6 else 0 if category==7 else -1 if category==8 else 1)
                paid=amount/Decimal(3) if category in (0,2) else ZERO if category!=7 else amount
                if category in (8,9):state='pending' if category==8 else 'disputed';paid=None
            elif offset==1:paid=ZERO
            elif offset==-1 and i==0:paid=amount/2
            ref=f'{account}-{period:%Y-%m}'
            if paid is not None:paid=paid.quantize(Decimal('.01'))
            if paid and paid>0:payment_dates[ref]=str(min(today,due+timedelta(days=1)))
            writer.writerow([identity,account,ref,due,'INR',amount,'' if paid is None else paid,state,f'DEMO-R-{ref}' if paid else '',owner,today+timedelta(days=i%3)])
        eligible_trips=8+i%5;braking=2+i%3;acceleration=1+i%4
        eligible=eligible_trips>=10 and braking<=3 and acceleration<=3
        profile=dict(provenance='declared_scenario',customer=NAMES[i%len(NAMES)],account_ref=account,payment_dates=payment_dates,
            scenario=dict(daily_goal=str(1500+i%4*100),daily_capacity_km='130',usable_kwh='8.4',soc='72',reserve='15',fuel_kg_per_km='0.145',grid_kg_per_kwh='0.72',sharing='active' if i%4 else 'not_shared',routes=[dict(name='City route',km=18,wh_per_km=70,minutes=48),dict(name='Mixed route',km=25,wh_per_km=90,minutes=58),dict(name='Long route',km=32,wh_per_km=105,minutes=72)],
                insurance=dict(current_premium='480.00',illustrative_premium='456.00' if eligible else '480.00',discount_pct='5' if eligible else '0',rule=dict(min_trips=10,max_braking=3,max_acceleration=3,discount_pct='5',version='demo-premium-v1'),status='Review required',basis='Declared demo premium policy',eligible_trips=eligible_trips,braking_events=braking,acceleration_events=acceleration),
                maintenance=dict(interval_days=60 if i%5==0 else 72,status='Service due' if i%5==0 else 'Scheduled',next_date=str(today+timedelta(days=0 if i%5==0 else 12)),last_service=str(today-timedelta(days=60)),service='Battery and brake inspection',history=[dict(date=str(today-timedelta(days=60)),work='Brake inspection',status='Completed'),dict(date=str(today-timedelta(days=90)),work='Scheduled service',status='Completed')]),
                rewards=dict(status='Eligible' if eligible else 'Review required',eligible_trips=8+i%5,benefit='Service benefit review',events=[dict(date=str(today-timedelta(days=2)),action='Qualifying trip recorded',reference=f'DEMO-TRIP-{i+1}')])) )
        profile['loan_estimate']=loan_estimate
        mapping['dealer_profile']=profile;asset.mapping=mapping
        old=db.query(FinanceDailyMetric).filter_by(asset_id=source.id,partner_id=source.partner_id).all()
        if not db.query(FinanceDailyMetric.id).filter_by(asset_id=identity).first():
            for row in old:db.add(FinanceDailyMetric(id=key(row.id),partner_id=DEALER_DEMO_PARTNER,asset_id=identity,local_date=row.local_date,version=row.version,input_hash=row.input_hash,payload=copy.deepcopy(row.payload),created_at=row.created_at))
        for n in range(60):
            day=today-timedelta(days=60-n);record_id=key(f'{identity}:{day}:v3')
            if db.get(FinanceRideEarnings,record_id):continue
            km=Decimal(65+(i*7+n*3)%60);gross=km*22;fees=km*3;payout=gross-fees;breakdown=demo_workday(account,day,km);
            if n==59:seed_cost_records(db,asset,breakdown,admin)
            cost=Decimal(breakdown['totals']['consumed_energy_cost'])+Decimal(breakdown['totals']['other_cost'])
            db.add(FinanceRideEarnings(id=record_id,partner_id=DEALER_DEMO_PARTNER,asset_id=identity,source='dealer-demo-v1',ride_id=f'{account}:{day}',revision=3,payload_hash=digest([str(day),str(km),str(payout),'receipts-v3']),completed_at=datetime.combine(day,time(13)),currency='INR',gross=gross,payout=payout,fees=fees,evidence_level='demo_scenario',source_reference='Declared dealer demonstration',raw_payload=dict(work_km=str(km),work_cost=str(cost),energy_kwh=str(sum(Decimal(t['consumed_energy_kwh']) for t in breakdown['trips'])),breakdown=breakdown,provenance='declared_scenario')))
    seed_chart_inputs(db,today)
    db.commit()
    users=db.query(User).filter((User.id==DEMO_USER_ID)|(User.email=='vabjashwanthreddy@gmail.com')).all()
    for user in users:
        if user.role=='finance_partner' and not db.query(FinanceMembership.id).filter_by(user_id=user.id,partner_id=DEALER_DEMO_PARTNER).first():db.add(FinanceMembership(user_id=user.id,partner_id=DEALER_DEMO_PARTNER,is_active=True,granted_by=admin.id))
    db.commit()
    payload=StatementCsv(partner_id=DEALER_DEMO_PARTNER,source_ref=reference,source_as_of=datetime.now(timezone.utc),revision_note='Declared price-based 23% annual reducing-balance repayment examples with synthetic receipts; imported vehicle history remains separate',expected_revision=head.id if head else None,provenance='declared_scenario',csv_text=out.getvalue())
    result=import_statement(db,admin,payload,apply=True)
    return dict(status='seeded',vehicles=len(sources),instalments=result['rows'],workdays=len(sources)*60)


ZERO=Decimal(0)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--database',required=True);args=p.parse_args()
    target=Path(args.database).resolve(strict=True)
    if target.suffix not in {'.sqlite','.db'}:raise ValueError('Local demo database required')
    engine=create_engine('sqlite:///'+target.as_posix(),hide_parameters=True)
    with Session(engine) as db:
        admin=db.query(User).filter_by(role='trickee_admin',is_active=True).first()
        if not admin:raise ValueError('An existing administrator is required')
        print(stage(db,datetime.now(timezone.utc).astimezone(__import__('zoneinfo').ZoneInfo('Asia/Kolkata')).date(),admin))
    engine.dispose()
