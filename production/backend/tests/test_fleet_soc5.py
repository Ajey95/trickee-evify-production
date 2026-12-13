import pytest
from fastapi import HTTPException
from app.models import Fleet,Vehicle,User
from app.models.finance import FinancePartner,FinanceAsset
from app.routers import soc5

def setup(db,monkeypatch):
 from app.config import get_settings
 monkeypatch.setattr(get_settings(),'finance_enabled',True)
 db.add_all([Fleet(id='mine',name='Mine',city='Surat'),Fleet(id='other',name='Other',city='Surat'),FinancePartner(id='dealer-finance-demo',name='Finance')]);db.flush()
 db.add_all([Vehicle(id='linked',fleet_id='mine',vehicle_code='Dataset'),Vehicle(id='live',fleet_id='mine',vehicle_code='Live'),User(id='fleet-user',email='fleet@example.test',full_name='Fleet',role='fleet_operator',fleet_id='mine',is_active=True)]);db.flush()
 db.add(FinanceAsset(id='canonical',partner_id='dealer-finance-demo',source='dealer-demo-history',external_asset_id='provider-id',operational_vehicle_id='linked'));db.commit()
 calls=[]
 def internal(path,params,body=None):
  calls.append((path,params,body));return {'status':'ok','forecasts':[{'mode':'archived_replay','lead':{'status':'ok','predicted_soc':61.62}}],'measurements':[]}
 monkeypatch.setattr(soc5,'internal',internal)
 return db.get(User,'fleet-user'),calls

def test_fleet_model_read_uses_canonical_account_not_the_dataset_shell(db_session,monkeypatch):
 user,calls=setup(db_session,monkeypatch)
 result=soc5.vehicle_view('linked',db=db_session,user=user)
 assert calls==[('/v1/vehicle',{'tenant':'dealer-finance-demo','vehicle':'canonical','comparison':'false'},None)]
 assert result['data']['forecasts'][0]['lead']['predicted_soc']==61.62
 assert not db_session.new and not db_session.dirty
 calls.clear();soc5.vehicle_view('live',db=db_session,user=user)
 assert calls[0][1]['tenant']=='fleet:mine' and calls[0][1]['vehicle']=='live'

@pytest.mark.parametrize('condition',['other-fleet','driver','deleted','inactive-company'])
def test_fleet_model_scope_denial_never_reads_the_model(db_session,monkeypatch,condition):
 user,calls=setup(db_session,monkeypatch)
 if condition=='other-fleet':user.fleet_id='other'
 elif condition=='driver':user.role='driver'
 elif condition=='deleted':
  from datetime import datetime
  db_session.get(Vehicle,'linked').deleted_at=datetime(2026,12,12)
 else:db_session.get(FinancePartner,'dealer-finance-demo').is_active=False
 db_session.commit()
 with pytest.raises(HTTPException):soc5.vehicle_view('linked',db=db_session,user=user)
 assert not calls

def test_ambiguous_account_and_comparison_requests_never_read_the_model(db_session,monkeypatch):
 user,calls=setup(db_session,monkeypatch)
 with pytest.raises(HTTPException):soc5.vehicle_view('linked',comparison=True,db=db_session,user=user)
 db_session.add(FinanceAsset(id='duplicate',partner_id='dealer-finance-demo',source='dealer-demo-history',external_asset_id='another',operational_vehicle_id='linked'));db_session.commit()
 with pytest.raises(HTTPException) as error:soc5.vehicle_view('linked',db=db_session,user=user)
 assert error.value.status_code==409 and not calls


def test_fleet_evaluation_retains_the_canonical_finance_workspace(db_session,monkeypatch):
 user,calls=setup(db_session,monkeypatch)
 user.role='trickee_admin';db_session.commit()
 soc5.vehicle_metrics('linked',mode='archived_replay',db=db_session,user=user)
 assert calls==[('/v1/metrics',{'tenant':'dealer-finance-demo','mode':'archived_replay'},None)]
 assert not db_session.new and not db_session.dirty
 calls.clear();soc5.vehicle_view('linked',comparison=True,db=db_session,user=user)
 assert calls[0][1]['comparison']=='true'


@pytest.mark.parametrize('condition',['fleet-operator','missing-vehicle','inactive-company','ambiguous-link'])
def test_evaluation_denials_never_read_the_model(db_session,monkeypatch,condition):
 user,calls=setup(db_session,monkeypatch)
 if condition!='fleet-operator':user.role='trickee_admin'
 vehicle='missing' if condition=='missing-vehicle' else 'linked'
 if condition=='inactive-company':db_session.get(FinancePartner,'dealer-finance-demo').is_active=False
 if condition=='ambiguous-link':db_session.add(FinanceAsset(id='duplicate',partner_id='dealer-finance-demo',source='dealer-demo-history',external_asset_id='another',operational_vehicle_id='linked'))
 db_session.commit()
 with pytest.raises(HTTPException):soc5.vehicle_metrics(vehicle,db=db_session,user=user)
 assert not calls
