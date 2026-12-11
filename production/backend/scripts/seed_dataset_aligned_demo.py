"""Repeatable local-only alignment of the existing isolated finance demonstration."""
import argparse,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.models import User
from app.services.finance_demo_alignment import stage

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--database',required=True);args=parser.parse_args();path=Path(args.database).resolve(strict=True)
    if path.suffix not in {'.sqlite','.db'}:raise ValueError('An existing local demo SQLite database is required')
    engine=create_engine('sqlite:///'+path.as_posix(),hide_parameters=True)
    with Session(engine) as db:
        admin=db.query(User).filter_by(role='trickee_admin',is_active=True).first()
        if not admin:raise ValueError('An existing administrator is required')
        print(stage(db,admin))
    engine.dispose()
