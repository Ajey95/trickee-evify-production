"""Driver-owned presentation of the existing financial calculation contracts."""
from datetime import datetime, timezone
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict
from app.models.finance import FinanceAsset
from app.services.finance_economics import driver_scope
from app.services.finance_dealer import overview
from app.services.finance_loan_estimate import LoanTerms, calculate
from app.services.finance_insurance_estimate import InsuranceTerms, quote
from app.services.finance_forecast import EmiForecastTerms, RenewalForecastTerms


class Preview(BaseModel):
    model_config = ConfigDict(extra='forbid')
    loan: LoanTerms | None = None
    insurance: InsuranceTerms | None = None
    emi: EmiForecastTerms | None = None
    renewal: RenewalForecastTerms | None = None


def assigned(db, user, asset_id):
    # Historical receipts do not grant access to the next driver's financial plan.
    return driver_scope(db, user, asset_id, write=True)


def dashboard(db, user, asset_id, preview=None):
    scope = assigned(db, user, asset_id)
    from app.services.finance_demo import DEALER_DEMO_PARTNER, enabled
    asset = db.get(FinanceAsset,asset_id)
    aligned = (asset.mapping or {}).get('dealer_profile',{}).get('work_alignment',{})
    shared_activity = scope.partner_id==DEALER_DEMO_PARTNER and aligned.get('version')=='dataset-activity-v2'
    if not shared_activity and (scope.partner_id != DEALER_DEMO_PARTNER or not enabled()):
        from zoneinfo import ZoneInfo
        from app.models.finance import FinancePartner
        from app.services.finance_daily import daily_summary
        from decimal import Decimal
        asset = db.get(FinanceAsset, asset_id)
        partner = db.get(FinancePartner, scope.partner_id)
        today = datetime.now(ZoneInfo(partner.timezone)).date()
        ledger = daily_summary(db, scope, asset_id, today.replace(day=1), today, user.driver_id)
        totals = next((r for r in ledger['totals'] if r['currency'] == 'INR'), {})
        days = []
        for row in ledger['chart_daily']:
            if row['currency'] != 'INR': continue
            payout, net = row.get('payout'), row.get('net')
            cost = str(Decimal(str(payout))-Decimal(str(net))) if payout is not None and net is not None else None
            days.append(dict(date=row['date'], payout=payout, cost=cost, km=row.get('distance_km')))
        account = dict(asset_id=asset_id, vehicle=asset.label or asset.external_asset_id, demo=False,
            balance=None, scheduled=None, paid=None, instalment_balance=None, status='needs_data',
            due_date=None, payments=[], source_as_of=None, source_ref=None,
            suggestion='Open your private Work Plan to review dated obligations and cash available.',
            days=days, work={'net': totals.get('net')}, loan_estimate=None,
            insurance_estimate=None, emi_outlook=None, driving_score=None)
        return dict(account=account, as_of=datetime.now(timezone.utc).isoformat(), currency='INR',
            provenance='recorded_driver_economics', notice='Your recorded work only. Private loan obligations are available in Work Plan; partner statements are not inferred from vehicle activity.')
    data = overview(db, scope, asset_id=asset_id, forecast_detail=True,
                    emi_terms=preview.emi if preview else None,
                    renewal_terms=preview.renewal if preview else None)
    account = data['accounts'][0]
    # Keep only the selected driver's asset. Never return portfolio aggregates.
    return dict(account=account, as_of=data['as_of'], currency=data['currency'],
                provenance='declared_scenario' if account['demo'] else 'recorded_finance',
                notice='Estimated asset work and assumed financial inputs; driver attribution and payment evidence remain separate.' if account['demo'] else 'Recorded statements and private work planning are separate. Review dated payment evidence.')


def preview_result(db, user, asset_id, body):
    result = dashboard(db, user, asset_id, body)
    account = result['account']
    result['loan_estimate'] = calculate(body.loan) if body.loan else account['loan_estimate']
    if body.insurance:
        evidence = account['insurance_estimate'] or {}
        result['insurance_estimate'] = quote(body.insurance, evidence.get('driving_score') or {'value': None},
            qualifying_trips=evidence.get('qualifying_trips', 0), distinct_days=evidence.get('distinct_days', 0))
    else:
        result['insurance_estimate'] = account['insurance_estimate']
    result['notice'] = 'Preview only. Recorded instalments, premiums and payments have not changed.'
    return result


def export_report(data):
    import csv, io
    from app.services.oem_reports import csv_cell
    out = io.StringIO(); writer = csv.writer(out)
    writer.writerow(['section', 'field', 'value', 'as_of', 'provenance'])
    def emit(section, value):
        if isinstance(value, dict):
            for key, item in value.items(): emit(section + '/' + str(key), item)
        elif isinstance(value, list):
            for index, item in enumerate(value): emit(section + '/' + str(index + 1), item)
        else:
            writer.writerow([csv_cell(section), 'value', csv_cell('' if value is None else str(value)), data['as_of'], data['provenance']])
    emit('account', data['account'])
    return out.getvalue()
