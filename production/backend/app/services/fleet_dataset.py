"""Fleet-scoped, whitelisted activity over shared records; no telemetry writes."""
from collections import defaultdict
from datetime import timezone
from decimal import Decimal
from zoneinfo import ZoneInfo
from fastapi import HTTPException
from app.models import Vehicle
from app.models.finance import FinanceAsset, FinancePartner, FinanceRideEarnings
from app.services.finance_access import FinanceScope
from app.services.oem_analytics import portfolio_history

FIELDS = ('estimated_km', 'aligned_km', 'payout', 'operating_net', 'charging_cash', 'work_cash_surplus')


def money(value):
    return str(Decimal(str(value)).quantize(Decimal('.01'))) if value is not None else None


def totals(days):
    return {field: money(sum(Decimal(str(d[field])) for d in days)) if days and all(d.get(field) is not None for d in days) else None for field in FIELDS}


def dataset_view(db, user, start, end):
    if user.role not in {'fleet_operator', 'trickee_admin'} or (user.role == 'fleet_operator' and not user.fleet_id):
        raise HTTPException(403, 'Fleet access required')
    if end < start or (end-start).days > 365:
        raise HTTPException(422, 'Select 1–366 calendar days')
    query = db.query(FinanceAsset, Vehicle).join(Vehicle, FinanceAsset.operational_vehicle_id == Vehicle.id).join(FinancePartner, FinanceAsset.partner_id == FinancePartner.id).filter(Vehicle.deleted_at.is_(None), FinancePartner.is_active.is_(True), FinanceAsset.source == 'dealer-demo-history')
    if user.role == 'fleet_operator':
        query = query.filter(Vehicle.fleet_id == user.fleet_id)
    linked = query.order_by(FinanceAsset.external_asset_id).limit(501).all()
    if len(linked) > 500:
        raise HTTPException(422, 'Narrow the fleet scope')
    # Prefer aligned demo records when the same vehicle has a provider-only link too.
    chosen = {}
    for asset, vehicle in linked:
        if vehicle.id not in chosen or asset.source == 'dealer-demo-history':
            chosen[vehicle.id] = (asset, vehicle)
    groups = defaultdict(list)
    for asset, vehicle in chosen.values():
        groups[asset.partner_id].append((asset, vehicle))
    output = []
    for partner_id, pairs in groups.items():
        ids = [a.id for a, _ in pairs]
        partner = db.get(FinancePartner, partner_id)
        history = portfolio_history(db, FinanceScope(user.id, partner_id), start, end, allowed_asset_ids=ids)
        histories = {a['id']: a for a in history['assets']}
        known = db.query(FinanceRideEarnings.id, FinanceRideEarnings.asset_id, FinanceRideEarnings.source, FinanceRideEarnings.ride_id).filter(FinanceRideEarnings.partner_id == partner_id, FinanceRideEarnings.asset_id.in_(ids)).order_by(FinanceRideEarnings.revision.desc(), FinanceRideEarnings.created_at.desc(), FinanceRideEarnings.id.desc()).limit(30001).all()
        if len(known) > 30000:
            raise HTTPException(422, 'Narrow the activity scope')
        seen = set(); heads = []
        for row in known:
            key = (row.asset_id, row.source, row.ride_id)
            if key not in seen:
                seen.add(key); heads.append(row.id)
        days = defaultdict(list)
        presentations = {}
        locations = {}
        for row in db.query(FinanceRideEarnings).filter(FinanceRideEarnings.id.in_(heads)).all() if heads else []:
            day = row.completed_at.replace(tzinfo=timezone.utc).astimezone(ZoneInfo(partner.timezone)).date()
            # This contract only exposes aligned illustrative work, never borrower transactions.
            raw = row.raw_payload or {}; alignment = raw.get('alignment'); breakdown = raw.get('breakdown') or {}
            if not start <= day <= end or row.status != 'completed' or row.currency != 'INR' or not alignment or row.evidence_level != 'demo_scenario':
                continue
            ledger = breakdown.get('battery_ledger') or {}
            trips = breakdown.get('trips') or []
            capacity = Decimal(str(ledger.get('usable_kwh') or 0))
            presentation = dict(date=str(day), estimated_soc=float(Decimal(str(ledger['closing_kwh'])) / capacity * 100) if capacity and ledger.get('closing_kwh') is not None else None,
                charging_stops=len(breakdown.get('charging') or []), location=trips[-1].get('destination') if trips else None)
            if presentation['location'] and (row.asset_id not in locations or str(day) > locations[row.asset_id]['date']):
                locations[row.asset_id] = dict(date=str(day), location=presentation['location'])
            if row.asset_id not in presentations or presentation['date'] > presentations[row.asset_id]['date']:
                presentations[row.asset_id] = presentation
            summary = breakdown.get('totals') or {}
            days[row.asset_id].append(dict(date=str(day), battery_ledger={k:ledger.get(k) for k in ('usable_kwh','opening_kwh','closing_kwh','net_consumed_kwh','wall_purchased_kwh','consumed_energy_value')}, observed_km=alignment.get('observed_km') if alignment.get('observed_available') else None, estimated_km=alignment.get('estimated_km'), aligned_km=alignment.get('total_km'), payout=money(row.payout), **{k:summary.get(k) for k in ('operating_net','charging_cash','work_cash_surplus','trip_count')}, trips=[{k:t.get(k) for k in ('reference','time','route','km','payout','energy_cost','operating_net','origin','destination','moving_minutes','starting_battery_kwh','ending_battery_kwh','energy','other_cost','gross','fees')} for t in breakdown.get('trips',[])], charges=[{k:c.get(k) for k in ('reference','time','kwh','cost','source','duration_minutes','location','starting_battery_kwh','ending_battery_kwh','battery_delivered_kwh')} for c in breakdown.get('charging',[])], expenses=[dict(category=e.get('category'),amount=e.get('cost')) for e in breakdown.get('expenses',[])]))
        for asset, vehicle in pairs:
            h = histories[asset.id]; work = sorted(days[asset.id], key=lambda d:d['date'])
            scenario = asset.mapping.get('dealer_profile',{}).get('scenario',{})
            insurance = scenario.get('insurance') or {}
            from app.services.driving_score import driving_score
            trips = insurance.get('eligible_trips', 0)
            score = driving_score(insurance.get('braking_events',0), insurance.get('acceleration_events',0), trips*720, trips, qualified=bool(trips), provenance='declared_scenario')
            presentation = dict(presentations.get(asset.id) or {}, driving_score=score, style=score.get('style') or 'Demo profile', maintenance=scenario.get('maintenance'), provenance='declared_scenario')
            if asset.id in locations:
                presentation.update(location=locations[asset.id]['location'], location_date=locations[asset.id]['date'])
            output.append(dict(vehicle_id=vehicle.id, vehicle_code=vehicle.vehicle_code, source_vehicle=asset.external_asset_id, oem=h['profile'].get('oem') or 'unmapped', observed_km=money(h['distance_km']), distance_status=h['distance_status'], distance_reason=h['distance_reason'], source_as_of=asset.mapping.get('oem_history',{}).get('as_of'), fields=h['fields'], issues=sorted({i.get('rule','unknown') for i in h['issues']}), history_days=h['daily'], days=work, totals=totals(work), presentation=presentation))
    all_days = [d for v in output for d in v['days']]
    valid = [Decimal(v['observed_km']) for v in output if v['observed_km'] is not None]
    return dict(start=str(start), end=str(end), currency='INR', vehicles=output, totals=dict(**totals(all_days), observed_km=money(sum(valid)) if valid else None), eligible_vehicles=len(valid), evidence='Provider history is dated and partial. Aligned trips, fares, charging, expenses and locations are demo estimates, not confirmed transactions or live telemetry.')

