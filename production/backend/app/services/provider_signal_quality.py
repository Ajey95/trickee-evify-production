"""Dated provider signal entries; no planning defaults or financial mutations."""
from datetime import date
from app.services.activity_metrics import bounds, finite, instant, TZ

VERSION='provider-signal-quality-v1'
FIELDS={'soc':('Battery SOC','%'),'temp_max':('Battery temperature','°C'),
        'battery_voltage':('Battery voltage','V'),'current':('Battery current','A'),
        'soh':('Battery health','%'),'speed':('Speed','km/h')}
REASONS={'missing_or_invalid_signal':'No valid source value was supplied.',
    'unresolved_unit_or_decoding':'The raw provider value is present, but its unit or encoded meaning needs provider confirmation before it can be used.',
    'stale_measurement_clock':'The measurement timestamp is stale relative to its packet.',
    'future_measurement_clock':'The measurement timestamp is ahead of its source packet.',
    'same_time_signal_conflict':'Source readings conflict at the same timestamp.',
    'same_time_conflict':'Source readings conflict at the same timestamp.'}


def odometer_coverage(meta,start,end,index=None):
    selected_days=(date.fromisoformat(str(end))-date.fromisoformat(str(start))).days+1
    entries={day:row for day,row in (index if isinstance(index,dict) else {}).items() if str(start)<=day<=str(end)}
    present=total=covered=flagged=0;unknown_days=0;low=[];high=[]
    for row in entries.values():
        if not isinstance(row,dict):unknown_days+=1;continue
        count=finite(row.get('present',row.get('observed')));denominator=finite(row.get('total'))
        if count is None or denominator is None or not count.is_integer() or not denominator.is_integer() or not 0<=count<=denominator:
            unknown_days+=1;continue
        present+=int(count);total+=int(denominator);covered+=int(count>0)
        flagged+=int(row.get('state')=='suspect')
        if count>0:
            a,b=finite(row.get('min')),finite(row.get('max'))
            if a is not None and b is not None and 0<=a<=b:low.append(a);high.append(b)
    issues=list(dict.fromkeys(issue.get('message') or issue['rule'].replace('_',' ') for day,item in (meta or {}).get('days',{}).items()
        if str(start)<=day<=str(end) for issue in item.get('issues',[])
        if issue.get('rule','').startswith('odometer_') and issue['rule']!='odometer_unit_assumed'))
    available=meta is not None and isinstance(index,dict)
    return dict(status='needs_verification' if not available or unknown_days else 'review' if flagged or issues else 'recorded' if present else 'missing',
        selected_days=selected_days,days_with_readings=covered if available else None,
        day_coverage_pct=round(covered/selected_days*100,2) if available and not unknown_days else None,
        present_samples=present if available else None,indexed_samples=total if available else None,
        reading_coverage_pct=round(present/total*100,2) if available and total and not unknown_days else None,
        flagged_days=flagged if available else None,unknown_index_days=unknown_days if available else None,
        counter_min=min(low,default=None),counter_max=max(high,default=None),source_field=(meta or {}).get('source_field'),
        source_clock=(meta or {}).get('source_clock'),raw_unit=(meta or {}).get('raw_unit'),
        unit_confidence=(meta or {}).get('unit_confidence'),unit_basis=(meta or {}).get('unit_basis'),issues=issues,
        note='Day coverage means at least one indexed counter value on that IST date, not complete-day recording. Sample coverage uses indexed counter slots, not all raw telemetry rows. Invalid index counts make the displayed counts known subtotals and withhold percentages. Stuck/reset/conflicting counters can be present but unsuitable for distance. GPS-derived distance is not odometer evidence.')


def projection(meta,start,end,position=None,known_at=None,odometer_index=None):
    a,b=bounds(start,end);days={key:day for key,day in (meta or {}).get('days',{}).items() if str(start)<=key<=str(end)}
    cutoff=instant((meta or {}).get('evidence_cutoff'));signals={}
    for field,(label,unit) in FIELDS.items():
        entries=[(day,(item.get('latest_samples') or {})[field]) for day,item in days.items() if field in (item.get('latest_samples') or {})]
        # A rejected latest entry remains rejected; do not cherry-pick an earlier good value.
        _,entry=max(entries,key=lambda pair:pair[0],default=(None,{}))
        entry=entry if isinstance(entry,dict) else {}
        at=instant(entry.get('at'));value=finite(entry.get('value'));reason=entry.get('reason')
        if not entries:reason='missing_entry'
        elif not at or not cutoff or not a<=at<b or at>cutoff:reason=reason or 'invalid_source_time'
        elif value is None:reason=reason or 'missing_or_invalid_signal'
        elif field in ('soc','soh') and not 0<=value<=100:reason=reason or 'out_of_range'
        elif field=='battery_voltage' and value<0:reason=reason or 'out_of_range'
        valid=bool(entries and reason is None)
        stats=[day.get('fields',{}).get(field,{}) for day in days.values()]
        counts=[finite(s.get('eligible',s.get('observed'))) for s in stats]
        qualified=sum(int(n) for n in counts) if counts and all(n is not None and n>=0 and n.is_integer() for n in counts) else None
        low=[finite(s.get('min')) for s,n in zip(stats,counts) if n is not None and n>0];high=[finite(s.get('max')) for s,n in zip(stats,counts) if n is not None and n>0]
        signals[field]=dict(label=label,unit=unit,value=value if valid else None,
            status='provider_recorded' if valid else 'needs_verification',
            reason='Qualified source entry; geographic/measurement accuracy is not independently verified.' if valid else
                REASONS.get(reason,'No source entry in this period.' if reason=='missing_entry' else 'Source timestamp or value needs verification.'),
            source_reason=reason,observed_at=entry.get('at'),raw_value=entry.get('raw_value'),
            source_field=entry.get('source_field'),source_clock=entry.get('source_clock'),source_row=entry.get('source_row'),
            packet_at=entry.get('packet_at'),received_at=entry.get('received_at'),ingested_at=entry.get('ingested_at'),
            unit_basis=entry.get('unit_basis'),unit_confidence=entry.get('unit_confidence'),qualified_values=qualified,
            period_min=min((n for n in low if n is not None),default=None),period_max=max((n for n in high if n is not None),default=None))
    samples=[finite(day.get('sample_count')) for day in days.values()]
    packet_times=[instant(s.get('packet_at')) for s in signals.values()]
    latest=max((at for at in packet_times if at and cutoff and a<=at<b and at<=cutoff),default=None)
    return dict(version=VERSION,status='available' if meta else 'needs_verification',
        period=dict(start=str(start),end=str(end),timezone='Asia/Kolkata'),
        source_period=dict(start=min((meta or {}).get('days',{}),default=None),end=(meta or {}).get('evidence_cutoff')),
        evidence_cutoff=(meta or {}).get('evidence_cutoff'),known_at=known_at,
        source_samples=sum(int(n) for n in samples) if days and all(n is not None and n>=0 and n.is_integer() for n in samples) else None,
        latest_packet_at=latest.isoformat() if latest else None,position=position,signals=signals,odometer=odometer_coverage(meta,start,end,odometer_index),
        note='Signals have separate source clocks; these entries need not be simultaneous. Packet/ingestion time is not a fresh sensor measurement. Units retain the provider adapter interpretation.')


def summary(vehicles):
    rows=[v.get('source_signals') or dict(signals={},source_samples=None,position=None) for v in vehicles]
    def present(row,key):return row['signals'].get(key,{}).get('status')=='provider_recorded'
    samples=[row['source_samples'] for row in rows]
    starts=[row.get('source_period',{}).get('start') for row in rows]
    ends=[instant(row.get('evidence_cutoff')) for row in rows]
    cutoff=max((at for at in ends if at),default=None)
    counters=[row.get('odometer') or {} for row in rows]
    covered=[row.get('days_with_readings') for row in counters];selected=[row.get('selected_days') for row in counters]
    complete=bool(counters) and all(row.get('day_coverage_pct') is not None for row in counters)
    return dict(vehicles=len(rows),gps=sum(bool(row['position']) for row in rows),
        odometer=sum((row.get('present_samples') or 0)>0 for row in counters),
        odometer_review=sum(row.get('status')=='review' for row in counters),
        odometer_day_coverage_pct=round(sum(covered)/sum(selected)*100,2) if complete and sum(selected)>0 else None,
        source_period=dict(start=min((s for s in starts if s),default=None),end=cutoff.isoformat() if cutoff else None),
        soc=sum(present(row,'soc') for row in rows),temperature=sum(present(row,'temp_max') for row in rows),
        battery=sum(present(row,'soc') and present(row,'battery_voltage') for row in rows),
        needs_review=sum(any(not present(row,key) for key in FIELDS) or not row['position'] or counters[i].get('status') in ('review','needs_verification','missing') for i,row in enumerate(rows)),
        low_soc=sum(present(row,'soc') and row['signals']['soc']['value']<25 for row in rows),
        source_samples=sum(samples) if samples and all(n is not None for n in samples) else None,
        known_source_samples=sum(n for n in samples if n is not None),unknown_sample_vehicles=sum(n is None for n in samples))
