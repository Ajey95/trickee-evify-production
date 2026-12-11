import pytest
from fastapi import HTTPException
from app.models import Fleet,Vehicle,User
from app.models.finance import FinancePartner,FinanceAsset
from app.services.finance_access import require_finance_scope,fleet_partner_allowed
from app.config import get_settings

def setup(db,monkeypatch):
 monkeypatch.setattr(get_settings(),'finance_enabled',True)
 db.add_all([Fleet(id='mine',name='Mine',city='Kochi'),Fleet(id='other',name='Other',city='Kochi'),FinancePartner(id='dealer-finance-demo',name='Trickee Finance Demo'),FinancePartner(id='private-lender',name='Other lender')]);db.flush()
 v=Vehicle(id='owned',fleet_id='mine',vehicle_code='OWN');db.add(v);db.flush();db.add(FinanceAsset(id='a',partner_id='dealer-finance-demo',source='dealer-demo-history',external_asset_id='known',operational_vehicle_id=v.id));db.commit()
 return User(id='fleet-user',role='fleet_operator',fleet_id='mine',is_active=True,auth_provider='google')

def test_fleet_can_read_own_complete_demo_company_and_no_other_partner(db_session,monkeypatch):
 u=setup(db_session,monkeypatch);assert require_finance_scope(db_session,u,'dealer-finance-demo').partner_id=='dealer-finance-demo'
 for partner in ['private-lender','absent']:
  with pytest.raises(HTTPException):require_finance_scope(db_session,u,partner)

def test_partial_foreign_deleted_or_revoked_fleet_is_denied(db_session,monkeypatch):
 u=setup(db_session,monkeypatch);v=Vehicle(id='foreign',fleet_id='other',vehicle_code='OTHER');db_session.add(v);db_session.flush();db_session.add(FinanceAsset(id='foreign-a',partner_id='dealer-finance-demo',source='dealer-demo-history',external_asset_id='foreign',operational_vehicle_id=v.id));db_session.commit()
 assert not fleet_partner_allowed(db_session,u,'dealer-finance-demo')
 with pytest.raises(HTTPException):require_finance_scope(db_session,u,'dealer-finance-demo')

def test_driver_and_deactivated_operator_have_no_finance_access(db_session,monkeypatch):
 u=setup(db_session,monkeypatch)
 for role,active in [('driver',True),('fleet_operator',False)]:
  u.role=role;u.is_active=active
  with pytest.raises(HTTPException):require_finance_scope(db_session,u,'dealer-finance-demo')


def test_deleted_vehicle_revokes_fleet_finance_scope(db_session,monkeypatch):
 from datetime import datetime
 u=setup(db_session,monkeypatch);v=db_session.get(Vehicle,'owned');v.deleted_at=datetime.utcnow();db_session.commit()
 assert not fleet_partner_allowed(db_session,u,'dealer-finance-demo')
 with pytest.raises(HTTPException):require_finance_scope(db_session,u,'dealer-finance-demo')
