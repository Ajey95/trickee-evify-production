"""Provision local-only role logins and explicitly simulated history assignments.

Credentials go to a private local file, never stdout or source control. Optional
programme declarations are isolated under the existing synthetic-demo tenant.
"""
import argparse
import json
import secrets
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.models import User,Fleet,Driver,Vehicle
from app.models.finance import FinancePartner,FinanceMembership,FinanceAsset
from app.services.auth import hash_password


def seed(database, credentials, *, scenarios=False):
    target=Path(database).resolve(strict=True)
    if target.suffix not in {".sqlite",".db"}:
        raise ValueError("Only the isolated local showcase database is supported")
    engine=create_engine("sqlite:///"+target.as_posix(),hide_parameters=True)
    private=Path(credentials)
    saved=json.loads(private.read_text(encoding="utf-8-sig")) if private.exists() else {}
    accounts=saved.get("accounts",{})
    with Session(engine) as db:
        partner=db.get(FinancePartner,"showcase-isolated")
        if not partner or partner.name!="Trickee OEM showcase · isolated demo":
            raise ValueError("Publish into the dedicated showcase tenant first")
        assets=db.query(FinanceAsset).filter_by(partner_id=partner.id,source="provider-oem-history").order_by(FinanceAsset.external_asset_id).all()
        if len(assets)!=20 or any(not a.mapping.get("oem_history") for a in assets):
            raise ValueError("The actual 20-asset import must reconcile before provisioning logins")
        fleet=db.get(Fleet,"oem-showcase-fleet")
        if fleet is None:
            fleet=Fleet(id="oem-showcase-fleet",name="Isolated provider-history access",city="Demonstration")
            db.add(fleet);db.flush()
        def account(key,role,name,driver_id=None):
            info=accounts.get(key) or dict(email=f"{key}@showcase.example.com",password=secrets.token_urlsafe(24))
            info={**info,"email":f"{key}@showcase.example.com"}
            accounts[key]=info
            user=db.get(User,"showcase-"+key)
            if user is None:
                user=User(id="showcase-"+key,email=info["email"],full_name=name,role=role,driver_id=driver_id,password_hash=hash_password(info["password"]),auth_provider="password",fleet_id=fleet.id if driver_id else None)
                db.add(user);db.flush()
            if user.role!=role or user.driver_id!=driver_id:
                raise ValueError("A pre-existing account does not match the isolated demo identity")
            user.email=info["email"]
            return user
        admin=account("admin","trickee_admin","Showcase administrator")
        finance=account("finance","finance_partner","Showcase EMI member")
        if not db.query(FinanceMembership).filter_by(partner_id=partner.id,user_id=finance.id).first():
            db.add(FinanceMembership(partner_id=partner.id,user_id=finance.id,granted_by=admin.id))
        candidates=[a for a in assets if not a.mapping.get("oem_profile",{}).get("conflicts")]
        for i,asset in enumerate(candidates[:2],1):
            driver_id=f"oem-simulated-driver-{i}"
            driver=db.get(Driver,driver_id)
            if driver is None:
                driver=Driver(id=driver_id,driver_code=f"OEM-SIM-{i}",fleet_id=fleet.id,full_name=f"Simulated history viewer {i}")
                db.add(driver);db.flush()
            vehicle_id=f"oem-simulated-shell-{i}"
            if db.get(Vehicle,vehicle_id) is None:
                db.add(Vehicle(id=vehicle_id,fleet_id=fleet.id,vehicle_code=f"OEM-HISTORY-{i}",make="Historical access shell",model="No current driving authority",safety_hold_reason="historical_demo_no_operational_authority",safety_hold_at=datetime.utcnow(),safety_revision=1))
                db.flush()
            account(f"driver{i}","driver",f"Simulated history viewer {i}",driver_id)
            asset.operational_driver_id=driver_id;asset.operational_vehicle_id=vehicle_id
            asset.enrollment_active=True;asset.enrolled_at=datetime.utcnow()
            asset.driver_verified=False
            asset.mapping={**asset.mapping,"oem_history":{**asset.mapping["oem_history"],"simulated_driver_id":driver_id}}
        if scenarios:
            from scripts.seed_programmes_demo import stage,TENANT,OWNER
            if db.get(FinancePartner,TENANT) is None:
                stage(db,datetime.now().date())
            owner=db.get(User,OWNER)
            owner.email="programme-scenario@showcase.example.com"
            info=accounts.get("programme-scenario") or dict(email=owner.email,password=secrets.token_urlsafe(24))
            info={**info,"email":owner.email};accounts["programme-scenario"]=info
            owner.password_hash=hash_password(info["password"])
            if not db.query(FinanceMembership).filter_by(partner_id=TENANT,user_id=finance.id).first():
                db.add(FinanceMembership(partner_id=TENANT,user_id=finance.id,granted_by=admin.id))
        db.commit()
    private.parent.mkdir(parents=True,exist_ok=True)
    private.write_text(json.dumps(dict(accounts=accounts,secret_key=saved.get("secret_key") or secrets.token_urlsafe(48),database=str(target)),indent=2),encoding="utf-8")
    engine.dispose()
    return dict(accounts=len(accounts),provider_assets=20,assignment_basis="simulated viewers; original human attribution unverified",credentials="saved to the supplied private local file")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database",required=True);parser.add_argument("--credentials",required=True)
    parser.add_argument("--scenarios",action="store_true")
    args=parser.parse_args();print(json.dumps(seed(args.database,args.credentials,scenarios=args.scenarios)))
