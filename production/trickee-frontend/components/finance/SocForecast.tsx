"use client";
import { SocEnergyPlanning } from "./SocEnergyPlanning";
import { useState } from "react";
import { useFinanceRead } from "@/hooks/useFinanceRead";
import { useFinance } from "./FinanceWorkspace";
import { DataChart, Disclosure, Metric, useDealer } from "./dealer";
import { downloadEstimateCsv } from "@/lib/finance-estimate-csv";

type Policy = { status: string; reason?: string; model_id?: string; model_version?: string; checksum?: string; predicted_soc: number | null; consumption_pp?: number; interval_low?: number | null; interval_high?: number | null; interval_note?: string };
type Forecast = { forecast_id: string; oem: string; issued_at: string; target_at: string; mode: string; observed_start_soc?: number; start_soc_age_s?: number; start_event_time?: string; start_available_at?: string; lead: Policy; shadow?: Policy; persistence_soc?: number; recent_trend_soc?: number; quality_flags?: string[]; preprocessing_version?: string; snapshot_digest?: string; profile: { mapping_version?: string }; score_records?: { actual_soc: number; offset_s: number; status: string }[] };
type Result = { status: string; reason?: string; experimental?: boolean; mode?: string; limitation?: string; forecasts: Forecast[]; measurements: { event_time: string; available_at: string; soc: number | null }[] };
const soc = (value: number | null | undefined) => value == null ? "Needs verification" : `${value.toFixed(2)}%`;
const time = (value?: string) => value ? new Date(value).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" }) : "Not recorded";

export function SocForecastPage() {
  const { data, error } = useDealer();
  const [chosen, choose] = useState("");
  if (error) return <p role="alert" className="f-error">{error}</p>;
  if (!data) return <p role="status">Loading vehicles…</p>;
  const selected = data.accounts.find((a) => a.asset_id === chosen) || data.accounts.find((a) => a.oem === "bajaj") || data.accounts[0];
  return <div className="f-page">
    <div className="f-page-head"><div><h1>Battery forecast</h1><p>Measured battery level and the experimental five-minute outlook</p></div><span className="f-status">Experimental</span></div>
    <label className="f-actions">Vehicle<select className="f-input" value={selected?.asset_id || ""} onChange={(e) => choose(e.target.value)}>{data.accounts.map((a) => <option key={a.asset_id} value={a.asset_id}>{a.customer || a.vehicle_ref} · {a.model || a.oem} · {a.vehicle_ref}</option>)}</select></label>
    {selected && <><SocEnergyPlanning assetId={selected.asset_id} /><SocForecastCard key={selected.asset_id} assetId={selected.asset_id} /></>}
  </div>;
}

export function SocForecastCard({ assetId, vehicleId }: { assetId?: string; vehicleId?: string }) {
  const { partnerId, revision, asOf } = useFinance();
  const [comparison, compare] = useState(false);
  const path = vehicleId ? `/soc5/vehicles/${encodeURIComponent(vehicleId)}?comparison=false` : partnerId && assetId ? `/finance/soc5?${new URLSearchParams({ partner_id: partnerId, asset_id: assetId, comparison: String(comparison) })}` : null;
  const { data, error } = useFinanceRead<Result>(path, revision, asOf);
  if (error) return <section className="f-card"><h3>Battery forecast</h3><p role="alert">{error}</p></section>;
  if (!data) return <p role="status">Loading battery forecast…</p>;
  const forecast = data.forecasts[0];
  if (!forecast) return <section className="f-card"><h3>Battery forecast</h3><strong>No compatible model result</strong><p>{data.reason || "Model evidence needs verification"}</p><small>Measured BMS SOC remains the operational reference. The dated trip budget remains available separately.</small></section>;
  const rows = new Map<number, { label: string; time: number; measured?: number | null; ensemble?: number | null; guarded?: number | null }>();
  for (const point of data.measurements) { const stamp = Date.parse(point.event_time);rows.set(stamp, { label: time(point.event_time), time: stamp, measured: point.soc }); }
  for (const f of data.forecasts) { const stamp = Date.parse(f.target_at);rows.set(stamp, { ...rows.get(stamp), label: time(f.target_at), time: stamp, ensemble: f.lead.status === "ok" ? f.lead.predicted_soc : null, ...(comparison ? { guarded: f.shadow?.status === "ok" ? f.shadow.predicted_soc : null } : {}) }); }
  const plotted = [...rows.values()].sort((a, b) => a.time - b.time);
  return <div className="f-page">
    <section className="f-card"><div className="f-section-head"><div><h3>Five-minute SOC outlook</h3><small>{forecast.mode === "archived_replay" ? "Archived data replay · Not a live vehicle reading" : "Experimental shadow pilot"}</small></div><span className="f-status">{forecast.lead.status === "ok" ? "Forecast available" : "Model evidence needs verification"}</span></div>
      <div className="f-metrics"><Metric label="Measured SOC at issue" value={soc(forecast.observed_start_soc)} note={time(forecast.start_event_time)} /><Metric label="Predicted SOC in 5 minutes" value={forecast.lead.status === "ok" ? soc(forecast.lead.predicted_soc) : "Needs verification"} note={`Target ${time(forecast.target_at)}`} /><Metric label="Predicted SOC change" value={forecast.lead.consumption_pp == null ? "Needs verification" : `${forecast.lead.consumption_pp.toFixed(2)} pp`} note="Expected change in charge" /><Metric label="Measured SOC age at issue" value={forecast.start_soc_age_s == null ? "Needs verification" : `${forecast.start_soc_age_s.toFixed(0)} seconds`} note={`Issued ${time(forecast.issued_at)}`} /></div>
      {forecast.lead.status !== "ok" && <p>{forecast.lead.reason}</p>}
      <p className="f-caption">Use measured SOC for vehicle operation. This forecast does not control charging, route safety or battery-health decisions.</p>
      <Disclosure title="Forecast details"><p>The forecast estimates battery charge five minutes ahead.</p></Disclosure>
      <div className="f-actions">{!vehicleId&&<label><input type="checkbox" checked={comparison} onChange={(e) => compare(e.target.checked)} /> Show pilot comparison</label>}<button type="button" className="f-button" onClick={() => downloadEstimateCsv([["Experimental SOC forecast", "Reported BMS SOC; not physical battery certification"], ["Mode", forecast.mode], ["Forecast", forecast.forecast_id], ["Issued", forecast.issued_at], ["Target", forecast.target_at], ["Measured at issue", forecast.observed_start_soc ?? "Needs verification"], ["Ensemble status", forecast.lead.status], ["Ensemble prediction", forecast.lead.predicted_soc ?? "Needs verification"], ["SOC consumption pp", forecast.lead.consumption_pp ?? "Needs verification"], ["Model checksum", forecast.lead.checksum || ""], ["Snapshot digest", forecast.snapshot_digest || ""], ["Preprocessing", forecast.preprocessing_version || ""], ["Mapping", forecast.profile.mapping_version || ""], ["Timestamp", "Measured SOC", "Ensemble target SOC", ...(comparison ? ["Guarded target SOC"] : [])], ...plotted.map((p) => [p.label, p.measured ?? "", p.ensemble ?? "", ...(comparison ? [p.guarded ?? ""] : [])])], "trickee-soc-forecast.csv")}>Download forecast CSV</button></div>
    </section>
    {comparison && forecast.shadow && <section className="f-card"><h3>Guarded pilot comparison</h3><div className="f-metrics"><Metric label="Guarded five-minute prediction" value={forecast.shadow.status === "ok" ? soc(forecast.shadow.predicted_soc) : "Needs verification"} note={forecast.shadow.reason || "Comparator · Same frozen inputs and target"} /><Metric label="Measured matched target" value={soc(forecast.score_records?.at(-1)?.status === "scored" ? forecast.score_records.at(-1)?.actual_soc : undefined)} note="Independent subsequent BMS observation" /></div><Disclosure title="Comparator model evidence"><p>{forecast.shadow.model_version} · {forecast.shadow.checksum}</p><p>{forecast.shadow.interval_note}</p></Disclosure></section>}
    <DataChart title="Measured SOC and five-minute forecast targets" displayDecimals={2} unit="SOC % · actual timestamps" pointsOnly yDomain={[0, 100]} data={plotted} keys={[{ key: "measured", name: "Measured SOC" }, { key: "ensemble", name: "Ensemble forecast at target" }, ...(comparison ? [{ key: "guarded", name: "Guarded comparison at target" }] : [])]} />
    {!vehicleId&&<Disclosure title="Pilot evaluation & coverage"><PilotMetrics mode={forecast.mode} /></Disclosure>}
  </div>;
}

type MetricsResult = { denominators: Record<string, number>; fleet_weighted: { n: number; mae_pp: number | null; rmse_pp: number | null; bias_pp: number | null; within_2: number | null; within_3: number | null }; oem_macro: { oems: number; within_2: number | null }; scored_coverage: number | null; operational_success_within_2: number | null; rows: { dimension: string; label: string; model: string; n: number; mae_pp: number | null; within_2: number | null; within_3: number | null }[]; timeline: { target_at: string; vehicle: string; lead_error_pp: number | null; shadow_error_pp: number | null }[]; uncertainty: { available: boolean; reason?: string; within_2_low?: number; within_2_high?: number }; note: string; retrospective_or_synthetic: boolean };
function PilotMetrics({ mode }: { mode: string }) {
  const { partnerId, revision, asOf } = useFinance();
  const { data, error } = useFinanceRead<MetricsResult>(`/finance/soc5/metrics?${new URLSearchParams({ partner_id: partnerId, mode })}`, revision, asOf);
  if (error) return <p role="alert">{error}</p>;
  if (!data) return <p role="status">Loading evaluation…</p>;
  const f = data.fleet_weighted, percent = (v: number | null | undefined) => v == null ? "Needs verification" : `${(v * 100).toFixed(2)}%`;
  return <><p>{data.retrospective_or_synthetic ? "Archived replay integration check · This is not prospective accuracy evidence." : "Prospective pilot · Qualification remains under review."}</p><div className="f-metrics"><Metric label="Scored forecasts" value={String(f.n)} /><Metric label="Mean absolute error" value={f.mae_pp == null ? "Needs verification" : `${f.mae_pp.toFixed(3)} pp`} /><Metric label="Within ±2 SOC points" value={percent(f.within_2)} /><Metric label="Within ±3 SOC points" value={percent(f.within_3)} /></div><p>RMSE {f.rmse_pp?.toFixed(3) ?? "Needs verification"} pp · Signed bias {f.bias_pp?.toFixed(3) ?? "Needs verification"} pp · Scored coverage {percent(data.scored_coverage)} · Failure-inclusive success {percent(data.operational_success_within_2)} · OEM macro within ±2 {percent(data.oem_macro.within_2)}.</p><div className="f-table-scroll" tabIndex={0}><table className="f-table"><thead><tr><th>OEM</th><th>Model</th><th>Scored</th><th>MAE pp</th><th>Within ±2</th><th>Within ±3</th></tr></thead><tbody>{data.rows.filter((r) => r.dimension === "oem").map((r) => <tr key={`${r.label}-${r.model}`}><td>{r.label}</td><td>{r.model}</td><td>{r.n}</td><td>{r.mae_pp?.toFixed(3) ?? "Needs verification"}</td><td>{percent(r.within_2)}</td><td>{percent(r.within_3)}</td></tr>)}</tbody></table></div><DataChart title="Forecast residuals by target time" displayDecimals={3} unit="SOC percentage points · forecast error" pointsOnly data={data.timeline.map((r) => ({ label: `${time(r.target_at)} · ${r.vehicle.slice(-6)}`, time: Date.parse(r.target_at), lead: r.lead_error_pp, shadow: r.shadow_error_pp }))} keys={[{ key: "lead", name: "Ensemble error" }, { key: "shadow", name: "Guarded error" }]} /><p>{data.uncertainty.available ? `Vehicle-day bootstrap interval within ±2: ${percent(data.uncertainty.within_2_low)}–${percent(data.uncertainty.within_2_high)}.` : data.uncertainty.reason}</p><p>{data.note}</p><Disclosure title="Opportunity, failure and label counts">{Object.entries(data.denominators).map(([key, value]) => <p key={key}>{key.replaceAll("_", " ")}: {value}</p>)}</Disclosure></>;
}
