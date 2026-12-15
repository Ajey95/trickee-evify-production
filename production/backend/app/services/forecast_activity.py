"""Activity-aligned forecast evidence and fixed-schedule archetype comparisons."""
from datetime import datetime
from decimal import Decimal as D
from app.services.soc_energy_planning import calculate_plan
from app.services.vehicle_archetypes import LABELS, STYLE_FACTORS

CATEGORIES={'driving':'driving','charging':'charging','waiting':'waiting','work_stop':'waiting','inspection':'waiting','parked':'parking','break':'parking'}


def epoch(value):return int(datetime.fromisoformat(value).timestamp()*1000)


def summarize(result, inventory, reserve, now):
    points={p['time']:p['soc'] for p in result['points']}
    ranges={}
    for point in result['points']:
        value=point['soc']
        if value not in ranges:
            plan=calculate_plan(dict(inventory,baseline_soc=str(value),baseline_at=now.isoformat()),{},0,reserve,now)
            ranges[value]=float(plan['range_km'])
        point['range_km']=ranges[value]
    for activity in result['activities']:
        activity.update(category=CATEGORIES.get(activity['kind'],'unknown'),
            minutes=(epoch(activity['end'])-epoch(activity['start']))/60000,
            start_soc=points[epoch(activity['start'])],end_soc=points[epoch(activity['end'])],
            range_after_km=ranges[points[epoch(activity['end'])]])
    drives=[a for a in result['activities'] if a['kind']=='driving']
    work_at=drives[-1]['end'] if drives else result['issued_at']
    work_soc=points[epoch(work_at)]
    context=dict(inventory,baseline_soc=str(work_soc),baseline_at=now.isoformat())
    plan=calculate_plan(context,{},0,reserve,now)
    result['work_end']=dict(at=work_at,soc=work_soc,has_driving=bool(drives),range_km=float(plan['range_km']))
    charges=[a for a in result['activities'] if a['kind']=='charging']
    result['next_charge']=charges[0] if charges else None
    result['trip_outlook']=[dict(start=a['start'],end=a['end'],distance_km=a['distance_km'],minutes=a['minutes'],
        arrival_soc=a['end_soc'],remaining_range_km=a['range_after_km'],evidence_status='estimated') for a in drives]
    result['activity_totals']={key:sum(a['minutes'] for a in result['activities'] if a['category']==key) for key in ('driving','charging','waiting','parking','unknown')}
    result['energy_totals']={key:str(sum((D(a.get(key) or '0') for a in result['activities']),D(0))) for key in ('used_kwh','added_kwh','wall_kwh','distance_km')}
    return result


def comparisons(result, capacity, selected_style, reserve):
    """Change driving consumption only; all comparison scenarios share the chosen clock."""
    output=[]
    marks={p['time'] for p in result['points']}
    for style in STYLE_FACTORS:
        ratio=STYLE_FACTORS[style]/STYLE_FACTORS[selected_style]
        stock=capacity*D(str(result['points'][0]['soc']))/100
        points={};activities=[];deficit=D(0)
        for event in result['activities']:
            start,end=epoch(event['start']),epoch(event['end']);before=stock
            requested=D(event['used_kwh'])*(ratio if event['kind']=='driving' else 1)
            used=min(stock,requested);deficit+=requested-used
            gained=min(D(event['added_kwh']),max(D(0),capacity*D('.95')-stock))
            stock=stock-used+gained
            for at in marks:
                if start<=at<=end:
                    balance=before+(stock-before)*D(at-start)/D(end-start)
                    points[at]=dict(time=at,soc=round(float(balance/capacity*100),2),activity=event['kind'])
            activities.append({**event,'used_kwh':str(used),'added_kwh':str(gained),
                'wall_kwh':str(gained/D('.9')) if event['kind']=='charging' else '0',
                'start_soc':round(float(before/capacity*100),2),'end_soc':round(float(stock/capacity*100),2)})
        series=[points[at] for at in sorted(points)]
        minimum=min(p['soc'] for p in series)
        output.append(dict(style=style,label=LABELS[style],evidence_status='estimated',points=series,activities=activities,
            minimum_soc=minimum,closing_soc=series[-1]['soc'],needs_additional_charging=minimum<float(reserve) or deficit>0,
            unserved_energy_kwh=str(deficit),relative_driving_factor=str(ratio),
            method='Same starting SOC, work, waiting, parking and planned charging windows. Only net driving consumption changes by the archetype ratio. Charge delivery is capped by battery headroom; unmet driving energy is flagged, not hidden.'))
    return output
