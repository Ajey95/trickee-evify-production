"""Build pilot comparison aggregates from the supplied company ZIP. Times use IST."""
import argparse
import hashlib
import io
import json
import zipfile
from pathlib import Path

from collections import defaultdict
from math import cos, radians, hypot
import pandas as pd

VEHICLES = ("ckiv000000405", "ckiv000003338", "ckiv000001968")


def route_passes(frame):
    # Use five ordered position samples to distinguish direction and road shape.
    # These are trace matches, independent of real-world street identification.
    recent = defaultdict(list)
    matches = defaultdict(list)
    trace = []
    for row in frame.itertuples():
        fix_age = (row.vehicle_last_updated_at-row.location_last_updated_at).total_seconds()
        vals = (row.odometer,row.battery_soc,row.latitude,row.longitude,fix_age)
        if any(pd.isna(x) for x in vals) or not (0 <= fix_age <= 120 and 0 <= row.battery_soc <= 100 and
                -90 <= row.latitude <= 90 and -180 <= row.longitude <= 180):
            trace = []
            continue
        if trace:
            elapsed = (row.vehicle_last_updated_at-trace[-1].vehicle_last_updated_at).total_seconds()
            increment = row.odometer-trace[-1].odometer
            if row.date != trace[-1].date or not (0 < elapsed <= 120 and 0 <= increment <= elapsed*100/3600):
                trace = []
        trace.append(row)
        distance = row.odometer-trace[0].odometer
        if distance < 1:
            continue
        first = trace[0]
        if distance <= 1.25 and len(trace) >= 5:
            points = [min(trace,key=lambda p:abs(p.odometer-first.odometer-f*distance)) for f in (0,.25,.5,.75,1)]
            if len({p.vehicle_last_updated_at for p in points}) == 5:
                shape = [(p.latitude,p.longitude) for p in points]
                key = (round(first.latitude,3),round(first.longitude,3))
                drop = round((first.battery_soc-row.battery_soc)/distance,2)
                stamp = first.vehicle_last_updated_at.tz_convert("Asia/Kolkata").isoformat()
                flow = [p.flow_wh for p in trace[1:]]
                flow_distance = [p.flow_km for p in trace[1:]]
                throughput = (round(sum(flow)/distance,2) if all(pd.notna(x) for x in flow)
                              and all(pd.notna(x) for x in flow_distance)
                              and abs(sum(flow_distance)-distance)<0.01 else None)
                info = dict(date=row.date,time=stamp,km=round(distance,3),drop=drop,wh_km=throughput)
                for old, other in reversed(recent[key]):
                    if old["date"] == row.date:
                        continue
                    if all(hypot((a-c)*111320,(b-d)*111320*cos(radians(a)))<=50
                           for (a,b),(c,d) in zip(shape,other)):
                        matches[row.date].append(dict(current=info,previous=old))
                        break
                recent[key].append((info,shape))
        trace = [row]
    return matches


def summarize(frame):
    packet_days = frame.server_recv_event_timestamp.dt.tz_convert("Asia/Kolkata").dt.date.astype(str)
    packets = packet_days.value_counts()
    # A fresh receipt does not make an old vehicle reading new.
    frame = frame.sort_values(["vehicle_last_updated_at", "server_recv_event_timestamp"])
    signals = ["speed","odometer","latitude","longitude","battery_soc","battery_current","battery_voltage"]
    conflicting = frame.groupby("vehicle_last_updated_at")[signals].nunique().gt(1).any(axis=1)
    frame = frame[~frame.vehicle_last_updated_at.isin(conflicting[conflicting].index)]
    frame = frame.dropna(subset=["vehicle_last_updated_at"]).drop_duplicates("vehicle_last_updated_at", keep="last").copy()
    instant = frame.vehicle_last_updated_at.dt.tz_convert("Asia/Kolkata")
    frame["date"] = instant.dt.date.astype(str)
    frame["slot"] = (instant.dt.hour * 60 + instant.dt.minute) // 50
    elapsed = instant.diff().dt.total_seconds()
    delta = frame.odometer.diff()
    valid = elapsed.between(1, 120) & frame.date.eq(frame.date.shift()) & frame.slot.eq(frame.slot.shift())
    travel = valid & delta.ge(0) & delta.le(elapsed * 100 / 3600)
    frame["km"] = delta.where(travel)
    frame["coverage"] = elapsed.where(travel) / 60
    frame["moving"] = (elapsed / 60).where(travel & frame.speed.gt(0) & frame.speed.shift().gt(0))
    soc = frame.battery_soc.where(frame.battery_soc.between(0, 100))
    frame["soc_change"] = (soc.shift() - soc).where(travel & delta.gt(0) & frame.moving.notna())
    frame["soc_distance"] = delta.where(frame.soc_change.notna())
    # Integrate electrical throughput without assuming Euler's current polarity.
    magnitude = (frame.battery_voltage.where(frame.battery_voltage.between(1,150)) *
                 frame.battery_current.where(frame.battery_current.abs() <= 500)).abs()
    frame["flow_wh"] = ((magnitude+magnitude.shift())*elapsed/7200).where(frame.soc_change.notna())
    frame["flow_km"] = delta.where(frame.flow_wh.notna())
    frame["stationary"] = (elapsed / 60).where(travel & delta.eq(0) & frame.speed.eq(0) & frame.speed.shift().eq(0))
    # Return anonymous repeat areas only. Exact coordinates remain in the private source.
    fresh_fix = (instant - frame.location_last_updated_at).dt.total_seconds().between(0, 120)
    fixes = frame[frame.stationary.notna() & fresh_fix & frame.latitude.between(-90,90) & frame.longitude.between(-180,180)].copy()
    fixes["area"] = list(zip(fixes.latitude.round(3), fixes.longitude.round(3)))
    areas = fixes.groupby("area").date.nunique()
    ids = {area: i+1 for i,area in enumerate(sorted(areas[areas >= 2].index))}
    passes = route_passes(frame)
    gain = (soc-soc.shift()).where(travel & delta.eq(0) & frame.stationary.notna())
    frame["gain"] = gain.where(gain.gt(0))
    days = {}
    for date in sorted(set(frame.date) | set(packets.index)):
        day = frame[frame.date == date]
        slots = []
        for slot,g in day.groupby("slot"):
            def total(key):
                value = g[key].sum(min_count=1)
                return None if pd.isna(value) else round(float(value), 3)
            km, minutes = total("km"), total("coverage")
            sd = total("soc_distance")
            slots.append([int(slot), len(g), minutes, km, total("moving"), total("soc_change"), sd, total("gain"), total("flow_wh"), total("flow_km")])
        dwell = fixes[fixes.date == date].groupby("area").stationary.sum()
        days[date] = dict(packets=int(packets.get(date,0)), readings=len(day), slots=slots,
                          route_pairs=passes.get(date,[]),
                          stationary_soc_gain=round(float(day.gain.sum()),2) if day.stationary.notna().any() else None,
                          soh=round(float(day.battery_soh[day.battery_soh.between(0,100)].iloc[-1]),2) if day.battery_soh.between(0,100).any() else None,
                          areas=[[ids[a],round(float(t),1)] for a,t in dwell.items() if a in ids and t>=5])
    return days


def build(archive):
    with zipfile.ZipFile(archive) as source:
        raw = source.read("euler.parquet")
    data = pd.read_parquet(io.BytesIO(raw))
    return dict(source_sha256=hashlib.sha256(raw).hexdigest(),
                vehicles={key:summarize(data[data.ckvid == key]) for key in VEHICLES})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(build(args.archive),separators=(",",":"),allow_nan=False),encoding="utf8")
