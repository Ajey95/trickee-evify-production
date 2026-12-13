"""Local Parquet adapter; serving uses the resulting immutable ledger, not source files."""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from app.services.vehicle_activity import qualify_vehicle,infer_activity,instant

FIELDS={
 'bajaj':dict(location='lastLocationUpdated',odometer='HMI_ICL_ODO_Act_m_signal',odometer_at='HMI_ICL_ODO_Act_m_timestamp',scale=.001),
 'euler':dict(location='location_last_updated_at',speed='speed',signal_at='vehicle_last_updated_at',odometer='odometer'),
 'jsa':dict(location='device_date',speed='speed',alternate_speed='speed_over_ground',signal_at='device_date',odometer='odometer',status='machine_status',ignition='key_on_signal',invalid='is_invalid_lat_long',proxy=True),
 'mahindra':dict(status='state',location='last_connected',signal_at='last_connected',odometer='odometer',valid='valid',proxy=True),
 'montra':dict(location='event_utc_time',speed='speed',signal_at='event_utc_time',odometer='odometer',status='vehicle_status',ignition='ignition_status',proxy=True),
 'piaggio':dict(location='gps_timestamp',speed='speed',signal_at='can_timestamp',odometer='odometer',charging='battery_charging',ignition='key_on'),
}

def boolean(value):
    if isinstance(value,bool):return value
    if value is not None:
        value=str(value).strip().lower()
        if value in {'1','true','on'}:return True
        if value in {'0','false','off'}:return False
    return None

def provider_signal(oem, row):
    mapping = FIELDS[oem]
    if 'charging' in mapping:
        flag = boolean(row.get(mapping['charging']))
        return None if flag is None else 'charging' if flag else 'not_charging'
    value = str(row.get(mapping.get('status')) or '').strip().lower()
    return {
        'montra': {'charging': 'charging', 'idle': 'idle', 'moving': 'moving', 'stop': 'stop'},
        'jsa': {'idle': 'idle', 'off': 'off'},
        'mahindra': {'charging': 'charging', 'idle': 'idle', 'driving': 'moving'},
    }.get(oem, {}).get(value)


def load_sources(directory,*,cutoff):
    import pyarrow.parquet as pq
    root=Path(directory).resolve(strict=True);output={};files=[]
    if instant(cutoff) is None:raise ValueError('An aware reporting cutoff is required')
    for oem,mapping in FIELDS.items():
        path=root/(oem+'.parquet')
        if not path.is_file():raise ValueError(f'Missing original {oem} source file')
        fingerprint=sha256(path.read_bytes()).hexdigest();schema=pq.read_schema(path)
        columns={'ckvid','recorded_at','latitude','longitude'}|{v for v in mapping.values() if isinstance(v,str)}
        if not {'ckvid','recorded_at','latitude','longitude'}.issubset(schema.names):raise ValueError(f'{oem} source identity/coordinate columns changed')
        grouped=defaultdict(list)
        for ordinal,row in enumerate(pq.read_table(path,columns=sorted(columns&set(schema.names))).to_pylist()):
            source_at=row.get(mapping.get('signal_at','recorded_at'));speed=row.get(mapping.get('speed'))
            if speed is None:speed=row.get(mapping.get('alternate_speed'))
            odo=row.get(mapping.get('odometer'))
            invalid=boolean(row.get(mapping.get('invalid'))) is True
            if mapping.get('valid') and str(row.get(mapping['valid'])).strip().upper() in {'V','FALSE','0','INVALID'}:invalid=True
            grouped[str(row['ckvid'])].append(dict(row_ordinal=ordinal,recorded_at=row['recorded_at'],location_at=row.get(mapping['location']),location_clock_basis='provider_event_proxy; GPS measurement clock not supplied' if mapping.get('proxy') else mapping['location'],latitude=row['latitude'],longitude=row['longitude'],signal=provider_signal(oem,row),speed=speed,speed_at=source_at,odometer=odo*mapping.get('scale',1) if odo is not None else None,odometer_at=row.get(mapping.get('odometer_at')) if mapping.get('odometer_at') else source_at,ignition=boolean(row.get(mapping.get('ignition'))),invalid_location=invalid))
        for vehicle,rows in grouped.items():
            if vehicle in output:raise ValueError('A canonical vehicle occurs in multiple OEM files')
            output[vehicle]=infer_activity(qualify_vehicle(rows,file_hash=fingerprint,vehicle=vehicle,oem=oem,cutoff=cutoff))
        files.append(dict(name=path.name,sha256=fingerprint,rows=sum(len(rows) for rows in grouped.values()),vehicles=sorted(grouped)))
    if len(output)!=20:raise ValueError('Expected all 20 canonical source vehicles')
    return dict(vehicles=output,files=files,reporting_cutoff=instant(cutoff).isoformat(),source_fingerprint=sha256(''.join(f['sha256'] for f in files).encode()).hexdigest())
