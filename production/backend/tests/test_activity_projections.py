from datetime import date
from decimal import Decimal
import copy
import pytest
from fastapi import HTTPException,Response
from app.models import User
from app.models.finance import FinanceRideEarnings
from app.services.activity_ledger_views import inventory_context,chart_projection,impact_projection
from app.services.charging_costing import complete_cost_snapshot
from test_fleet_dataset import fixture


def test_inventory_carries_dated_stock_and_uses_weighted_consumption():
    days=[dict(date='2026-12-01',totals={'km':'10'},battery_ledger={'net_consumed_kwh':'1','usable_kwh':'8','closing_kwh':'3'}),dict(date='2026-12-02',totals={'km':'30'},battery_ledger={'net_consumed_kwh':'2','usable_kwh':'8','closing_kwh':'4'})]
    result=inventory_context(days,{})
    assert Decimal(result['wh_per_km'])==75 and Decimal(result['baseline_soc'])==50
    assert result['baseline_at'].startswith('2026-12-02')
    assert inventory_context([],{})['baseline_soc'] is None


def test_finance_route_outlook_uses_the_same_inventory_as_fleet_and_no_unconfirmed_place_names():
    from datetime import datetime,timezone
    from app.services.activity_ledger_views import work_energy_outlook
    from app.services.soc_energy_planning import calculate_plan
    days=[dict(date='2026-12-01',km='10',summary={'km':'10','trip_count':2},planning_speed_kmh='20',battery_ledger={'net_consumed_kwh':'1','usable_kwh':'8','closing_kwh':'3'}),dict(date='2026-12-02',km='30',summary={'km':'30','trip_count':2},planning_speed_kmh='20',battery_ledger={'net_consumed_kwh':'2','usable_kwh':'8','closing_kwh':'4'})]
    now=datetime(2026,12,11,tzinfo=timezone.utc);result=work_energy_outlook(days,{},now)
    context=inventory_context([{**d,'totals':d['summary']} for d in days],{})
    assert result['soc']==50 and result['energy_plan']['range_km']==calculate_plan(context,{},0,15,now)['range_km']
    assert all(r['wh_per_km']==75 and r['evidence_status']=='estimated' for r in result['routes'])
    assert [r['name'] for r in result['routes']]==['Short work leg','Typical work leg','Long work leg']
    assert result['energy_plan']['as_of'].startswith('2026-12-02')


def test_revision_reporting_clock_is_explicit_and_does_not_override_replay(db_session):
    from app.services.activity_reporting import reporting_cutoff
    from app.models.finance import FinanceAsset,FinancePartner
    from datetime import datetime,timezone
    db_session.add(FinancePartner(id='dealer-finance-demo',name='Finance'));db_session.flush()
    db_session.add(FinanceAsset(partner_id='dealer-finance-demo',source='dealer-demo-history',external_asset_id='one',mapping={'dealer_profile':{'work_alignment':{'version':'dataset-activity-v2','recorded_at':'2026-12-11T18:00:00+05:30'}}}));db_session.commit()
    assert reporting_cutoff(db_session,'dealer-finance-demo').isoformat()=='2026-12-11T18:00:00+05:30'
    replay=datetime(2026,11,1,tzinfo=timezone.utc)
    assert reporting_cutoff(db_session,'dealer-finance-demo',replay)==replay
    assert reporting_cutoff(db_session,'other')>replay


def test_scoped_activity_and_trip_routes_preserve_samples_without_borrower_data(db_session):
    from app.routers.fleet import fleet_activity
    fixture(db_session)
    row=db_session.query(FinanceRideEarnings).filter_by(asset_id='a0',revision=2).one()
    raw=copy.deepcopy(row.raw_payload)
    raw['breakdown'].update(date='2026-12-01',version='dataset-activity-v2',activity={'coordinate_samples':[],'states':[],'movements':[]})
    raw['breakdown']['trips'][0].update(reference='owned',recorded_path=[{'lat':1,'lng':2,'observed_at':'2026-12-01T00:00:00Z','source_reference':'file:1'}],origin={'latitude':1,'longitude':2},destination={'latitude':2,'longitude':3})
    row.raw_payload=raw;db_session.commit();user=User(id='u',role='fleet_operator',fleet_id='mine')
    result=fleet_activity('v0',date(2026,12,1),Response(),'owned',db_session,user)['data']
    assert result['source']=='provider_coordinate_samples' and result['path'][0]['source_reference']=='file:1'
    assert 'SECRET' not in str(result) and 'PRIVATE' not in str(result)
    for vehicle,trip in [('v1','owned'),('v0','foreign')]:
        with pytest.raises(HTTPException) as e:fleet_activity(vehicle,date(2026,12,1),Response(),trip,db_session,user)
        assert e.value.status_code==404


def test_chart_and_impact_are_exact_projections_and_do_not_invent_accuracy():
    day=dict(date='2026-12-01',aligned_km='10',payout='190',operating_net='160',charging_cash='9',trips=[dict(km='10',moving_minutes=30,starting_battery_kwh=4,ending_battery_kwh=3)],charges=[],battery_ledger={'usable_kwh':8,'closing_kwh':3,'net_consumed_kwh':1},calculated={'travel_minutes':30,'turnaround_minutes':4},activity={'coordinate_count':0,'minutes':{'unobserved':1440}})
    vehicles=[dict(vehicle_id='v',source_vehicle='provider',oem='jsa',days=[day])]
    charts=chart_projection(vehicles,date(2026,12,1),date(2026,12,1))
    assert charts['summary']['payout']==190 and charts['range_accuracy'][0]['predicted_soc'] is None
    assert charts['telemetry_series'][0]['avg_speed']==20 and sum(r['trips'] for r in charts['energy_distribution'])==1
    impact=impact_projection(vehicles,date(2026,12,1),18)
    assert impact['summary']['operating_contribution_inr']==160 and impact['summary']['charging_purchases_inr']==9
    assert impact['summary']['operating_value_inr'] is None and impact['summary']['charge_value_captured_inr'] is None
    assert impact['driver_reports'][0]['source_minutes']=={'unobserved':1440}
    with pytest.raises(ValueError):impact_projection(vehicles,date(2026,12,1),0)


def test_partial_revision_cost_is_normalized_without_mutation_or_tariff_eligibility():
    raw=dict(source_kind='planning_assumption',amount='0.00',inputs={'meter_kwh':'0','started_at':'2026-12-01T08:00:00+05:30','duration_minutes':10},location={'station_name':'Estimated area'},reference_estimate={'available':False,'eligible':False,'planning_assumption':True,'unit_price':'13','source_url':'reference'})
    original=copy.deepcopy(raw);result=complete_cost_snapshot(raw)
    assert raw==original and result['amount']=='0.00'
    assert result['reference_estimate']['eligible'] is False and result['location']['maps_url'] is None


def test_portfolio_export_adds_same_work_totals_without_relabelling_unknown_provider_distance():
    import csv,io
    from app.services.activity_ledger_views import account_financial_export
    from app.services.oem_reports import history_csv
    totals=dict(gross='22.00',fees='3.00',payout='19.00',consumed_energy_cost='1.00',other_cost='2.00',operating_net='16.00',charging_cash='4.00',work_cash_surplus='13.00')
    account=dict(account_ref='TF-1001',alignment={'activity_revision':'revision'},days=[dict(km='1.00',summary=totals)])
    calculated=account_financial_export(account,'2026-12-11T18:00:00+05:30')
    asset=dict(external_asset_id='one',profile={},dataset='source',distance_km=None,eligible_days=0,observed_days=1,distance_status='needs_verification',financial_activity=calculated)
    report=dict(assets=[asset],window_start='2026-12-01',window_end='2026-12-01',timezone='Asia/Kolkata',coverage_basis='partial',evidence_basis='provider_history',calculation_version='version',scope_fingerprint='scope',limitations=[])
    row=list(csv.DictReader(io.StringIO(history_csv(report))))[0]
    assert row['distance_km']=='' and row['distance_status']=='needs_verification'
    assert row['work_payout']=='19.00' and row['work_operating_contribution']=='16.00' and row['work_charging_purchases']=='4.00'
    assert row['activity_revision']=='revision' and row['work_evidence']=='estimated' and row['repayment_evidence']=='assumed'
    zero=account_financial_export({**account,'days':[dict(km='0',summary={key:'0' for key in totals})]},'date')
    assert zero['work_payout']=='0.00'
    assert account_financial_export({**account,'days':[]},'date')['work_payout'] is None
