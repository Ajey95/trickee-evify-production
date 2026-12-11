from datetime import date,datetime,timedelta
import copy
from app.models import User
from app.models.finance import FinanceAsset,FinancePartner,FinanceMembership,FinanceDailyMetric,FinanceReportDelivery
from app.services.finance_dealer_charts import cash_scenario
from app.services.finance_reports import configure_subscription,deliver_due,subscription_view
from test_finance_reports import report_env


def cash_inputs():
    return dict(declared_on='2026-12-10',currency='INR',opening_cash='500',settlement_delay_days=0)


def workdays():
    return [dict(date='2026-12-09',summary=dict(payout='1000',charging_cash='100',other_cost='50'))]


def test_cash_missing_legacy_totals_does_not_crash_the_overview():
    assert cash_scenario([dict(date='2026-12-09',summary=None)],[],date(2026,12,10),cash_inputs()) is None


def test_opening_cash_must_match_the_date_and_currency_of_the_projection():
    assert cash_scenario(workdays(),[],date(2026,12,11),cash_inputs()) is None
    assert cash_scenario(workdays(),[],date(2026,12,10),dict(cash_inputs(),currency='USD')) is None


def test_unknown_or_foreign_currency_emi_cannot_produce_covered_cash():
    for payments in ([],[dict(currency='USD',outstanding='1500',due_date='2026-12-10')]):
        result=cash_scenario(workdays(),payments,date(2026,12,10),cash_inputs())
        assert result['state']=='needs_review' and result['rows'][0]['closing'] is None


def test_worker_readiness_is_unknown_to_the_separate_web_process(report_env,monkeypatch):
    from app.config import get_settings
    db,user,partner,_=report_env
    monkeypatch.setattr(get_settings(),'resend_api_key','web-process-key')
    monkeypatch.setattr(get_settings(),'report_from_email','web@example.test')
    result=subscription_view(db,user,partner.id)
    assert result['sender_readiness']=='unknown' and result['provider_configured'] is None


def test_transport_change_and_legacy_retry_require_review(report_env,monkeypatch):
    from app.config import get_settings
    db,user,partner,_=report_env
    configure_subscription(db,user,partner.id,True,'daily');db.commit()
    monkeypatch.setattr(get_settings(),'report_email_provider','gmail')
    now=datetime(2026,12,10,7);calls=[]
    def rejected(payload,key):calls.append(payload);return {'email_status':'send_failed'}
    assert deliver_due(db,now=now,sender=rejected)==[{'status':'retry'}]
    monkeypatch.setattr(get_settings(),'report_email_provider','resend')
    assert deliver_due(db,now=now+timedelta(minutes=16),sender=rejected)==[{'status':'review_required'}]
    assert len(calls)==1
    db.add(FinanceReportDelivery(partner_id=partner.id,user_id=user.id,period_key='daily:2026-12-10',provider_key='pre-upgrade',status='retry',attempts=1,first_attempt_at=now+timedelta(days=1)-timedelta(hours=1),retry_after=now+timedelta(days=1)-timedelta(minutes=1)));db.commit()
    user.email='changed@example.test';db.commit()
    assert deliver_due(db,now=now+timedelta(days=1),sender=rejected)==[{'status':'review_required'}]
    assert len(calls)==1


def test_bounded_worker_progresses_past_previously_sent_members(report_env):
    db,user,partner,_=report_env
    for index in range(3):
        member=User(id=f'fair-{index}',email=f'fair-{index}@example.test',full_name='Member',role='finance_partner')
        db.add(member);db.flush();db.add(FinanceMembership(partner_id=partner.id,user_id=member.id));db.flush()
        configure_subscription(db,member,partner.id,True,'daily')
    db.commit();sent=[]
    def sender(payload,key):sent.append(payload['to'][0]);return {'email_status':'sent'}
    for _ in range(3):deliver_due(db,now=datetime(2026,12,10,7),sender=sender,limit=1)
    assert len(set(sent))==3


def test_v6_metrics_remain_usable_without_fabricated_gap_histograms(db_session):
    from app.services.oem_analytics import portfolio_history,project_history
    from app.services.finance_access import FinanceScope
    db=db_session;partner=FinancePartner(name='Legacy');db.add(partner);db.flush()
    asset=FinanceAsset(partner_id=partner.id,source='history',external_asset_id='old',mapping={'oem_history':{'projection_version':'oem-v1:old','as_of':'2026-11-02T00:00:00Z'}});db.add(asset);db.flush()
    signals=[dict(at=f'2026-11-01T00:0{i}:00Z',value=10+i,reason=None,observation_key=str(i)) for i in range(2)]
    payload=project_history({'odometer_km':signals},'UTC','2026-11-02T00:00:00Z','old')['2026-11-01']
    payload['calculation_version']='oem-analytics-v6'
    for cadence in payload['cadence'].values():cadence.pop('gap_bins',None);cadence.pop('interval_count',None)
    db.add(FinanceDailyMetric(partner_id=partner.id,asset_id=asset.id,local_date=date(2026,11,1),version='oem-v1:old',input_hash='old',payload=payload));db.commit()
    result=portfolio_history(db,FinanceScope('admin',partner.id,True),date(2026,11,1),date(2026,11,1),include_series=True)
    assert result['distance_km']==1
    assert result['assets'][0]['cadence']['odometer_km']['gap_bins'] is None


def test_dealer_history_sync_copies_rows_even_when_mapping_already_names_new_version(db_session):
    from app.services.finance_dealer_seed import seed_chart_inputs
    db=db_session;db.add_all([FinancePartner(id='showcase-isolated',name='Source'),FinancePartner(id='dealer-finance-demo',name='Demo')]);db.flush()
    history={'projection_version':'oem-v1:new','as_of':'2026-12-09T00:00:00Z'}
    source=FinanceAsset(partner_id='showcase-isolated',source='provider-oem-history',external_asset_id='vehicle',mapping={'oem_history':history})
    clone=FinanceAsset(partner_id='dealer-finance-demo',source='history',external_asset_id='vehicle',mapping={'oem_history':history,'dealer_profile':{'provenance':'declared_scenario','scenario':{}}})
    db.add_all([source,clone]);db.flush()
    db.add(FinanceDailyMetric(partner_id=source.partner_id,asset_id=source.id,local_date=date(2026,12,8),version='oem-v1:new:20261209',input_hash='x',payload={'calculation_version':'oem-analytics-v7'}));db.commit()
    seed_chart_inputs(db,date(2026,12,10));db.commit();seed_chart_inputs(db,date(2026,12,10));db.commit()
    assert db.query(FinanceDailyMetric).filter_by(asset_id=clone.id).count()==1
