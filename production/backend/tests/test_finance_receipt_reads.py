from datetime import datetime
from decimal import Decimal
from sqlalchemy import create_mock_engine
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Session
from app.models.finance import FinanceRideEarnings, FinancePartner, FinanceAsset
from app.services.finance_receipt_reads import summary_receipts, fleet_receipts


def test_summary_preserves_money_inventory_unknowns_and_original_receipt(db_session):
    db_session.add(FinancePartner(id='p',name='Partner'))
    db_session.flush();db_session.add(FinanceAsset(id='a',partner_id='p',source='source',external_asset_id='vehicle'))
    db_session.flush()
    payload={'work_km':'0','work_cost':'0','energy_kwh':None,'alignment':{'observed_available':False},'breakdown':{'totals':{'payout':'0','consumed_energy_cost':None},'battery_ledger':{'closing_kwh':'2.5'},'charging':[{'cost':'5'}],'activity':{'coordinate_samples':[{'lat':12,'lng':77}]},'trips':[{'km':'1','moving_minutes':'3','recorded_path':[{'lat':12,'lng':77}]}]}}
    row=FinanceRideEarnings(id='r',partner_id='p',asset_id='a',source='source',ride_id='ride',payload_hash='h',completed_at=datetime(2026,12,2),payout=Decimal(0),source_reference='source',raw_payload=payload)
    db_session.add(row);db_session.commit()
    result=summary_receipts(db_session,db_session.query(FinanceRideEarnings)).one()
    assert result.payout==0 and result.raw_payload['energy_kwh'] is None
    assert result.raw_payload['breakdown']['totals']==payload['breakdown']['totals']
    assert result.raw_payload['breakdown']['battery_ledger']==payload['breakdown']['battery_ledger']
    assert result.raw_payload['breakdown']['charging']==payload['breakdown']['charging']
    assert result.raw_payload['_planning_trip']=={'km':'1','moving_minutes':'3'}
    financial=summary_receipts(db_session,db_session.query(FinanceRideEarnings),include_charging=False).one().raw_payload
    assert financial['breakdown']['totals']==payload['breakdown']['totals'] and 'charging' not in financial['breakdown']
    assert 'activity' not in result.raw_payload['breakdown'] and 'trips' not in result.raw_payload['breakdown']
    db_session.expire_all();assert db_session.get(FinanceRideEarnings,'r').raw_payload==payload


def test_postgres_projection_retains_scope_filter_and_full_detail_read():
    engine=create_mock_engine('postgresql://',executor=lambda *args:None)
    db=Session(bind=engine);query=db.query(FinanceRideEarnings).filter(FinanceRideEarnings.asset_id=='authorized-asset')
    for projected in [summary_receipts(db,query),fleet_receipts(db,query)]:
        sql=str(projected.statement.compile(dialect=postgresql.dialect()))
        assert 'LATERAL' in sql and 'WHERE finance_ride_earnings.asset_id =' in sql
        assert 'OFFSET' in sql  # Parse each receipt once before reading projected fields.
    assert fleet_receipts(db,query,include_activity=True) is query
    history=str(fleet_receipts(db,query,include_history=True).statement.compile(dialect=postgresql.dialect()))
    assert "'_history_intervals', receipt.doc#>'{breakdown,activity,states}'" in history
    assert "'_history_intervals'" not in str(fleet_receipts(db,query).statement.compile(dialect=postgresql.dialect()))
