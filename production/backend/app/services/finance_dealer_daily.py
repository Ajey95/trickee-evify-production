"""Receipt-level demonstration economics; Decimal totals with cash/profit separation."""
from decimal import Decimal, ROUND_CEILING
from datetime import datetime, date, time, timedelta, timezone
from zoneinfo import ZoneInfo
from fastapi import HTTPException
from app.models.finance import FinanceRideEarnings, FinanceAsset, FinancePartner, FinanceDailyMetric
from app.services.finance_demo import DEALER_DEMO_PARTNER

D=Decimal

def cost_scope(data):
    totals=data['totals']
    return dict(
        included=[dict(label='Platform / trip fees',amount=totals['fees'],basis='Already deducted from gross charges to obtain payout; not deducted again'),
                  dict(label='Energy consumed on trips',amount=totals['consumed_energy_cost'],basis='Battery energy acquisition cost, including charging losses'),
                  dict(label='Other running expenses',amount=totals['other_cost'],basis='Itemised work expenses allocated to trips by distance')],
        excluded=['EMI principal and interest repayments','Down payment and purchase-time insurance, registration and accessories','Household spending and savings'],
        earnings_basis='Gross trip charges − platform fees − consumed energy − other work expenses. Earnings are before EMI, income tax and depreciation.',
        cash_basis='Payout − charging purchases − other work expenses. Consumed energy is not deducted again from cash.',
        financing_basis='EMI is a separate funding target, not a running cost deducted here. Purchase-time insurance financed in the vehicle loan is not charged again as a daily expense.',
        evidence='Assumed receipts; the expense list identifies estimated categories. Unitemised work expenses retain their assumptions.')


def cash(value):
    return str(value.quantize(D('.01'))) if value is not None else None


def demo_workday(account,day,km):
    """Complete declared trips and charging stops, using the shared energy/pricing engine."""
    from app.services.charging_costing import EnergyInputs,energy_breakdown,CostInputs,cost_snapshot,estimate_price
    from urllib.parse import urlencode
    index=int(account.split('-')[-1])-1001 if account.startswith('TF-') else 0
    weights=[D('.16'),D('.22'),D('.19'),D('.25'),D('.18')]
    places=[('Fort Kochi',9.9658,76.2421),('Ernakulam market',9.9833,76.2823),('Kaloor',9.9973,76.3005),('Kakkanad',10.0159,76.3419),('Edappally',10.0253,76.3076),('Ernakulam South',9.9686,76.2906)]
    trips=[];allocated=D(0)
    for i,weight in enumerate(weights):
        distance=(km*weight).quantize(D('.01')) if i<4 else km-allocated
        allocated+=distance;gross=distance*22;fees=distance*3;payout=gross-fees
        energy=energy_breakdown(EnergyInputs(distance_km=distance,baseline_wh_per_km=45,driving_style=['smooth','mixed','aggressive'][index%3],traffic='heavy' if day.weekday()==2 else 'mixed',load_fraction=str(D('.4')+D('.15')*(index%3)),terrain='rolling' if index%5==0 else 'flat',weather='wet' if day.day%6==0 else 'dry',tyres='low' if index%7==0 else 'normal',duration_minutes=(distance/22*60).quantize(D('.01')),regen_fraction=str(D('.08')+D('.02')*(index%4))))
        origin=dict(name=places[i][0],latitude=places[i][1],longitude=places[i][2]);destination=dict(name=places[i+1][0],latitude=places[i+1][1],longitude=places[i+1][2])
        maps='https://www.google.com/maps/dir/?'+urlencode(dict(api=1,origin=f"{origin['latitude']},{origin['longitude']}",destination=f"{destination['latitude']},{destination['longitude']}"))
        trips.append(dict(reference=f'DEMO-{account}-{day}-T{i+1}',time=['08:00','10:00','12:00','15:00','18:00'][i],route=origin['name']+' → '+destination['name'],origin=origin,destination=destination,maps_url=maps,distance_basis='Declared multi-stop work distance; endpoint map is not a measured road route',km=str(distance),gross=cash(gross),fees=cash(fees),payout=cash(payout),energy=energy,consumed_energy_kwh=energy['wall_equivalent_kwh'],other_cost=cash(distance*2),payment_status='Driver reported',source='Declared demo trip report'))
    net=sum((D(t['energy']['net_battery_kwh']) for t in trips),D(0))
    wall=(net/D('.9')+1).quantize(D('.000001'));first=(wall/2).quantize(D('.000001'))
    charging=[]
    for i,quantity in enumerate([first,wall-first]):
        source='driver_reported' if i==0 else 'location_estimate'
        at=datetime.fromisoformat(f"{day}T{'11:15' if i==0 else '17:15'}:00+05:30")
        loc=places[2 if i==0 else 4]
        args=dict(source_kind=source,reported_amount=None if i else D(0),evidence_kind='manual_entry',latitude=loc[1],longitude=loc[2],station_name=loc[0]+' demo charging stop',operator='ANERT',charger_type='AC' if i==0 else 'DC',started_at=at,duration_minutes=25 if i==0 else 20,meter_kwh=quantity,energy=EnergyInputs.model_validate(trips[0]['energy']['inputs']).model_copy(update={'distance_km':km,'duration_minutes':sum(D(t['energy']['inputs']['duration_minutes']) for t in trips)}))
        if i==0:
            price=estimate_price(latitude=loc[1],longitude=loc[2],operator='ANERT',charger_type='AC',started_at=at,duration_minutes=25,kwh=quantity)
            args['reported_amount']=D(price['energy_charge'])
        snapshot=cost_snapshot(CostInputs(**args));snapshot['provenance']='declared_scenario'
        charging.append(dict(reference=f'DEMO-{account}-{day}-C{i+1}',after_trip=2 if i==0 else 4,time='11:15' if i==0 else '17:15',duration_minutes=25 if i==0 else 20,kwh=str(quantity),tariff=snapshot['reference_estimate']['unit_price'],cost=snapshot['amount'],source='Driver-reported demo amount' if i==0 else 'Published tariff estimate',costing=snapshot,location=snapshot['location']))
    stock=D('5.04');opening_price=D(13);stock_cost=D(cash(stock/D('.9')*opening_price));opening_cost=stock_cost;consumed=D(0)
    for i,trip in enumerate(trips):
        use=D(trip['energy']['net_battery_kwh']);price=stock_cost/stock
        if use>stock:raise ValueError('Demo battery stock cannot cover this trip')
        cost=D(cash(use*price));trip.update(starting_battery_kwh=str(stock),ending_battery_kwh=str(stock-use),unit_cost_per_battery_kwh=str(price.quantize(D('.000001'))),energy_cost=str(cost),operating_net=cash(D(trip['payout'])-cost-D(trip['other_cost'])))
        stock-=use;stock_cost-=cost;consumed+=cost
        for charge in charging:
            if charge['after_trip']==i+1:
                delivered=(D(charge['kwh'])*D('.9')).quantize(D('.000001'))
                charge.update(battery_delivered_kwh=str(delivered),charging_loss_kwh=str(D(charge['kwh'])-delivered),starting_battery_kwh=str(stock),ending_battery_kwh=str(stock+delivered))
                stock+=delivered;stock_cost+=D(charge['cost'])
                if stock>D('8.4'):raise ValueError('Demo charge exceeds usable battery capacity')
    other_total=km*2
    expenses=[dict(reference=f'DEMO-{account}-{day}-E1',category='Parking',cost='30.00'),dict(reference=f'DEMO-{account}-{day}-E2',category='Tolls',cost='20.00'),dict(reference=f'DEMO-{account}-{day}-E3',category='Other work expenses',cost=cash(other_total-50))]
    payout=km*19;charging_cash=sum((D(r['cost']) for r in charging),D(0))
    return dict(version='dealer-receipts-v3',provenance='declared_scenario',location_basis='Declared Kochi business examples, separate from masked provider vehicle history',date=str(day),trips=trips,charging=charging,expenses=expenses,battery_ledger=dict(usable_kwh='8.4',opening_kwh='5.04',opening_energy_value=cash(opening_cost),opening_unit_price='13',opening_price_source='Published ANERT AC non-solar reference used as a demo opening-stock assumption',source_url='https://www.anert.gov.in/assets/web_user/images/notices/291094.pdf',net_consumed_kwh=str(net),wall_purchased_kwh=str(wall),charging_efficiency='.9',closing_kwh=str(stock),closing_energy_value=cash(stock_cost),consumed_energy_value=cash(consumed),method='Moving weighted-average acquisition cost: each trip uses the energy stock price before it; each charging stop adds delivered battery energy and its reported or estimated purchase cost'),totals=dict(trip_count=len(trips),km=str(km),gross=cash(km*22),fees=cash(km*3),payout=cash(payout),consumed_energy_cost=cash(consumed),charging_cash=cash(charging_cash),other_cost=cash(other_total),operating_net=cash(payout-consumed-other_total),work_cash_surplus=cash(payout-charging_cash-other_total)),allocation='Trip energy is consumed from the chronological battery-cost ledger. Other work expenses are allocated by distance. Charging purchases appear once in cash; consumed energy appears once in operating earnings. Published tariffs are estimates, driver reports and demo bills are not verified provider payments.')


def daily_details(db,scope,asset_id,local_date,cutoff=None):
    from app.services.finance_dealer import overview
    from app.services.activity_reporting import reporting_cutoff
    cutoff=reporting_cutoff(db,scope.partner_id,cutoff)
    asset=db.get(FinanceAsset,asset_id)
    if not asset or asset.partner_id!=scope.partner_id:raise HTTPException(404,'Account not found')
    if scope.partner_id!=DEALER_DEMO_PARTNER:raise HTTPException(404,'Open the recorded earnings ledger for this account')
    partner=db.get(FinancePartner,scope.partner_id);tz=ZoneInfo(partner.timezone)
    begin=datetime.combine(local_date,time.min,tz).astimezone(timezone.utc).replace(tzinfo=None)
    end=datetime.combine(local_date+timedelta(days=1),time.min,tz).astimezone(timezone.utc).replace(tzinfo=None)
    rows=db.query(FinanceRideEarnings).filter(FinanceRideEarnings.partner_id==scope.partner_id,FinanceRideEarnings.asset_id==asset_id,FinanceRideEarnings.source=='dealer-demo-v1',FinanceRideEarnings.created_at<=cutoff.astimezone(timezone.utc).replace(tzinfo=None)).order_by(FinanceRideEarnings.revision.desc(),FinanceRideEarnings.created_at.desc()).limit(3001).all()
    if len(rows)>3000:raise HTTPException(422,'Choose a smaller earnings history')
    seen=set();selected=[]
    for row in rows:
        if row.ride_id in seen:continue
        seen.add(row.ride_id)
        if row.status=='completed' and row.currency=='INR' and begin<=row.completed_at<end and row.completed_at<=cutoff.astimezone(timezone.utc).replace(tzinfo=None):selected.append(row)
    if len(selected)!=1 or not selected[0].raw_payload.get('breakdown'):raise HTTPException(404,'Trip and expense receipts are not available for this day')
    data=selected[0].raw_payload['breakdown']
    if data.get('version')=='dataset-activity-v2':
        from app.services.charging_costing import complete_cost_snapshot
        data={**data,'charging':[{**c,'costing':complete_cost_snapshot(c['costing'])} for c in data['charging']]}
    alignment=data.get('alignment')
    if alignment and alignment.get('source_hash') and alignment.get('estimate_basis','').startswith('Sampled speed'):
        source=db.query(FinanceDailyMetric).filter_by(partner_id=scope.partner_id,asset_id=asset_id,input_hash=alignment['source_hash']).first()
        if source:
            fields=source.payload.get('fields',{}).get('speed',{});cadence=source.payload.get('cadence',{}).get('speed',{})
            if fields.get('mean') is not None and cadence.get('first') and cadence.get('last'):
                from app.services.oem_analytics import at
                span=D(str((at(cadence['last'])-at(cadence['first'])).total_seconds()/3600));hours=min(D(8),span)
                data={**data,'alignment':{**alignment,'estimate_inputs':dict(mean_speed=str(fields['mean']),signal_hours=str(span),used_hours=str(hours),max_hours='8',result_km=str((D(str(fields['mean']))*hours).quantize(D('.01'))))}}
    account=overview(db,scope,asset_id=asset_id,cutoff=cutoff)['accounts'][0]
    totals=data['totals'];net=D(totals['operating_net']);km=D(totals['km']);rate=net/km if km>0 else None
    balance=D(account['balance']) if account['balance'] is not None else None
    remaining=max(0,(date.fromisoformat(account['due_date'])-cutoff.astimezone(tz).date()).days) if account['due_date'] else 0
    scenario=asset.mapping.get('dealer_profile',{}).get('scenario') or {}
    declared_goal=D(scenario.get('daily_goal','1500'))
    emi_target=balance/max(1,remaining) if balance is not None else None
    goal=max(declared_goal,emi_target) if emi_target is not None else None
    gap=max(D(0),goal-net) if goal is not None else None
    extra=gap/rate if gap is not None and rate is not None and rate>0 else None
    trips=int((gap/(net/len(data['trips']))).quantize(D('1'),rounding=ROUND_CEILING)) if gap is not None and net>0 and data['trips'] else None
    capacity=D(scenario.get('daily_capacity_km','130'))
    feasible=extra is not None and km+extra<=capacity
    outlook='unknown' if gap is None else 'goal_met' if gap==0 else 'more_work' if feasible else 'review_plan'
    return dict(**data,cost_scope=cost_scope(data),asset_id=asset_id,customer=account['customer'],account_ref=account['account_ref'],currency='INR',as_of=cutoff.isoformat(),earnings_source=selected[0].source_reference,goal=dict(declared_goal=cash(declared_goal),emi_daily_target=cash(emi_target),target=cash(goal),remaining_emi=cash(balance),due_date=account['due_date'],remaining_days=remaining,gap=cash(gap),extra_km=float(extra.quantize(D('.1'))) if extra is not None else None,extra_trips=trips,daily_capacity_km=float(capacity),state=outlook,emi_cash_status='Not confirmed: settled closing cash and allocation are not recorded',basis='Current EMI balance divided by remaining days, compared with the declared daily contribution goal; the larger amount is the target. Completed-day earnings are not proof of funds still available.'))


def daily_csv(data):
    import csv,io
    from app.services.oem_reports import csv_cell
    out=io.StringIO();writer=csv.writer(out)
    writer.writerow(['date','account','section','reference','metric','quantity','unit','amount','currency','source','as_of','evidence_status','reporting_at','provider_start','provider_end','activity_revision'])
    period=data.get('source_period') or {}
    def row(section,reference,metric,quantity='',unit='',amount='',source='Assumed financial record',evidence_status=None):
        status=evidence_status or ('estimated' if section=='trip' else 'assumed' if section in {'charging','expense'} else 'calculated')
        writer.writerow([csv_cell(v) for v in [data['date'],data['account_ref'],section,reference,metric,quantity,unit,amount,data['currency'],source,data['as_of'],status,data.get('reporting_at',''),period.get('start',''),period.get('end',''),data.get('activity_revision','')]])
    if data.get('alignment'):
        for field in ['observed_km','estimated_km','total_km']:row('distance alignment','',field,('' if field=='observed_km' and not data['alignment']['observed_available'] else data['alignment'][field]),'km',source=data['alignment']['estimate_basis'],evidence_status=('provider_recorded' if data['alignment']['observed_available'] else 'unknown') if field=='observed_km' else 'estimated' if field=='estimated_km' else 'calculated')
        for key,value in (data['alignment'].get('estimate_inputs') or {}).items():row('distance estimate input','',key,quantity=value,source=data['alignment']['estimate_basis'])
        row('distance source','','Dataset reference',source=str(data['alignment'].get('source_hash'))+'; as of '+str(data['alignment'].get('dataset_as_of')))
    for trip in data['trips']:
        row('trip',trip['reference'],'Work distance',trip['km'],'km')
        for kind in ['departure_window','arrival_window']:
            if trip.get(kind):row('inferred boundary',trip['reference'],kind,quantity=' / '.join(trip[kind]),unit='ISO8601',source='Candidate movement boundary; not a confirmed paid journey',evidence_status='inferred')
        for field in ['gross','fees','payout','energy_cost','other_cost','operating_net']:row('trip',trip['reference'],field.replace('_',' '),amount=trip[field])
        if trip.get('energy'):
            for field in ['gross_traction_kwh','regen_kwh','auxiliary_kwh','net_battery_kwh','wall_equivalent_kwh']:row('trip energy',trip['reference'],field.replace('_',' '),trip['energy'][field],'kWh',source=trip['energy']['basis'])
        if trip.get('origin'):row('trip location',trip['reference'],trip['route'],source=trip.get('maps_url') or 'Estimated areas; geographic meaning unconfirmed',evidence_status=trip['origin'].get('evidence_status','assumed'))
        for field in ['started_at','ended_at']:
            if trip.get(field):row('trip timing',trip['reference'],field,quantity=trip[field],unit='ISO8601',source='Estimated paid-work allocation',evidence_status='estimated')
    for charge in data['charging']:
        row('charging',charge['reference'],'Before first trip' if charge['after_trip']==0 else f"After trip {charge['after_trip']}",charge['kwh'],'kWh',charge['cost'],charge['source'])
        if charge.get('costing'):
            row('charging source',charge['reference'],charge['costing']['evidence_kind'],source=charge['costing']['reference_estimate']['source_url'])
            row('charging location',charge['reference'],charge['location']['station_name'],source=charge['location'].get('maps_url') or 'Assumed location; geographic meaning unconfirmed')
    for expense in data['expenses']:row('expense',expense['reference'],expense['category'],amount=expense['cost'])
    for field,value in data['totals'].items():
        if field not in ['trip_count','km']:row('day total','',field.replace('_',' '),amount=value)
    for field in ['target','remaining_emi','gap']:row('current goal','',field.replace('_',' '),amount=data['goal'][field],source=data['goal']['basis'])
    if data.get('battery_ledger'):
        for field in ['opening_kwh','net_consumed_kwh','wall_purchased_kwh','closing_kwh']:row('battery ledger','',field.replace('_',' '),data['battery_ledger'][field],'kWh')
        for field in ['opening_energy_value','closing_energy_value','consumed_energy_value']:row('battery value','',field.replace('_',' '),amount=data['battery_ledger'][field])
    row('calculation','','Cash / operating basis',source=data['allocation'])
    scope=data.get('cost_scope') or cost_scope(data)
    for item in scope['included']:row('running cost','',item['label'],amount=item['amount'],source=item['basis'])
    for name in scope['excluded']:row('not deducted from work earnings','',name,source=scope['financing_basis'])
    for state,minutes in (data.get('activity') or {}).get('minutes',{}).items():row('source activity','',state,quantity=minutes,unit='min',source='Qualified source-state coverage; gaps remain unobserved',evidence_status='unknown' if state=='unobserved' else 'inferred')
    for point in (data.get('activity') or {}).get('coordinate_samples',[]):
        row('coordinate sample',point['source_reference'],'latitude',quantity=point['lat'],unit='deg',source=point['observed_at'],evidence_status='provider_recorded')
        row('coordinate sample',point['source_reference'],'longitude',quantity=point['lng'],unit='deg',source=point['observed_at'],evidence_status='provider_recorded')
    return out.getvalue()
