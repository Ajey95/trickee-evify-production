"""Add labelled payment examples only to the existing LOCAL synthetic company."""
import argparse,csv,io,sys
from pathlib import Path
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.models import User
from app.models.finance import FinancePartner,FinanceAsset
from app.services.finance_emi import latest,StatementCsv,import_statement
from scripts.seed_programmes_demo import TENANT,ASSET


def seed(path):
    target=Path(path).resolve(strict=True)
    if target.suffix not in {".sqlite",".db"}:raise ValueError("Only the local demonstration database is supported")
    engine=create_engine("sqlite:///"+target.as_posix(),hide_parameters=True)
    try:
        with Session(engine) as db:
            partner=db.get(FinancePartner,TENANT)
            if not partner or partner.name!="Isolated programme simulation":raise ValueError("Stage the isolated programme company first")
            if latest(db,TENANT):return {"status":"already_present","tenant":TENANT}
            now=datetime.now(timezone.utc);today=now.astimezone(ZoneInfo(partner.timezone)).date()
            extra=[]
            for key,label in (("emi-demo-today","Due-today demonstration"),("emi-demo-soon","Upcoming-due demonstration")):
                asset=db.get(FinanceAsset,key)
                if asset is None:
                    asset=FinanceAsset(id=key,partner_id=TENANT,source="isolated-synthetic",external_asset_id=key,label=label)
                    db.add(asset)
                extra.append(asset)
            db.commit()
            stream=io.StringIO();writer=csv.writer(stream)
            writer.writerow(["asset_id","account_ref","instalment_ref","due_date","currency","scheduled_amount","confirmed_paid","verification","receipt_ref","owner","follow_up_date"])
            writer.writerow([ASSET,"SCENARIO-OVERDUE","example-1",today-timedelta(days=4),"INR","1000","200","reconciled","declared-example","Demo review team",today])
            writer.writerow([extra[0].id,"SCENARIO-TODAY","example-2",today,"INR","1200","0","reconciled","declared-example","Demo review team",today])
            writer.writerow([extra[1].id,"SCENARIO-UPCOMING","example-3",today+timedelta(days=3),"INR","1500","0","reconciled","declared-example","Demo review team",today+timedelta(days=1)])
            payload=StatementCsv(partner_id=TENANT,source_ref="DECLARED EXAMPLES - NOT LENDER OR BORROWER HISTORY",source_as_of=now,revision_note="Separate illustrative repayment cases; not imported OEM outcomes or private driver goals",provenance="declared_scenario",csv_text=stream.getvalue())
            result=import_statement(db,db.get(User,"demo-internal-reviewer"),payload,apply=True)
            return {"status":"seeded_declared_examples","tenant":TENANT,"rows":result["rows"]}
    finally:engine.dispose()


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--database",required=True)
    print(seed(p.parse_args().database))
