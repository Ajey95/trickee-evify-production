"use client";
import { useEffect, useRef, useState } from "react";
import { fetcher } from "@/lib/api";
import type { ChargingCost } from "@/types/finance-charging";
import type { BillPhoto, CostInputs, CostSnapshot, EnergyInputs } from "@/types/charging-costing";
import { CostCard } from "./CostExplanation";
import { PriceCatalogue } from "./PriceCatalogue";

import { chargingEntryInputs } from "@/lib/charging-costing";
const toLocal = (s: string) => { const d = new Date(s); return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16); };
async function post<T>(path: string, body: unknown, signal?: AbortSignal) {
  const r = await fetcher<T>(`/mobile/finance/economics/${path}`, { method: "POST", body: JSON.stringify(body), cacheTtlMs: 0, signal });
  if (!r.success) throw new Error(r.error || "Could not save charging details"); return r.data;
}
export function DriverCostEntry({ assetId, existing, onSaved, onClose }: { assetId: string; existing?: ChargingCost; onSaved: () => void; onClose: () => void }) {
  const [cost, setCost] = useState<CostInputs>(() => chargingEntryInputs(existing));
  const [local, setLocal] = useState(() => { const at = chargingEntryInputs(existing).started_at; return at ? toLocal(at) : ""; });
  const [bill, setBill] = useState<BillPhoto | null>(existing?.bill || null), [preview, setPreview] = useState<CostSnapshot | null>(null), [error, setError] = useState(""), [busy, setBusy] = useState(false), [confirmed, setConfirmed] = useState(false), [replace, setReplace] = useState(false);
  const controller = useRef<AbortController | null>(null), action = useRef<string>("");
  // Account changes unmount this form; cancelling also prevents late uploads/saves updating its UI.
  const alive = useRef(true);
  useEffect(() => { alive.current = true; return () => { alive.current = false; controller.current?.abort(); }; }, []);
  const close = () => { alive.current = false; controller.current?.abort(); onClose(); };
  const change = (next: Partial<CostInputs>) => { setCost(v => ({ ...v, ...next })); setPreview(null); setConfirmed(false); action.current = ""; };
  const homeCharging = cost.source_kind === "driver_reported" && cost.operator === "Home";
  const selectSource = (source: string) => {
    if (source === "home") {
      change({ source_kind: "driver_reported", operator: "Home", station_name: "Home", reported_amount: null });
    } else {
      change({
        source_kind: source as CostInputs["source_kind"],
        ...(homeCharging ? { operator: source === "location_estimate" ? "ANERT" : "", station_name: "", reported_amount: null } : {}),
      });
    }
  };
  const energyChange = (key: keyof EnergyInputs, value: string) => change({ energy: { ...cost.energy, [key]: value } });
  const command = () => {
    if (!local || !cost.station_name.trim() || (!cost.latitude && !cost.longitude)) throw new Error("Enter the charging stop, coordinates and completed charging time");
    return { ...cost, started_at: new Date(local).toISOString(), evidence_kind: cost.source_kind === "driver_reported" ? cost.evidence_kind : "manual_entry", reported_amount: cost.source_kind === "driver_reported" ? cost.reported_amount : null };
  };
  const run = async (save: boolean) => {
    setBusy(true); setError(""); const c = new AbortController(); controller.current = c;
    try {
      const input = command();
      if (save) {
        if (!confirmed) throw new Error("Confirm the entered information before saving");
        if (!action.current) action.current = crypto.randomUUID();
        await post<ChargingCost>("cost-reports", { asset_id: assetId, session_id: existing?.session_id, action_id: action.current, expected_revision: existing?.revision || 0, cost: input, bill_id: input.source_kind === "driver_reported" && input.evidence_kind === "bill_photo" ? bill?.id : undefined, replace_reported: replace }, c.signal);
        if (!c.signal.aborted && alive.current) onSaved();
      } else { const result = await post<CostSnapshot>("cost-preview", { asset_id: assetId, cost: input }, c.signal); if (!c.signal.aborted && alive.current) setPreview(result); }
    } catch (e) { if (!c.signal.aborted && alive.current) setError(e instanceof Error ? e.message : "Check the charging details"); }
    finally { if (!c.signal.aborted && alive.current) setBusy(false); }
  };
  const upload = async (file?: File) => {
    if (!file) return; setBill(null); setPreview(null); setConfirmed(false); action.current = ""; setError("");
    if (file.size > 2 * 1024 * 1024 || !["image/jpeg", "image/png", "image/webp"].includes(file.type)) { setError("Choose a JPG, PNG or WebP photo up to 2 MB"); return; }
    setBusy(true); const c = new AbortController(); controller.current = c;
    try {
      const bytes = new Uint8Array(await file.arrayBuffer()); let raw = "";
      for (let n = 0; n < bytes.length; n += 8192) raw += String.fromCharCode(...bytes.subarray(n, n + 8192));
      const result = await post<BillPhoto>("bill-photos", { asset_id: assetId, filename: file.name, content_base64: btoa(raw) }, c.signal);
      if (!c.signal.aborted && alive.current) setBill(result);
    } catch (e) { if (!c.signal.aborted && alive.current) setError(e instanceof Error ? e.message : "Could not attach the bill"); }
    finally { if (!c.signal.aborted && alive.current) setBusy(false); }
  };
  return <section className="f-card f-page"><div className="f-section-head"><div><h2>{existing ? "Update charging cost" : "Add charging cost"}</h2><small>Driver report or published-price estimate</small></div><button type="button" className="f-button" onClick={close}>Cancel</button></div>
    <form onSubmit={e => { e.preventDefault(); void run(false); }} className="f-page"><fieldset disabled={busy} className="f-page">
      <div className="f-cost-fields"><label>Cost source<select className="f-input" value={homeCharging ? "home" : cost.source_kind} onChange={e => selectSource(e.target.value)}><option value="home">Home charging · reported amount</option><option value="driver_reported">Driver-reported amount</option><option value="location_estimate">Estimate from location & published tariff</option></select></label>
      {homeCharging && <p className="f-caption">Enter the amount for this session from your home electricity bill or meter record. Public station prices do not apply.</p>}
      {cost.source_kind === "driver_reported" && <><label>Evidence<select className="f-input" value={cost.evidence_kind} onChange={e => change({ evidence_kind: e.target.value as CostInputs["evidence_kind"] })}><option value="manual_entry">Manual entry</option><option value="bill_photo">Bill photo + confirmed amount</option></select></label><label>Reported total · INR<input required className="f-input" type="number" min="0" max="10000000" step="0.01" value={cost.reported_amount ?? ""} onChange={e => change({ reported_amount: e.target.value })} /></label></>}
      <label>Charging stop<input required className="f-input" maxLength={160} value={cost.station_name} onChange={e => change({ station_name: e.target.value })} /></label><label>Operator<input readOnly={homeCharging} required className="f-input" value={cost.operator} onChange={e => change({ operator: e.target.value })} /></label><label>Type<select className="f-input" value={cost.charger_type} onChange={e => change({ charger_type: e.target.value as "AC" | "DC" })}><option>AC</option><option>DC</option></select></label><label>Latitude<input required className="f-input" type="number" step="any" min="-90" max="90" value={cost.latitude || ""} onChange={e => change({ latitude: Number(e.target.value) })} /></label><label>Longitude<input required className="f-input" type="number" step="any" min="-180" max="180" value={cost.longitude || ""} onChange={e => change({ longitude: Number(e.target.value) })} /></label><label>Started · your local time<input required disabled={!!existing} className="f-input" type="datetime-local" value={local} onChange={e => { setLocal(e.target.value); setPreview(null); setConfirmed(false); action.current = ""; }} /></label><label>Charging duration · minutes<input required disabled={!!existing} className="f-input" type="number" min="1" max="1440" value={cost.duration_minutes} onChange={e => change({ duration_minutes: e.target.value })} /></label><label>Meter / bill energy · kWh (optional)<input className="f-input" type="number" min="0" max="10000" step="0.001" value={cost.meter_kwh ?? ""} onChange={e => change({ meter_kwh: e.target.value || null })} /></label></div>
      {cost.source_kind === "driver_reported" && cost.evidence_kind === "bill_photo" && <label>Bill photo · JPG, PNG or WebP, up to 2 MB<input required={!bill} type="file" accept="image/jpeg,image/png,image/webp" onChange={e => void upload(e.target.files?.[0])} /><small>{bill ? "Photo attached. Enter and confirm its total above." : "The amount is entered by you; the photo is supporting evidence."}</small></label>}
      <details className="f-disclosure"><summary>Energy estimate · driving, regeneration & charging losses</summary><p className="f-caption">These are editable assumptions. Meter kWh takes precedence for the purchase; charging losses are included once. Energy below covers work between charges.</p><div className="f-cost-fields">
        {([['distance_km','Work distance · km'],['baseline_wh_per_km','Reference consumption · Wh/km'],['duration_minutes','Driving duration · minutes'],['load_fraction','Payload fraction · 0 to 1'],['auxiliary_kw','Auxiliary power · kW'],['regen_fraction','Recovered traction fraction · 0 to 0.4'],['charging_efficiency','Charging efficiency · 0.5 to 1']] as const).map(([key,label]) => <label key={key}>{label}<input required type="number" step="any" min={key === "baseline_wh_per_km" ? "1" : key === "charging_efficiency" ? ".5" : "0"} max={key === "load_fraction" || key === "charging_efficiency" ? "1" : key === "regen_fraction" ? ".4" : undefined} className="f-input" value={cost.energy[key]} onChange={e => energyChange(key,e.target.value)} /></label>)}
        {([['driving_style','Driving style',['smooth','mixed','aggressive']],['traffic','Traffic',['light','mixed','heavy']],['terrain','Terrain',['flat','rolling','hilly']],['weather','Weather',['dry','wet']],['tyres','Tyre condition',['normal','low']]] as const).map(([key,label,options]) => <label key={key}>{label}<select className="f-input" value={cost.energy[key]} onChange={e => energyChange(key,e.target.value)}>{options.map(o => <option key={o}>{o}</option>)}</select></label>)}
      </div></details>
      <details className="f-disclosure"><summary>Other charging costs · fees, idle time & discounts</summary><div className="f-cost-fields">{([['session_fee','Additional session fee · INR'],['parking_fee','Parking · INR'],['idle_minutes','Idle minutes'],['idle_grace_minutes','Free idle minutes'],['idle_fee_per_minute','Idle fee · INR/min'],['extra_tax_percent','Additional tax · %'],['discount_amount','Discount · INR']] as const).map(([key,label]) => <label key={key}>{label}<input className="f-input" type="number" min="0" step="0.01" value={cost[key]} onChange={e => change({ [key]: e.target.value })} /></label>)}</div><small>Published ANERT rates already include their stated duty and service charge. Add only separately applicable extras. A driver-reported total remains the amount you entered.</small></details>
      {!homeCharging && <><PriceCatalogue driver /><p className="f-caption">Published estimates match the listed operator and reference areas. Other operators and locations use a driver-reported amount until an applicable price source is added.</p></>}<button type="submit" className="f-button">{busy ? "Working…" : "Preview calculation"}</button>
    </fieldset></form>
    {error && <p className="f-error" role="alert">{error}</p>}
    {preview && <><CostCard cost={preview} assetId={assetId} bill={cost.evidence_kind === "bill_photo" ? bill : null} driver /><label className="f-cost-check"><input type="checkbox" checked={confirmed} onChange={e => setConfirmed(e.target.checked)} />I confirm the completed charging time, source and amount. This is a driver report or estimate.</label>{existing?.status === "manual" && cost.source_kind === "location_estimate" && <label className="f-cost-check"><input type="checkbox" checked={replace} onChange={e => setReplace(e.target.checked)} />Replace the reported amount with an estimate and reverse its charging-expense entry.</label>}<button className="f-button primary" disabled={busy || !confirmed || (!!existing && existing.status === "manual" && cost.source_kind === "location_estimate" && !replace)} onClick={() => void run(true)}>Save charging cost</button></>}
  </section>;
}
