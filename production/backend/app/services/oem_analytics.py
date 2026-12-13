"""Complete-scope historical projections using existing finance daily storage."""
from bisect import bisect_left,bisect_right
from functools import lru_cache
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from zoneinfo import ZoneInfo
from sqlalchemy import and_,or_,func,type_coerce,JSON,cast
from sqlalchemy.dialects.postgresql import JSONB

from fastapi import HTTPException
from app.models.finance import FinanceAsset, FinanceDailyMetric, FinancePartner
from app.services.finance_ingest import digest
from app.services.finance_quality import odometer_issues, distance_interval, VERSION as QUALITY_VERSION

VERSION = "oem-analytics-v8"
DISTANCE_VIEW_VERSION = "distance-evidence-v1"
GAP_BINS = ((10, "Up to 10 sec"), (60, "10 sec to 1 min"), (300, "1 to 5 min"), (600, "5 to 10 min"), (1800, "10 to 30 min"), (float('inf'), "Over 30 min"))
FIELDS = {"odometer_km": "km", "soc": "%", "speed": "km/h", "temp_max": "degC",
          "soh": "%", "cycles": "count", "current": "A", "battery_voltage": "V"}


@lru_cache(maxsize=600_000)
def at(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


def bounded_trace(points, limit=1000):
    if len(points) <= limit:
        return points
    target=max(1,limit//12)
    width = max(1, (len(points)+target-1)//target)
    selected = {}
    for pos in range(0, len(points), width):
        group = list(enumerate(points[pos:pos+width], pos))
        valid = [item for item in group if item[1]["value"] is not None]
        missing = [item for item in group if item[1]["value"] is None]
        picks = [group[0], group[-1]]
        if valid:
            picks += [min(valid, key=lambda p: p[1]["value"]), max(valid, key=lambda p: p[1]["value"])]
        if missing:
            picks += [missing[0], missing[-1]]
        selected.update(picks)
    # Retain a separator whenever decimation skips an unsupported segment.
    nulls=[i for i,p in enumerate(points) if p["value"] is None]
    ordered=sorted(selected.items());result=[];previous=None
    for index,value in ordered:
        if previous is not None and result[-1]["value"] is not None and value["value"] is not None:
            gap=bisect_left(nulls,previous+1)
            if gap<len(nulls) and nulls[gap]<index:result.append(points[nulls[gap]])
        result.append(value);previous=index
    return result


def distance_suspect(payload):
    return payload.get('fields',{}).get('odometer_km',{}).get('state')=='suspect' or any(
        'distance' in issue.get('affected_metrics',[]) or issue.get('rule')=='odometer_stuck_during_movement'
        for issue in payload.get('issues',[]))


def qualified_distance(payload):
    value=payload.get('distance_km')
    # Remaining stationary intervals cannot prove zero travel when the odometer is suspect.
    return None if value==0 and distance_suspect(payload) else value


def project_history(observations, tz_name, as_of, dataset,*,available_fields=None):
    tz, cutoff = ZoneInfo(tz_name), at(as_of)
    def day(value):
        return value.astimezone(tz).date().isoformat()
    days = {}
    def bucket(key):
        if key not in days:
            days[key] = dict(distance_km=None, distance_basis="qualified non-overlapping odometer intervals; partial coverage", eligible_intervals=0,
                covered_seconds=0, sample_count=0, fields={}, series={}, speed_bins={}, moving_hours={}, cadence={}, issues=[],
                as_of=as_of, dataset_version=dataset, calculation_version=VERSION, quality_version=QUALITY_VERSION,
                provenance="provider_history", financial_inputs="not_supplied", operational_authority=False)
        return days[key]
    by_field = {}
    for field, signals in observations.items():
        eligible = [s for s in signals if at(s["at"]) <= cutoff]
        by_field[field] = eligible
        grouped = defaultdict(list)
        for signal in eligible:
            grouped[day(at(signal["at"]))].append(signal)
        for key, values in grouped.items():
            b = bucket(key)
            valid = [v["value"] for v in values if v["value"] is not None]
            reasons = sorted({v["reason"] for v in values if v.get("reason")})
            state = "partial" if valid and reasons else "observed" if valid else "empty" if reasons == ["empty"] else "unknown_semantics" if reasons in (["unknown_semantics"],["unit_unconfirmed"]) else "suspect"
            b["fields"][field] = dict(state=state, observed=len(valid), total=len(values),
                present=sum(v.get("raw_value",v["value"]) is not None and not (isinstance(v.get("raw_value",v["value"]),str) and not v.get("raw_value",v["value"]).strip()) for v in values),eligible=len(valid),
                min=min(valid) if valid else None, max=max(valid) if valid else None,
                mean=sum(valid)/len(valid) if valid else None, reasons=reasons)
            times=sorted({at(v["at"]) for v in values})
            gaps=[(right-left).total_seconds() for left,right in zip(times,times[1:])]
            bins={label:0 for _,label in GAP_BINS}
            for gap in gaps:
                label=next(label for upper,label in GAP_BINS if gap<=upper)
                bins[label]+=1
            b["cadence"][field]=dict(instants=len(times),first=times[0].isoformat(),last=times[-1].isoformat(),max_gap_seconds=max(gaps,default=None),gaps_over_10min=sum(g>600 for g in gaps),gap_bins=bins,interval_count=len(gaps))
            b["sample_count"] += len(values)
            through=max(v["at"] for v in values)
            b["data_through"]=max(b.get("data_through",through),through)
            points = []
            for value in values:
                if points and (at(value["at"])-at(points[-1]["time"])).total_seconds() > 600:
                    points.append(dict(time=(at(points[-1]["time"])+timedelta(microseconds=1)).isoformat(), value=None))
                points.append(dict(time=value["at"], value=value["value"], evidence={k:value.get(k) for k in ("source_reference","source_column","source_clock","raw_value","reason","observation_key","source_file_hash","source_row_ordinal")}))
            b["series"][field] = bounded_trace(points, 48)
            if field == "speed":
                for value in values:
                    if value["value"] is None:
                        continue
                    speed = value["value"]
                    label = f"{int(speed//10)*10}–{int(speed//10)*10+10}"
                    b["speed_bins"][label] = b["speed_bins"].get(label, 0)+1
                    hour = at(value["at"]).astimezone(tz).strftime("%w-%H")
                    exposure = b["moving_hours"].setdefault(hour, dict(moving=0, observed=0))
                    exposure["observed"] += 1
                    exposure["moving"] += int(speed >= 3)
    speeds = [s for s in by_field.get("speed", []) if s["value"] is not None]
    speed_times = [at(s["at"]) for s in speeds]
    odometers = []
    for signal in by_field.get("odometer_km", []):
        time = at(signal["at"])
        pos = bisect_left(speed_times, time)
        nearby = [i for i in (pos-1, pos) if 0 <= i < len(speeds)]
        nearest = min(nearby, key=lambda i: abs((speed_times[i]-time).total_seconds())) if nearby else None
        speed = speeds[nearest]["value"] if nearest is not None and abs((speed_times[nearest]-time).total_seconds()) <= 60 else None
        odometers.append(SimpleNamespace(event_at=time, values={"odometer_km": signal["value"], "speed": speed,"speed_observed_at":speed_times[nearest] if speed is not None else None}))
    issues = odometer_issues(odometers)
    issue_starts=[issue["start"] for issue in issues]
    def affected(start,end=None):
        index=bisect_right(issue_starts,start)-1
        return index>=0 and (end or start)<=issues[index]["end"]
    eligible_counts=defaultdict(int)
    for row in odometers:
        if row.values["odometer_km"] is not None and not affected(row.event_at):
            eligible_counts[day(row.event_at)]+=1
    for key,b in days.items():
        if "odometer_km" in b["fields"]:b["fields"]["odometer_km"]["eligible"]=eligible_counts[key]
    for issue in issues:
        serial = {**issue, **{k: issue[k].isoformat() for k in ("start", "end", "detected_at")}}
        for key, b in days.items():
            if day(issue["start"]) <= key <= day(issue["end"]):
                end_of_day=datetime.combine(datetime.fromisoformat(key).date()+timedelta(days=1),datetime.min.time(),tz).astimezone(timezone.utc)
                b["issues"].append({**serial,"end":min(issue["end"],end_of_day).isoformat()})
                if "odometer_km" in b["fields"]:
                    b["fields"]["odometer_km"]["state"] = "suspect"
    for previous, current in zip(odometers, odometers[1:]):
        suspect = affected(previous.event_at,current.event_at)
        km, method = distance_interval(previous, current, suspect=suspect)
        if km is None:
            continue
        span = (current.event_at-previous.event_at).total_seconds()
        point = previous.event_at
        while point < current.event_at:
            local = point.astimezone(tz)
            midnight = (local.replace(hour=0, minute=0, second=0, microsecond=0)+timedelta(days=1)).astimezone(timezone.utc)
            finish = min(midnight, current.event_at)
            b = bucket(day(point))
            duration = (finish-point).total_seconds()
            before=b["distance_km"] or 0
            trace=b["series"].setdefault("eligible_distance_km",[])
            if trace and at(trace[-1]["time"])<point:
                trace.append(dict(time=(at(trace[-1]["time"])+timedelta(microseconds=1)).isoformat(),value=None))
            trace.append(dict(time=point.isoformat(),value=before))
            b["distance_km"] = before+km*duration/span
            trace.append(dict(time=finish.isoformat(),value=b["distance_km"]))
            b["eligible_intervals"] += 1
            b["covered_seconds"] += duration
            point = finish
    for b in days.values():
        b['distance_km']=qualified_distance(b)
        if b['distance_km'] is None:
            for point in b['series'].get('eligible_distance_km',[]):point['value']=None
        if "eligible_distance_km" in b["series"]:b["series"]["eligible_distance_km"]=bounded_trace(b["series"]["eligible_distance_km"],48)
        for field in FIELDS:
            absent=available_fields is not None and field not in available_fields
            b["fields"].setdefault(field, dict(state="absent" if absent else "no_observations", observed=0, present=0,eligible=0,total=0, min=None, max=None, mean=None, reasons=["field_not_delivered" if absent else "no_timestamped_observations"]))
    return days


def portfolio_history(db, scope, start_date, end_date, *, oem=None, asset_id=None,
                    vehicle_class=None, variant=None, city=None, search=None, include_series=False, point_limit=1000,as_of=None, allowed_asset_ids=None):
    if end_date < start_date or (end_date-start_date).days > 366:
        raise HTTPException(422, "Choose up to 366 calendar days")
    partner = db.get(FinancePartner, scope.partner_id)
    cutoff = datetime.combine(end_date+timedelta(days=1), datetime.min.time(), ZoneInfo(partner.timezone)).astimezone(timezone.utc)
    asset_query = db.query(FinanceAsset).filter_by(partner_id=scope.partner_id, data_tag="finance")
    if allowed_asset_ids is not None:
        asset_query = asset_query.filter(FinanceAsset.id.in_(allowed_asset_ids))
    assets = asset_query.order_by(FinanceAsset.external_asset_id).limit(501).all()
    if len(assets) > 500:
        raise HTTPException(422, "Use a narrower authorised portfolio")
    def matches(asset):
        profile = asset.mapping.get("oem_profile", {})
        return (not oem or profile.get("oem", "unmapped") == oem) and (not asset_id or asset.id == asset_id) and all(not value or profile.get(key) == value for key, value in (("vehicle_class", vehicle_class), ("variant", variant), ("region", city))) and (not search or search.casefold() in f"{asset.external_asset_id} {asset.label or ''}".casefold())
    assets = [a for a in assets if matches(a)]
    known_cutoffs=[a.mapping.get("oem_history",{}).get("as_of") for a in assets if a.mapping.get("oem_history",{}).get("as_of")]
    if as_of is not None:cutoff=at(as_of) if isinstance(as_of,str) else as_of.astimezone(timezone.utc)
    elif known_cutoffs:cutoff=min(datetime.now(timezone.utc),max(at(c) for c in known_cutoffs))
    ids = [a.id for a in assets]
    chosen = {a.id: a.mapping.get("oem_history", {}).get("projection_version") for a in assets}
    selected=[and_(FinanceDailyMetric.asset_id==asset,or_(FinanceDailyMetric.version==prefix,FinanceDailyMetric.version.like(prefix+":%"))) for asset,prefix in chosen.items() if prefix]
    # Portfolio totals do not load every per-signal trace into the application.
    payload=FinanceDailyMetric.payload
    if not include_series:
        if db.get_bind().dialect.name=="postgresql":
            payload=cast(payload,JSONB)
            for key in ("series","speed_bins","moving_hours","cadence","gps_samples"):payload=payload.op("-")(key)
        else:payload=type_coerce(func.json_remove(payload,"$.series","$.speed_bins","$.moving_hours","$.cadence","$.gps_samples"),JSON)
    rows = db.query(FinanceDailyMetric.asset_id,FinanceDailyMetric.local_date,FinanceDailyMetric.version,FinanceDailyMetric.input_hash,FinanceDailyMetric.created_at,payload.label("payload")).filter(FinanceDailyMetric.partner_id == scope.partner_id,
        FinanceDailyMetric.asset_id.in_(ids), FinanceDailyMetric.local_date >= start_date,
        FinanceDailyMetric.local_date <= end_date,or_(*selected)).order_by(FinanceDailyMetric.local_date).all() if selected else []
    heads={}
    for row in rows:
        key=(row.asset_id,row.local_date)
        if row.payload.get("calculation_version") in {VERSION,'oem-analytics-v7','oem-analytics-v6'} and at(row.payload["as_of"])<=cutoff and (key not in heads or at(heads[key].payload["as_of"])<at(row.payload["as_of"])):heads[key]=row
    grouped=defaultdict(list)
    for row in sorted(heads.values(),key=lambda r:r.local_date):grouped[row.asset_id].append(row)
    result, oems = [], {}
    for asset in assets:
        profile = asset.mapping.get("oem_profile", {})
        records = grouped[asset.id]
        values = [qualified_distance(r.payload) for r in records if qualified_distance(r.payload) is not None]
        suspect=any(distance_suspect(r.payload) for r in records)
        zero_conflict=bool(values) and sum(values)==0 and suspect
        if zero_conflict:values=[]
        distance = sum(values) if values else None
        distance_status='needs_verification' if distance is None else 'partial' if suspect else 'observed'
        distance_reason=('Distance sensor is unchanged during reported movement; total travel needs verification' if suspect and distance is None else
                         'Only qualified intervals contribute; flagged distance intervals are excluded' if suspect else
                         'No eligible distance evidence; missing or unconfirmed readings are not zero' if distance is None else
                         'Qualified observed intervals only; gaps are not extrapolated')
        issue_map = {}
        for row in records:
            for issue in row.payload.get("issues", []):
                key = f"{asset.id}:{issue['rule']}:{issue.get('field','odometer_km')}:{issue['start']}"
                previous_issue = issue_map.get(key)
                issue_map[key] = dict(id=digest(key), message=f"{asset.external_asset_id}: Distance sensor unchanged during movement", asset_id=asset.id, oem=profile.get("oem", "unmapped"), **issue,
                    href=f"/finance/assets/{asset.id}?partner_id={scope.partner_id}&tab=quality")
                if previous_issue:
                    issue_map[key]["start"] = min(previous_issue["start"], issue["start"])
                    issue_map[key]["detected_at"] = min(previous_issue["detected_at"], issue["detected_at"])
        if profile.get("conflicts"):
            key = asset.id+":profile"
            issue_map[key] = dict(id=digest(key), asset_id=asset.id, oem=profile.get("oem", "unmapped"), rule="profile_conflict", message=f"{asset.external_asset_id}: Vehicle profile needs review", href=f"/finance/assets/{asset.id}?partner_id={scope.partner_id}&tab=quality")
        item = dict(id=asset.id, external_asset_id=asset.external_asset_id, label=asset.label,
            profile={k:profile.get(k) for k in ("oem","variant","vehicle_class","region","conflicts")}, distance_km=distance, distance_status=distance_status, distance_reason=distance_reason, eligible_days=len(values), observed_days=len(records),
            driver_verified=asset.driver_verified, dataset=asset.mapping.get("oem_history", {}).get("dataset_version"),
            daily=[dict(date=r.local_date.isoformat(), **{k: r.payload.get(k) for k in ("covered_seconds", "sample_count", "as_of")},distance_km=None if zero_conflict else qualified_distance(r.payload)) for r in records],
            fields={}, series={}, issues=list(issue_map.values()))
        for field, unit in FIELDS.items():
            stats = [r.payload.get("fields", {}).get(field, {}) for r in records]
            count = sum(s.get("observed", 0) for s in stats)
            total = sum(s.get("total", 0) for s in stats)
            states = sorted({s.get("state", "no_observations") for s in stats})
            item["fields"][field] = dict(unit=unit, observed=count, total=total, states=states,
                present=sum(s.get("present",s.get("observed",0)) for s in stats),eligible=sum(s.get("eligible",s.get("observed",0)) for s in stats),
                mean=sum(s.get("mean", 0)*s.get("observed", 0) for s in stats if s.get("mean") is not None)/count if count else None,
                min=min((s["min"] for s in stats if s.get("min") is not None), default=None),
                max=max((s["max"] for s in stats if s.get("max") is not None), default=None))
            if include_series:
                merged = []
                for row in records:
                    for point in row.payload.get("series", {}).get(field, []):
                        if merged and (at(point["time"])-at(merged[-1]["time"])).total_seconds() > 600:
                            merged.append(dict(time=(at(merged[-1]["time"])+timedelta(microseconds=1)).isoformat(), value=None))
                        merged.append(point)
                item["series"][field] = bounded_trace(merged, point_limit)
        if include_series:
            if asset_id and scope.partner_id == "company-telemetry":
                item["gps_samples"] = [point for row in records for point in row.payload.get("gps_samples", [])]
            offset=0;distance_points=[]
            for row in records:
                points=row.payload.get("series",{}).get("eligible_distance_km",[])
                if points and distance_points and at(points[0]["time"])>at(distance_points[-1]["time"]):
                    distance_points.append(dict(time=(at(distance_points[-1]["time"])+timedelta(microseconds=1)).isoformat(),value=None))
                distance_points.extend(dict(time=p["time"],value=None if p["value"] is None or zero_conflict or qualified_distance(row.payload) is None else offset+p["value"]) for p in points)
                offset+=qualified_distance(row.payload) or 0
            item["series"]["eligible_distance_km"]=bounded_trace(distance_points,point_limit)
            item["cadence"]={}
            for field in FIELDS:
                values=[r.payload.get("cadence",{}).get(field) for r in records]
                values=[v for v in values if v]
                item["cadence"][field]=dict(instants=sum(v["instants"] for v in values),max_gap_seconds=max((v["max_gap_seconds"] for v in values if v["max_gap_seconds"] is not None),default=None),gaps_over_10min=sum(v["gaps_over_10min"] for v in values),first=min((v["first"] for v in values),default=None),last=max((v["last"] for v in values),default=None),basis="Within reporting-day signal cadence; overnight gaps excluded")
                distributions=[v for v in values if 'gap_bins' in v]
                item['cadence'][field].update(gap_bins={label:sum(v['gap_bins'].get(label,0) for v in distributions) for _,label in GAP_BINS} if distributions else None,interval_count=sum(v.get('interval_count',0) for v in distributions),distribution_days=len(distributions),reporting_days=len(values),distribution_basis='Consecutive distinct original signal timestamps within local reporting days; all source states included, overnight intervals excluded')
            item["speed_bins"] = dict()
            item["moving_hours"] = dict()
            for row in records:
                for label, count in row.payload.get("speed_bins", {}).items():
                    item["speed_bins"][label] = item["speed_bins"].get(label, 0)+count
                for label, exposure in row.payload.get("moving_hours", {}).items():
                    prior = item["moving_hours"].setdefault(label, dict(moving=0, observed=0))
                    prior["moving"] += exposure["moving"]
                    prior["observed"] += exposure["observed"]
        result.append(item)
        key = profile.get("oem", "unmapped")
        card = oems.setdefault(key, dict(key=key, name=key.title() if key != "unmapped" else "OEM mapping needed", vehicle_count=0, eligible_assets=0, distance_km=None, attention_count=0))
        card["vehicle_count"] += 1
        card["attention_count"] += len(issue_map)
        if distance is not None:
            card["distance_km"] = (card["distance_km"] or 0)+distance
            card["eligible_assets"] += 1
    valid = [a["distance_km"] for a in result if a["distance_km"] is not None]
    fingerprint = digest(dict(partner=scope.partner_id, start=str(start_date), end=str(end_date), assets=[(a.id, chosen[a.id]) for a in assets], inputs=[(r.asset_id,r.local_date.isoformat(),r.input_hash) for records in grouped.values() for r in records], filters=[oem, asset_id, vehicle_class, variant, city, search], version=VERSION,distance_view_version=DISTANCE_VIEW_VERSION))
    return dict(partner_scope=scope.partner_id, timezone=partner.timezone,
        window_start=start_date.isoformat(), window_end=end_date.isoformat(), as_of=cutoff.isoformat(),
        window_start_at=datetime.combine(start_date,datetime.min.time(),ZoneInfo(partner.timezone)).isoformat(),
        window_end_at=datetime.combine(end_date+timedelta(days=1),datetime.min.time(),ZoneInfo(partner.timezone)).isoformat(),
        distance_view_version=DISTANCE_VIEW_VERSION, evidence_basis="provider_history" if any(a.mapping.get("oem_history") for a in assets) else "history_unconfigured", calculation_version=VERSION, scope_fingerprint=fingerprint,
        data_through=max((r.payload["data_through"] for records in grouped.values() for r in records if r.payload.get("data_through")),default=None),
        computed_at=max((r.created_at.isoformat()+"Z" for records in grouped.values() for r in records),default=None),
        known_at_cutoff=None, knowledge_basis="Event-time playback; exact historical knowledge timing is not established",
        total_assets=len(result), eligible_assets=len(valid), distance_km=sum(valid) if valid else None,
        coverage_basis="Eligible observed intervals, not complete workdays", assets=result,
        oems=sorted(oems.values(), key=lambda o: o["key"]),
        attention=[i for a in result for i in a["issues"]],
        limitations=["Event-time historical playback at each reporting-day close; exact knowledge timing unverified, not leakage-free backtesting", "No provider payout, EMI schedule or verified human attribution supplied", "Masked GPS is not trusted for actual distance or road authority", "Piaggio odometer unit is not documented in the supplied schema; its raw values are retained and its distance is withheld pending confirmation"])
