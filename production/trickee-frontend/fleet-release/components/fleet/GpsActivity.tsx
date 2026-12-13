"use client";
import {useEffect, useState} from "react";
import {fetcher} from "@/lib/api";
import {useFleetWorkspace} from "./FleetWorkspaceBoundary";
import {classify, nearbyPlaces, qualified, type ActivityReply} from "@/fleet-release/lib/gps-activity";

const field = "rounded-lg border border-bg-border bg-bg-card px-3 py-2 text-sm text-text-primary max-w-full";
const link = "text-accent-teal underline underline-offset-4";
const time = new Intl.DateTimeFormat("en-GB",{timeZone:"Asia/Kolkata",hour:"2-digit",minute:"2-digit",second:"2-digit"});

export function GpsActivity({vehicleId}: {vehicleId?: string}) {
  const workspace = useFleetWorkspace();
  const [choice,choose] = useState("");
  const [day,setDay] = useState("");
  if (!workspace) return null;
  const vehicles = workspace.data.vehicles.filter(v=>!vehicleId || v.vehicle_id === vehicleId);
  const vehicle = vehicles.find(v=>v.vehicle_id === choice) ??
    vehicles.find(v=>v.days.some(d=>d.activity?.coordinate_count)) ?? vehicles[0];
  const days = [...(vehicle?.days ?? [])].sort((a,b)=>b.date.localeCompare(a.date));
  const date = days.find(d=>d.date===day)?.date ?? days.find(d=>d.activity?.coordinate_count)?.date ?? days[0]?.date;
  return <section aria-label="GPS activity" className="rounded-2xl border border-bg-border bg-bg-card p-5 text-sm text-text-primary">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div><p className="text-xs font-semibold uppercase tracking-widest text-accent-teal">Historical GPS</p>
        <h2 className="mt-1 text-lg font-semibold">Vehicle activity</h2></div>
      <div className="flex max-w-full flex-wrap gap-2">
        <select aria-label="Activity vehicle" className={field} value={vehicle?.vehicle_id ?? ""} onChange={e=>{choose(e.target.value);setDay("");}}>
          {vehicles.map(v=><option key={v.vehicle_id} value={v.vehicle_id}>{v.oem.toUpperCase()} · {v.source_vehicle}</option>)}
        </select>
        <select aria-label="Activity date" className={field} value={date ?? ""} onChange={e=>setDay(e.target.value)}>
          {days.map(d=><option key={d.date}>{d.date}</option>)}
        </select>
      </div>
    </div>
    {vehicle && date ? <Samples key={JSON.stringify([vehicle.vehicle_id,date])} id={vehicle.vehicle_id} date={date}/> :
      <p className="mt-4">Unconfirmed · No vehicle records in this period.</p>}
  </section>;
}

function Samples({id,date}:{id:string;date:string}) {
  const [data,load] = useState<ActivityReply|null>();
  const [index,select] = useState(0);
  const [showMap,show] = useState(false);
  useEffect(()=>{
    const controller = new AbortController();
    fetcher<ActivityReply>("/fleet/dataset/activity/"+encodeURIComponent(id)+"?report_date="+date+"&with_chargers=true",
      {signal:controller.signal,cache:"no-store",cacheTtlMs:0,timeoutMs:60000}).then(r=>{
      if (!controller.signal.aborted) load(r.success && r.data.vehicle_id===id && r.data.day.date===date ? r.data : null);
    }).catch(()=>{if (!controller.signal.aborted) load(null);});
    return ()=>controller.abort();
  },[id,date]);
  const activity = data?.day.activity;
  const fixes = (activity?.coordinate_samples ?? []).filter(qualified).reverse();
  const fix = fixes[index];
  if (!fix) return <p role="status" className="mt-4 text-text-dim">{data===undefined?"Checking recorded positions…":data?"Unconfirmed · No qualified GPS samples for this day.":"Unconfirmed · Activity unavailable. Try another date or refresh."}</p>;
  const labels = fixes.map(p=>classify(p,activity?.states ?? [],data?.hourly_battery?.recorded ?? []));
  const coords = fix.lat+","+fix.lng;
  const station = data?.sample_chargers?.[fix.observed_at];
  const search = "https://www.google.com/maps/search/?api=1&query=";
  return <div className="mt-4 grid gap-4 lg:grid-cols-[minmax(240px,2fr)_minmax(0,3fr)]">
    <div className="min-w-0 space-y-3">
      <label className="block text-xs text-text-dim">Recorded samples · IST ({fixes.length})
        <select className={field+" mt-1 block w-full"} value={index} onChange={e=>select(Number(e.target.value))}>
          {fixes.map((p,i)=><option key={p.observed_at} value={i}>{time.format(new Date(p.observed_at))} · {labels[i].label}</option>)}
        </select>
      </label>
      <div aria-live="polite"><strong className="text-xl">{labels[index].label}</strong><p className="mt-1 text-text-dim">{labels[index].reason}</p></div>
      <p className="font-mono text-xs">{fix.lat}, {fix.lng}</p>
      <div className="border-t border-bg-border pt-3">
        <p className="mb-1 text-xs text-text-dim">Nearest listed charger · Open Charge Map</p>
        {station ? <a className={link} href={station.source_url} target="_blank" rel="noreferrer">{station.name} · {station.distance_m.toLocaleString()} m straight-line</a> :
          data?.sample_chargers ? "No listing within 5 km." : "Catalogue unavailable."}
      </div>
      <Places key={coords} coords={coords} />
      <p className="text-xs text-text-dim">Geography is unverified. Nearby places cannot confirm parking or charging.</p>
    </div>
    <div className="min-w-0">
      <div className="relative flex min-h-72 items-center justify-center overflow-hidden rounded-xl border border-bg-border bg-black/10">
        {showMap ? <iframe title="Google Maps recorded position" className="h-72 w-full border-0" referrerPolicy="no-referrer"
          src={"https://www.google.com/maps?q="+coords+"&z=17&output=embed"}/> :
          <div className="max-w-xs p-5 text-center">
            <button className={field+" font-semibold hover:border-accent-teal"} onClick={()=>show(true)}>Show on Google Maps</button>
            <p className="mt-3 text-xs text-text-dim">Opening Maps shares the selected position and subsequent samples you select for this vehicle and day with Google.</p>
          </div>}
        {showMap && <span className="absolute left-3 bottom-7 rounded-lg bg-slate-950 px-3 py-2 text-xs font-bold text-white">{labels[index].label} · {time.format(new Date(fix.observed_at))} IST</span>}
      </div>
      <div className="mt-3 flex flex-wrap gap-3 text-xs"><a className={link} href={search+coords} target="_blank" rel="noreferrer">Open Google Maps ↗</a>Search nearby
        {["EV charging stations","Parking","Landmarks"].map(q=><a className={link} key={q} rel="noreferrer" target="_blank" href={search+encodeURIComponent(q+" near "+coords)}>{q} ↗</a>)}
      </div>
    </div>
  </div>;
}

function Places({coords}: {coords: string}) {
  const [result, setResult] = useState<ReturnType<typeof nearbyPlaces> | "loading" | "error" | null>(null);
  const [request, setRequest] = useState(0);
  useEffect(() => {
    if (!request) return;
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 15000);
    let active = true;
    const query = '[out:json][timeout:10];nwr(around:300,' + coords +
      ')["amenity"~"^(parking|charging_station)$"];out tags;';
    fetch("https://overpass-api.de/api/interpreter?data=" + encodeURIComponent(query), {
      signal: controller.signal, referrerPolicy: "no-referrer", credentials: "omit",
    }).then(async response => {
      if (!response.ok) throw new Error("Place search unavailable");
      const places = nearbyPlaces(await response.json());
      if (active) setResult(places);
    }).catch(() => { if (active) setResult("error"); }).finally(() => clearTimeout(timeout));
    return () => { active = false; clearTimeout(timeout); controller.abort(); };
  }, [coords, request]);
  return <div className="space-y-2 text-xs" aria-live="polite">
    {Array.isArray(result) ? <>
      <p>Mapped sites within 300 m · <a className={link} href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">© OpenStreetMap contributors</a></p>
      {result.map(group => <div key={group.label}>
        <strong>{group.label} · {group.count || "No listing found"}</strong>
        {group.listings.map(site => <a key={site.url} className={link+" block"} href={site.url} target="_blank" rel="noreferrer">
          {site.name} · {site.access || "Access unknown"} ↗
        </a>)}
      </div>)}
    </> : <>
      <button type="button" className={field} disabled={result==="loading"}
        onClick={() => { setResult("loading"); setRequest(n => n+1); }}>
        {result==="loading" ? "Searching…" : "Find parking and chargers within 300 m"}
      </button>
      <p className="text-text-dim">Search shares this position with OpenStreetMap’s Overpass service.</p>
      {result==="error" && <p>Search unavailable. Retry or use Google Maps below.</p>}
    </>}
  </div>;
}
