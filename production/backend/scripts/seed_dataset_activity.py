"""Append an evidence-led revision to an existing isolated SQLite review database."""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.models import User
from app.services.source_vehicle_activity import load_sources
from app.services.vehicle_activity import instant
from app.services.finance_demo_alignment import stage

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--database',required=True);parser.add_argument('--source-dir',required=True);parser.add_argument('--reporting-at',required=True);args=parser.parse_args()
    path=Path(args.database).resolve(strict=True);reporting=instant(args.reporting_at)
    if path.suffix not in {'.sqlite','.db'} or reporting is None:raise ValueError('Existing local SQLite and an explicit aware reporting timestamp are required')
    source=load_sources(args.source_dir,cutoff=reporting)
    engine=create_engine('sqlite:///'+path.as_posix(),hide_parameters=True)
    with Session(engine) as db:
        admin=db.query(User).filter_by(role='trickee_admin',is_active=True).first()
        if not admin:raise ValueError('An existing active administrator is required')
        print(json.dumps(stage(db,admin,reporting_at=reporting,activity_source=source)))
    engine.dispose()
