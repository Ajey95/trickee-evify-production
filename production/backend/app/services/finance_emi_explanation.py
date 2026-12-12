"""Presentation of the shared EMI engine's cash flows, never a second forecast."""
from decimal import Decimal as D, ROUND_HALF_UP


def money(value):
    return str(value.quantize(D('.01'),rounding=ROUND_HALF_UP)) if value is not None else None


def explain_cash(result,account,workdays,entered_fields=()):
    eligible=[r for r in workdays if r['eligible']]
    def average(field,fallback):
        return money(sum((D(r[field]) for r in eligible),D(0))/len(eligible)) if eligible else result.get(fallback)
    def source(field):return 'User-entered' if field in entered_fields else 'Estimated'
    def row(key,label,value,provenance,kind='money',**extra):
        if kind=='money' and value is not None:value=money(D(str(value)))
        return dict(key=key,label=label,value=value,provenance=provenance,kind=kind,**extra)
    payout,charging,other,net=[average(key,fallback) for key,fallback in [('payout','daily_payout'),('charging','daily_charging'),('other','daily_other'),('net','daily_net')]]
    allocated=money(sum((D(r['allocated']) for r in eligible),D(0))/len(eligible)) if eligible else None
    funds,target=result.get('funds_base'),result.get('target_amount')
    difference=money(D(funds)-D(target)) if funds is not None and target is not None else None
    terms=result['assumptions']
    rows=[
        row('daily_payout','Daily payout after platform fees',payout,'Estimated'),
        row('charging_purchases','Less charging purchases',charging,'Estimated'),
        row('other_work_expenses','Less other work expenses',other,'Estimated'),
        row('daily_cash_contribution','Daily cash contribution',net,'Calculated'),
        row('emi_allocation','Percentage reserved for EMI and resulting ₹/workday',allocated,'Calculated',percentage=terms['allocation_pct'],percentage_provenance=source('allocation_pct')),
        row('eligible_workdays','Eligible workdays whose receipts settle by the payment deadline',result.get('settling_workdays'),'Calculated',kind='count'),
        row('workday_contribution','Estimated contribution from those workdays',result.get('projected_allocation'),'Estimated'),
        row('earmarked_funds','Plus money already earmarked',terms.get('reserved_funds'),source('reserved_funds')),
        row('earlier_obligations','Less earlier unpaid EMI obligations reserved before this target',result.get('earlier_instalments'),'Calculated'),
        row('other_commitments','Less other commitments',terms.get('other_commitments'),source('other_commitments')),
        row('available_funds','Estimated funds available for the target EMI',funds,'Calculated'),
        row('remaining_target','Remaining target EMI amount',target,'Calculated'),
        row('shortfall_surplus','Estimated shortfall or surplus',difference,'Calculated',position='shortfall' if difference is not None and D(difference)<0 else 'surplus' if difference is not None and D(difference)>0 else 'balanced' if difference is not None else 'unavailable'),
    ]
    return dict(version='emi-cash-explanation-v1',vehicle=account.get('vehicle_ref') or account.get('vehicle'),account_ref=account.get('account_ref'),
        asset_id=account.get('asset_id'),currency=result['currency'],as_of=result['as_of'],target_ref=result.get('target_ref'),due_date=result.get('due_date'),
        rows=rows,average_basis='Forecast average across eligible workdays' if eligible else 'Qualified-history average; no future day allocations available',
        workdays=workdays,prior_payments=result.get('prior_payments',[]),payment_provenance='Estimated' if account.get('demo') else 'Recorded',
        late_charges=dict(value=None,provenance=None,detail='The shared repayment ledger does not separately supply late charges. None are assumed or added to this scheduled-EMI forecast.'),
        notes=[
            'Daily cash contribution = payout after platform fees − charging purchases − other work expenses.',
            'Future days use the engine’s weekday median when at least three observations exist, otherwise its pooled median. The exact date-level allocations below sum to the forecast contribution.',
            'Amounts are displayed to two decimals. Rounded averages need not multiply to the total; individual daily allocations are rounded once by the forecast engine.',
            'Confirmed-paid obligations are not deducted again. Earlier unpaid balances are reserved once; the target is compared once and is not deducted from available funds.',
            'Charging purchases are deducted once. Consumed battery energy is an operating-cost measure and is not deducted again from this cash calculation.',
            'Earmarked money is an opening planning input, not another forecast receipt. It must exclude money already allocated to other commitments.',
            'Estimated funds are planning figures, not verified bank funds. Missing inputs remain unavailable; existing evidence and settlement gates still apply.',
        ])
