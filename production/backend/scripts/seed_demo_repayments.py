"""Repair six synthetic repayment examples; append one complete immutable local statement."""
import argparse,copy,csv,io,sys
from datetime import datetime,date,timezone
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.config import get_settings
from app.models import User
from app.models.finance import FinanceAsset,FinancePartner
from app.services.finance_demo import DEALER_DEMO_PARTNER as PARTNER
from app.services.finance_emi import StatementCsv,Instalment,import_statement,latest
from app.services.finance_loan_estimate import LoanTerms,calculate
VERSION='repayment-examples-v1'


def stage(db,admin,*,reporting_at=None):
    if get_settings().environment.lower() not in {'demo','development','test'} or db.get_bind().dialect.name!='sqlite':
        raise ValueError('Only an isolated local SQLite demonstration may be changed')
    company=db.get(FinancePartner,PARTNER);head=latest(db,PARTNER)
    if not company or company.name!='Trickee Finance Demo' or not head or head.summary.get('provenance')!='declared_scenario':
        raise ValueError('Existing isolated synthetic dealer statements are required; never replace lender records')
    if head.summary.get('unresolved_omissions'):raise ValueError('Resolve existing omissions before repairing the examples')
    reporting_at=reporting_at or datetime.now(timezone.utc)
    if reporting_at.tzinfo is None:raise ValueError('Use an explicit reporting timezone')
    today=reporting_at.astimezone(ZoneInfo(company.timezone)).date()
    if (today.year,today.month)!=(2026,12):raise ValueError('This correction is for the recorded December2026 examples')
    rows=copy.deepcopy(head.summary['records']);assets=db.query(FinanceAsset).filter_by(partner_id=PARTNER,data_tag='finance').all()
    if {a.id for a in assets}!={r['asset_id'] for r in rows}:raise ValueError('A complete existing statement is required')
    examples=copy.deepcopy(head.summary.get('demo_repayment_examples',{}));selected=[]
    for oem,expected,paid_count in [('jsa',2,1),('piaggio',4,2)]:
        group=sorted([a for a in assets if a.mapping.get('oem_profile',{}).get('oem')==oem],key=lambda a:a.external_asset_id)
        if len(group)!=expected:raise ValueError(f'Expected exactly {expected} isolated {oem} vehicles')
        for index,asset in enumerate(group):
            profile=asset.mapping.get('dealer_profile',{})
            if asset.source!='dealer-demo-history' or profile.get('provenance')!='declared_scenario':raise ValueError('Only declared dealer demo assets may be changed')
            loan=profile['loan_estimate'];terms=LoanTerms.model_validate(loan['terms']);emi=calculate(terms)['emi']
            if loan['emi']!=emi or terms.annual_rate!=23 or terms.months!=36 or terms.down_payment!=(Decimal(loan['on_road'])*Decimal('.2')).quantize(Decimal('.01')):
                raise ValueError('Preserve the established model price,23percent,36months and20percent down assumptions')
            never=index>=paid_count;dates={};bills=[r for r in rows if r['asset_id']==asset.id]
            if not bills:raise ValueError('A recorded repayment schedule is required')
            for row in bills:
                due=date.fromisoformat(row['due_date']);paid=not never and due<=today
                old_date=(examples.get(asset.id,{}).get('payment_dates') or profile.get('payment_dates',{})).get(row['instalment_ref'])
                old_paid=row['confirmed_paid'];row.update(scheduled_amount=emi,confirmed_paid=emi if paid else '0.00',verification='reconciled',follow_up_date=None,receipt_ref=f"SYNTHETIC-DEMO-{'PAID' if paid else 'ZERO'}-{today:%Y%m%d}-{row['instalment_ref']}")
                if paid:dates[row['instalment_ref']]=old_date if old_date and old_paid==emi and date.fromisoformat(old_date)<=today else str(today)
            examples[asset.id]=dict(version=VERSION,kind='never_paid' if never else 'paid_history',label='Synthetic demo payments',description='No payments in the recorded schedule' if never else 'Recorded EMIs due to date fully paid',reporting_date=str(today),recorded_start=min(r['due_date'] for r in bills),recorded_end=max(r['due_date'] for r in bills),payment_dates=dates)
            selected.append(asset.id)
    if rows==head.summary['records'] and examples==head.summary.get('demo_repayment_examples'):
        return dict(status='already_present',revision=head.id,accounts=len(selected),instalments=len(rows),reporting_date=str(today))
    out=io.StringIO();writer=csv.DictWriter(out,fieldnames=list(Instalment.model_fields));writer.writeheader();writer.writerows(rows)
    result=import_statement(db,admin,StatementCsv(partner_id=PARTNER,source_ref=f'Synthetic demo JSA/Piaggio {VERSION} as of {today}',source_as_of=reporting_at,revision_note='Synthetic demo correction: JSA1paid/1no-payments; Piaggio2paid/2no-payments in recorded schedules. Other manufacturers carried forward unchanged with their original evidence dates. All receipt references are synthetic; no real loan history inferred.',expected_revision=head.id,provenance='declared_scenario',csv_text=out.getvalue()),apply=True,now=reporting_at,demo_examples=examples)
    return dict(status='seeded',revision=result['revision'],previous_revision=head.id,accounts=len(selected),instalments=result['rows'],reporting_date=str(today))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--database',required=True);args=p.parse_args();target=Path(args.database).resolve(strict=True)
    if target.suffix not in {'.sqlite','.db'}:raise ValueError('An existing local demo SQLite database is required')
    engine=create_engine('sqlite:///'+target.as_posix(),hide_parameters=True)
    with Session(engine) as db:
        admin=db.query(User).filter_by(role='trickee_admin',is_active=True).first()
        if not admin:raise ValueError('An existing administrator is required')
        print(stage(db,admin))
    engine.dispose()
