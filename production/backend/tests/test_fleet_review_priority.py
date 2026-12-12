import pytest
from app.services.fleet_dataset import review_priority


def plan(soc):
    return dict(status='available',planning_soc=soc,reserve_pct='15.00',source='seeded_inventory',as_of='2026-12-06T18:29:00+00:00')


@pytest.mark.parametrize('soc,flags,expected',[(0,[],'critical'),('14.99',[],'critical'),(15,[],'high'),('24.99',[],'high'),(25,[],'low'),(25,['source gap'],'medium'),(100,[],'low'),(None,['source gap'],'unknown'),(-1,[],'unknown'),(101,[],'unknown'),('NaN',[],'unknown')])
def test_review_uses_shared_planning_soc_and_reserve_without_fabricating_condition(soc,flags,expected):
    result=review_priority(plan(soc),flags)
    assert result['level']==expected and result['evidence_status']=='estimated' and result['decision_authorized'] is False
    assert result['as_of']=='2026-12-06T18:29:00+00:00' and result['planning_soc']==soc


def test_unavailable_or_undated_plans_are_unknown_and_source_flags_are_not_critical():
    assert review_priority({**plan(0),'status':'unavailable'},[])['level']=='unknown'
    assert review_priority({**plan(0),'as_of':None},[])['level']=='unknown'
    assert review_priority({**plan(70),'source':'soc_ensemble'},['profile conflict'])['level']=='medium'
    assert review_priority({**plan(70),'source':'soc_ensemble'},[])['evidence_status']=='calculated'
    assert review_priority({**plan(70),'source':'measured_bms'},[])['soc_evidence_status']=='provider_recorded'


def test_scoped_dataset_exposes_priority_from_the_same_plan_and_keeps_financial_totals(db_session):
    from datetime import date
    from app.models import User
    from app.services.fleet_dataset import dataset_view
    from test_fleet_dataset import fixture
    fixture(db_session)
    result=dataset_view(db_session,User(id='u',role='fleet_operator',fleet_id='mine'),date(2026,12,1),date(2026,12,1))
    presentation=result['vehicles'][0]['presentation'];priority=presentation['review_priority']
    assert len(result['vehicles'])==1 and result['totals']['payout']=='190.00'
    assert priority['planning_soc']==presentation['energy_plan']['planning_soc'] and priority['as_of']==presentation['energy_plan']['as_of']
