from datetime import date
import copy
from app.models import User
from app.models.finance import FinanceAsset
from app.services.fleet_dataset import dataset_view
from test_fleet_dataset import fixture


def test_vehicle_name_reuses_finance_reference_without_changing_terms_or_history(db_session):
    fixture(db_session)
    asset=db_session.get(FinanceAsset,'a0');mapping=copy.deepcopy(asset.mapping)
    mapping['dealer_profile']['loan_estimate']={'assumed_model':'Euler HiLoad DV','source_url':'https://example.org/model-price','source_checked_on':'2026-12-09','interest_rate':'23','tenure':36}
    asset.mapping=mapping;db_session.commit();before=copy.deepcopy(asset.mapping)
    result=dataset_view(db_session,User(id='u',role='fleet_operator',fleet_id='mine'),date(2026,12,1),date(2026,12,1))
    assert result['vehicles'][0]['presentation']['vehicle_name_reference']=={'name':'Euler HiLoad DV','evidence_status':'assumed','source_url':'https://example.org/model-price','source_checked_on':'2026-12-09'}
    assert len(result['vehicles'])==1 and result['totals']['payout']=='190.00' and db_session.get(FinanceAsset,'a0').mapping==before
