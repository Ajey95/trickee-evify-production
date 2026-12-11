import copy,csv,io
from datetime import datetime,date,timedelta,timezone
from decimal import Decimal as D
import pytest
from app.config import get_settings
from app.models import User
from app.models.finance import FinancePartner,FinanceAsset,FinanceIngestBatch,FinanceRideEarnings
from app.services.finance_access import FinanceScope
from app.services.finance_demo import DEALER_DEMO_PARTNER as PARTNER
from app.services.finance_emi import StatementCsv,import_statement,latest,attention,report_csv
from app.services.finance_loan_estimate import default_estimate
from app.services.finance_dealer import overview
from app.services.finance_forecast import emi_outlook,EmiForecastTerms
from scripts.seed_demo_repayments import stage
NOW=datetime(2026,12,11,8,tzinfo=timezone.utc)
BEFORE=NOW-timedelta(days=2)

@pytest.fixture
def examples(db_session,monkeypatch):
    cfg=get_settings();monkeypatch.setattr(cfg,'finance_enabled',True);monkeypatch.setattr(cfg,'environment','demo')
    db=db_session;admin=User(email='repayment@test.example',full_name='Demo',role='trickee_admin');db.add_all([admin,FinancePartner(id=PARTNER,name='Trickee Finance Demo',timezone='Asia/Kolkata')]);db.flush()
    assets=[];rows=[]
    for i,oem in enumerate(['jsa','jsa','piaggio','piaggio','piaggio','piaggio','euler','euler']):
        ref=f'TF-{1001+i}';mapping={'oem_profile':{'oem':oem,'vehicle_class':'Passenger','region':'Kanpur' if oem=='jsa' else 'Delhi'}};loan=default_estimate(mapping);mapping['dealer_profile']={'provenance':'declared_scenario','account_ref':ref,'loan_estimate':loan,'payment_dates':{}}
        a=FinanceAsset(partner_id=PARTNER,source='dealer-demo-history',external_asset_id=f'{oem}-{i}',mapping=mapping);db.add(a);db.flush();assets.append(a)
        for month in [10,11,12,1]:
            due=date(2027 if month==1 else 2026,month,15 if i==3 and month==12 else 5);paid=loan['emi'] if month in [10,11] else None if i<6 and month==12 else '0.00'
            r=dict(asset_id=a.id,vehicle_ref=a.external_asset_id,account_ref=ref,instalment_ref=f'{ref}-{due:%Y-%m}',due_date=str(due),currency='INR',scheduled_amount=loan['emi'],confirmed_paid=paid,verification='pending' if paid is None else 'reconciled',receipt_ref=f'DEMO-{ref}-{month}' if paid else '',owner='demo',follow_up_date='2026-12-02');rows.append(r)
            if paid:mapping['dealer_profile']['payment_dates'][r['instalment_ref']]=str(due+timedelta(days=1))
        a.mapping=copy.deepcopy(mapping)
        for n in range(10):
            day=NOW.date()-timedelta(days=n+1);db.add(FinanceRideEarnings(partner_id=PARTNER,asset_id=a.id,source='dealer-demo-v1',ride_id=f'{ref}-{day}',revision=1,payload_hash=f'{ref}-{day}',completed_at=datetime.combine(day,datetime.min.time()),created_at=BEFORE.replace(tzinfo=None),currency='INR',payout=1000,source_reference='Synthetic work',raw_payload={'work_km':'50','work_cost':'200','breakdown':{'totals':{'payout':'1000','charging_cash':'100','other_cost':'100','km':'50','trip_count':5}}}))
    db.commit();out=io.StringIO();w=csv.DictWriter(out,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    import_statement(db,admin,StatementCsv(partner_id=PARTNER,source_ref='Synthetic baseline',source_as_of=BEFORE,revision_note='Synthetic baseline',provenance='declared_scenario',csv_text=out.getvalue()),apply=True,now=BEFORE)
    return db,admin,assets

def test_six_scenarios_complete_immutable_idempotent_and_other_oems_unchanged(examples):
    db,admin,assets=examples;head=latest(db,PARTNER);old=copy.deepcopy(head.summary);mappings={a.id:copy.deepcopy(a.mapping) for a in assets};scope=FinanceScope(admin.id,PARTNER)
    before=[a for a in overview(db,scope,cutoff=NOW)['accounts'] if a['oem']=='euler']
    assert stage(db,admin,reporting_at=NOW)['status']=='seeded';new=latest(db,PARTNER)
    assert new.id!=head.id and new.summary['parent_revision']==head.id and len(new.summary['records'])==32 and not new.summary['unresolved_omissions']
    assert db.get(FinanceIngestBatch,head.id).summary==old and {a.id:a.mapping for a in assets}==mappings
    after=overview(db,scope,cutoff=NOW)['accounts'];assert before==[a for a in after if a['oem']=='euler']
    for oem,paid_count,never_count in [('jsa',1,1),('piaggio',2,2)]:
        accounts=[a for a in after if a['oem']==oem]
        assert sum(a['repayment_scenario']['kind']=='paid_history' for a in accounts)==paid_count
        assert sum(a['repayment_scenario']['kind']=='never_paid' for a in accounts)==never_count
        for a in accounts:
            emi=D(a['loan_estimate']['emi']);never=a['repayment_scenario']['kind']=='never_paid'
            assert a['repayment_scenario']['label']=='Synthetic demo payments'
            if never:assert a['repayment_scenario']['description']=='No payments in the recorded schedule'
            for r in a['payments']:
                future=r['due_date']>str(NOW.date());assert D(r['scheduled_amount'])==emi and r['verification']=='reconciled' and r['receipt_ref'].startswith('SYNTHETIC-DEMO-')
                assert D(r['confirmed_paid'])==(D(0) if never or future else emi)
                assert D(r['outstanding'])==(emi if never or future else D(0))
                if future:assert r['kind'] in ['future','due_soon']
            forecast=emi_outlook(a,a['days'],NOW.date(),EmiForecastTerms(reserved_funds='1000'),detailed=True)
            expected=sum((emi for p in a['payments'] if p['due_date']<forecast['due_date'] and (never or p['due_date']>str(NOW.date()))),D(0))
            assert D(forecast['earlier_instalments'])==expected and len({p['ref'] for p in forecast['prior_payments']})==len(forecast['prior_payments'])
    count=db.query(FinanceIngestBatch).count();snapshot=copy.deepcopy(new.summary)
    assert stage(db,admin,reporting_at=NOW)['status']=='already_present' and db.query(FinanceIngestBatch).count()==count and new.summary==snapshot

def test_fresh_zero_future_and_carried_evidence_keep_existing_verification_rules(examples):
    db,admin,assets=examples;old=latest(db,PARTNER);stage(db,admin,reporting_at=NOW);data=attention(db,PARTNER,cutoff=NOW)
    for r in data['records']:
        if r['asset_id'] in [a.id for a in assets[:6]]:
            if r['due_date']>str(NOW.date()):assert r['kind'] in ['future','due_soon']
            elif D(r['confirmed_paid'])==0:assert r['kind']=='overdue' and r['outstanding']==r['scheduled_amount']
            else:assert D(r['outstanding'])==0
        else:
            assert r['source_as_of']==old.summary['source_as_of'] and r['source_ref']=='Synthetic baseline'
            if r['confirmed_paid']=='0.00':assert r['kind']=='verification' and r['source_stale']
    assert len(list(csv.DictReader(io.StringIO(report_csv(data)))))==32

def test_production_and_lender_head_rejected_without_writes(examples,monkeypatch):
    db,admin,assets=examples;count=db.query(FinanceIngestBatch).count();monkeypatch.setattr(get_settings(),'environment','production')
    with pytest.raises(ValueError):stage(db,admin,reporting_at=NOW)
    assert db.query(FinanceIngestBatch).count()==count
    monkeypatch.setattr(get_settings(),'environment','demo');head=latest(db,PARTNER);head.summary={**head.summary,'provenance':'lender_statement'};db.commit()
    with pytest.raises(ValueError):stage(db,admin,reporting_at=NOW)
    assert db.query(FinanceIngestBatch).count()==count


def test_exact_import_retry_and_historical_cutoff_preserve_statement_identity(examples,monkeypatch):
    import scripts.seed_demo_repayments as seeder
    db,admin,assets=examples;scope=FinanceScope(admin.id,PARTNER)
    historical=overview(db,scope,cutoff=BEFORE+timedelta(seconds=1))
    captured={}
    def capture(*args,**kwargs):
        captured.update(args=args,kwargs=kwargs)
        return import_statement(*args,**kwargs)
    monkeypatch.setattr(seeder,'import_statement',capture)
    seeded=stage(db,admin,reporting_at=NOW)
    retry=import_statement(*captured['args'],**captured['kwargs'])
    assert retry['idempotent'] and retry['revision']==seeded['revision']
    assert db.query(FinanceIngestBatch).count()==2
    assert overview(db,scope,cutoff=BEFORE+timedelta(seconds=1))==historical
