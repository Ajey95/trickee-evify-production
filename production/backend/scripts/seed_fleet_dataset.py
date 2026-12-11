"""Link existing aligned demo records to isolated historical fleet shells, idempotently."""
from pathlib import Path
import argparse,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.models import Fleet,Vehicle
from app.models.finance import FinanceAsset,FinancePartner

FLEET='dataset-fleet-demo'

def seed(db):
    company=db.get(FinancePartner,'dealer-finance-demo')
    if not company or company.name!='Trickee Finance Demo':raise ValueError('Expected isolated dealer demonstration')
    assets=db.query(FinanceAsset).filter_by(partner_id=company.id,source='dealer-demo-history').all()
    if not assets:raise ValueError('Aligned finance dataset must be seeded first')
    fleet=db.get(Fleet,FLEET)
    if fleet and fleet.name!='Dataset fleet demonstration':raise ValueError('Unexpected fleet identity')
    if not fleet:db.add(Fleet(id=FLEET,name='Dataset fleet demonstration',city='Historical dataset; locations unverified'));db.flush()
    for a in assets:
        identity='df-'+a.external_asset_id
        if a.operational_vehicle_id and a.operational_vehicle_id!=identity:raise ValueError('Preserve existing asset vehicle binding')
        v=db.get(Vehicle,identity)
        if v and v.fleet_id!=FLEET:raise ValueError('Vehicle belongs to another fleet')
        if not v:
            db.add(Vehicle(id=identity,fleet_id=FLEET,vehicle_code='DATASET-'+a.external_asset_id,make=a.mapping.get('oem_profile',{}).get('oem','Unknown'),model='Historical dataset shell'))
            db.flush()
        a.operational_vehicle_id=identity
    db.commit()
    return dict(fleet_id=FLEET,linked_vehicles=len(assets),telemetry_inserted=0)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--database',required=True);args=p.parse_args()
    target=Path(args.database).resolve(strict=True)
    if target.suffix not in {'.sqlite','.db'}:raise ValueError('Local SQLite demonstration required')
    with Session(create_engine('sqlite:///'+target.as_posix())) as db:print(seed(db))
