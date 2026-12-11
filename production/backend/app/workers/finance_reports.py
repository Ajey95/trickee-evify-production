"""Run hourly with the scoped finance-report worker database credential.

No credentials or recipient addresses are logged. Provisioning/scheduling is an
explicit environment operation, not a web request or application startup task.
"""
import json
import os
import secrets
from sqlalchemy import create_engine,text
from sqlalchemy.orm import Session


def main():
    url=os.environ.get("REPORT_WORKER_DATABASE_URL")
    tenant=os.environ.get("REPORT_WORKER_TENANT")
    if not url or not tenant:
        raise ValueError("A dedicated report worker database and tenant are required")
    # Import models only after selecting the restricted worker DSN; never reuse an API signer.
    os.environ['DATABASE_URL']=url
    os.environ['SECRET_KEY']=secrets.token_urlsafe(48)
    from app.services.finance_reports import deliver_due
    engine=create_engine(url,hide_parameters=True,pool_pre_ping=True,pool_size=1,max_overflow=0)
    try:
        with Session(engine) as db:
            if engine.dialect.name=="postgresql":
                state=db.execute(text("SELECT current_database(),current_schema(),session_user,current_user")).one()
                expected=tuple(os.environ.get("REPORT_WORKER_EXPECTED_"+key) for key in ("DATABASE","SCHEMA","LOGIN"))
                if not all(expected) or tuple(state[:3])!=expected or state[2]!=state[3]:
                    raise ValueError("Report worker database/schema/login manifest does not match")
                if db.scalar(text("SELECT rolsuper OR rolbypassrls OR rolcreatedb OR rolcreaterole FROM pg_roles WHERE rolname=session_user")):
                    raise ValueError("Report worker must be a restricted LOGIN")
            results = deliver_due(db,partner_id=tenant)
            print(json.dumps({"processed": len(results), "statuses": [r["status"] for r in results]}))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
