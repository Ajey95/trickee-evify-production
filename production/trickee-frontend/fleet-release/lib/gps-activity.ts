export type Fix = {
  lat: number; lng: number; observed_at: string; evidence_status: string;
  signal?: 'moving' | 'idle' | 'charging' | 'off' | 'stop' | 'conflict' | 'not_charging';
};
type Interval = { start: string; end: string; state: string };
type Battery = { observed_at: string; recorded_soc: number; evidence_status: string };
export type ActivityReply = {
  vehicle_id: string;
  sample_chargers?: Record<string,{name:string;distance_m:number;source_url:string}> | null;
  day: {date: string; activity?: {coordinate_samples?: Fix[]; states?: Interval[]}};
  hourly_battery?: {recorded?: Battery[]};
};

export function qualified(p: Fix) {
  return p.evidence_status === 'provider_recorded' && Number.isFinite(Date.parse(p.observed_at))
    && Number.isFinite(p.lat) && Number.isFinite(p.lng) && Math.abs(p.lat) <= 90
    && Math.abs(p.lng) <= 180 && (p.lat !== 0 || p.lng !== 0);
}

export function classify(p: Fix, intervals: Interval[], readings: Battery[]) {
  const unknown = (reason: string) => ({label:'Unconfirmed', reason});
  if (!qualified(p)) return unknown('Missing qualified position or timestamp.');
  const at = Date.parse(p.observed_at);
  const block = intervals.find(i => Date.parse(i.start) <= at && at < Date.parse(i.end));
  const state = block?.state;
  const signal = p.signal;
  const moving = state === 'driving';
  const stopped = ['stationary','waiting','parked'].includes(state || '');
  const soc = readings.filter(r => r.evidence_status === 'provider_recorded' &&
    Number.isFinite(r.recorded_soc) && r.recorded_soc >= 0 && r.recorded_soc <= 100 &&
    block && Date.parse(r.observed_at) >= Math.max(Date.parse(block.start),at-600000) &&
    Date.parse(r.observed_at) <= at).sort((a,b)=>Date.parse(a.observed_at)-Date.parse(b.observed_at));
  // Require a sustained rise during the same stationary interval, ending near the fix.
  const rise = stopped && soc.length >= 3 && at-Date.parse(soc[soc.length-1].observed_at) <= 120000 &&
    Date.parse(soc[soc.length-1].observed_at)-Date.parse(soc[0].observed_at) >= 120000 &&
    soc[soc.length-1].recorded_soc-soc[0].recorded_soc >= 2 &&
    soc.every((s,i)=> !i || (s.recorded_soc >= soc[i-1].recorded_soc && Date.parse(s.observed_at)>Date.parse(soc[i-1].observed_at)));
  if (signal === 'conflict' || (moving && signal && !['moving','not_charging'].includes(signal)) ||
      (stopped && signal === 'moving') || (state === 'parked' && signal === 'idle') ||
      (state === 'waiting' && signal === 'off') || (rise && signal && ['not_charging','idle'].includes(signal)))
    return unknown('Provider signals disagree.');
  if (signal === 'charging') return {label:'Charging',reason:'Provider reports charging. Plug connection unverified.'};
  if (rise) return {label:'Charging',reason:'Possible charging · measured battery rose ≥2 points while stationary. Verify connection.'};
  if (moving || signal === 'moving') return {label:'Moving',reason:moving?'Inferred from speed or odometer change.':'Provider reports movement.'};
  if (signal === 'idle') return {label:'Idle',reason:'Provider reports idle.'};
  if (state === 'parked' || (stopped && signal === 'off')) return {label:'Parked',reason:'Inferred from a stationary interval with ignition or machine off.'};
  if (state === 'waiting') return {label:'Idle',reason:'Inferred from a stationary interval with ignition on.'};
  return unknown(stopped?'Stationary without decisive power or charging evidence.':'No matched movement or power evidence.');
}

// A mapped amenity is only geographic context. Never feed it into classify().
type Amenity = {
  type: string; id: number; tags?: {amenity?: string; name?: string; access?: string};
};
export function nearbyPlaces(payload: {elements?: Amenity[]; remark?: string}) {
  if (payload?.remark || !Array.isArray(payload?.elements)) throw new Error("Incomplete place search");
  return (["parking", "charging_station"] as const).map(kind => {
    const matches = payload.elements!.filter(p => p?.tags?.amenity === kind &&
      ["node","way","relation"].includes(p.type) && Number.isSafeInteger(p.id) && p.id > 0);
    return {
      label: kind === "parking" ? "Parking" : "EV charging",
      count: matches.length,
      listings: matches.slice(0, 3).map(p => ({
        name: p.tags?.name || "Unnamed site",
        access: p.tags?.access,
        url: "https://www.openstreetmap.org/" + p.type + "/" + p.id,
      })),
    };
  });
}
