"use client";
import { useEffect, useRef, useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import { RoleGuard } from "@/components/layout/RoleGuard";
import { fetcher, downloadAuthenticated } from "@/lib/api";
import { useFinance } from "@/components/finance/FinanceWorkspace";
import { useFinanceRead } from "@/hooks/useFinanceRead";
import { amount, day, DataChart, ExportButton, Metric, useDealer } from "@/components/finance/dealer";
import type { ChargingCost } from "@/types/finance-charging";
import { CostCard } from "./CostExplanation";
import { DriverCostEntry } from "./DriverCostEntry";
import { PriceCatalogue } from "./PriceCatalogue";
import "@/components/finance/finance-product.css";

type Reports = { items: ChargingCost[]; total: number };
type Asset = { id: string; label: string; partner_id: string; partner_name: string; can_write: boolean };
export function ReportList({ items, partnerId, driver, onEdit }: { items: ChargingCost[]; partnerId?: string; driver?: boolean; onEdit?: (r: ChargingCost) => void }) {
  const [visible, setVisible] = useState(8);
  return <>
    <div className="f-cost-grid f-scroll-list" tabIndex={0} role="region" aria-label="Charging cost records" onScroll={e=>{const el=e.currentTarget;if(el.scrollHeight-el.scrollTop-el.clientHeight<80)setVisible(n=>Math.min(items.length,n+8));}}>{items.slice(0,visible).map(r => <div key={r.session_id} className="f-page">
      {r.costing ? <CostCard cost={r.costing} bill={r.bill} assetId={r.asset_id} partnerId={partnerId} driver={driver} title={`${r.local_date} · ${r.location.station_name || "Charging stop"}`} /> :
        <article className="f-card f-page"><div className="f-section-head"><div><small>Recorded charging stop</small><h3>{r.location.station_name || "Charging stop"}</h3></div><strong>{r.amount == null ? "Cost to record" : amount(r.amount, r.currency)}</strong></div><p>{r.local_date} · {r.duration_minutes} min</p><small>{r.amount == null ? "Add a driver amount, bill photo or published-price estimate for this stop." : r.status === "manual" ? "Driver-reported amount" : "Earlier price estimate"}</small></article>}
      {driver && r.can_edit && <button className="f-button" onClick={() => onEdit?.(r)}>{r.costing ? "Update this stop" : "Add cost / bill to this stop"}</button>}
    </div>)}</div>
    <p className="f-caption" role="status">{Math.min(visible,items.length)} of {items.length} charging records{visible<items.length?" · scroll down for more":""}</p>
  </>;
}
export function ChargingCostTotals({ items }: { items: ChargingCost[] }) {
  const reported = items.filter(r => r.costing?.source_kind === "driver_reported"), estimates = items.filter(r => r.costing?.source_kind === "location_estimate"), planning = items.filter(r => r.costing?.source_kind === "planning_assumption");
  const total = (rows: ChargingCost[]) => rows.reduce((n, r) => n + Number(r.costing?.amount || 0), 0);
  return <><div className="f-metrics"><Metric label="Driver-reported charges" value={amount(total(reported))} note={`${reported.length} entries · unverified reports`} /><Metric label="Location estimates" value={amount(total(estimates))} note={`${estimates.length} entries · not payments`} /><Metric label="Estimated charging purchases" value={amount(total(planning))} note={`${planning.length} assumed inventory refills · planning rate`} /><Metric label="Charging energy" value={`${items.reduce((n, r) => n + Number(r.costing?.wall_kwh || 0), 0).toFixed(2)} kWh`} note="Driver-entered meter or modelled wall energy" /></div>{items.length > 0 && <DataChart title="Charging cost by source" xLabel="Cost source" unit="INR" bar data={[{ label: "Driver reported", value: total(reported) }, { label: "Location estimate", value: total(estimates) }, { label: "Estimated purchases", value: total(planning) }]} />}</>;
}
export function FinanceChargingCosts() {
  const { partnerId, asOf } = useFinance();
  return partnerId ? <FinanceCosts key={`${partnerId}:${asOf}`} partnerId={partnerId} /> : <p role="status">Choose a finance company</p>;
}
function FinanceCosts({ partnerId }: { partnerId: string }) {
  const { revision, asOf, start, end } = useFinance();
  const { data, error: dealerError } = useDealer();
  const [asset, setAsset] = useState("");
  const query = new URLSearchParams({ partner_id: partnerId, ...(asset ? { asset_id: asset } : {}), ...(start ? {start:start.slice(0,10)} : {}), ...(end ? {end:end.slice(0,10)} : {}) }).toString();
  const { data: reports, error } = useFinanceRead<Reports>(`/finance/economics/cost-reports?${query}`, revision, asOf);
  const items = reports?.items || [];
  return <div className="f-page"><div className="f-section-head"><div><h1>Charging costs</h1><p className="f-caption">Driver reports, bill evidence and location-based estimates · {start && end ? `${day(start)} – ${day(end)}` : "Current month"}</p></div><ExportButton path={`/finance/economics/cost-reports.csv?${query}`} label="Download costs CSV" filename="charging-costs.csv" /></div><PriceCatalogue /><label>Vehicle<select className="f-input" value={asset} onChange={e => setAsset(e.target.value)}><option value="">All vehicles</option>{data?.accounts.map(a => <option key={a.asset_id} value={a.asset_id}>{a.oem} · {a.customer} · {a.vehicle_ref}</option>)}</select></label>{(error || dealerError) && <p role="alert" className="f-error">{error || dealerError}</p>}{!reports && !error ? <p role="status">Loading charging costs…</p> : <><ChargingCostTotals items={items} />{items.length ? <ReportList key={query} items={items} partnerId={partnerId} /> : <section className="f-card"><h3>No charging reports in this period</h3><p>Driver entries and applicable published-price estimates appear here after they are recorded.</p></section>}</>}</div>;
}
export function DriverChargingCosts() {
  const { user } = useAuth();const reauthorizing=false;
  return <RoleGuard allowedRoles={["driver"]}><div className="finance-product"><div className="f-page" style={{ padding: 24 }}><DriverCosts key={`${user?.id}:${reauthorizing}`} /></div></div></RoleGuard>;
}
function DriverCosts() {
  const [assets, setAssets] = useState<Asset[]>([]), [assetId, setAsset] = useState(""), [reports, setReports] = useState<Reports | null>(null), [error, setError] = useState(""), [entry, setEntry] = useState<ChargingCost | "new" | null>(null), [revision, refresh] = useState(0), [downloading, setDownloading] = useState(false);
  const current = useRef(true); useEffect(() => { current.current = true; return () => { current.current = false; }; }, []);
  useEffect(() => { const c = new AbortController(); fetcher<{ assets: Asset[] }>("/mobile/finance/economics/context", { signal: c.signal, cacheTtlMs: 0 }).then(r => { if (c.signal.aborted) return; if (r.success) { setAssets(r.data.assets); setAsset(r.data.assets[0]?.id || ""); } else setError(r.error || "Could not load your finance vehicles"); }).catch(() => { if (!c.signal.aborted) setError("Could not load your finance vehicles"); }); return () => c.abort(); }, []);
  useEffect(() => { const c = new AbortController(); setReports(null); setEntry(null); setError(""); if (assetId) fetcher<Reports>(`/mobile/finance/economics/cost-reports?asset_id=${encodeURIComponent(assetId)}`, { signal: c.signal, cacheTtlMs: 0, cache: "no-store" }).then(r => { if (!c.signal.aborted) { if (r.success) setReports(r.data); else setError(r.error || "Could not load charging reports"); } }).catch(() => { if (!c.signal.aborted) setError("Could not load charging reports"); }); return () => c.abort(); }, [assetId, revision]);
  const { user } = useAuth();const reauthorizing=false;
  const selected = assets.find(a => a.id === assetId), items = reports?.items || [];
  const download = async () => { setDownloading(true); setError(""); const id = assetId; try { await downloadAuthenticated(`/mobile/finance/economics/cost-reports.csv?asset_id=${encodeURIComponent(id)}`, "my-charging-costs.csv", () => current.current && id === assetId); } catch (e) { if (current.current) setError(e instanceof Error ? e.message : "Download failed"); } finally { if (current.current) setDownloading(false); } };
  return <><div className="f-section-head"><div><h1>My charging costs</h1><p className="f-caption">Keep your daily work costs clear · Current month</p></div><div className="f-actions"><button className="f-button" disabled={!assetId || downloading} onClick={() => void download()}>Download costs CSV</button><button className="f-button primary" disabled={!selected?.can_write || user?.access_mode === "read_only" || entry !== null} onClick={() => setEntry("new")}>Add charging cost</button></div></div><label>Your vehicle<select disabled={downloading} className="f-input" value={assetId} onChange={e => setAsset(e.target.value)}>{assets.map(a => <option key={a.id} value={a.id}>{a.label} · {a.partner_name}{!a.can_write ? " · Past assignment" : ""}</option>)}</select></label>{error && <p className="f-error" role="alert">{error}</p>}{entry && selected && <DriverCostEntry key={`${assetId}:${entry === "new" ? "new" : entry.session_id}`} assetId={assetId} existing={entry === "new" ? undefined : entry} onClose={() => setEntry(null)} onSaved={() => { setEntry(null); refresh(n => n + 1); }} />}{reports ? <><ChargingCostTotals items={items} />{items.length ? <ReportList key={`${assetId}:${revision}`} items={items.map(r => ({ ...r, can_edit: r.can_edit && user?.access_mode !== "read_only" }))} driver onEdit={setEntry} /> : <section className="f-card"><h3>Record your first charging cost</h3><p>Enter the amount yourself, attach a bill photo, or calculate an estimate from a cited tariff.</p></section>}</> : assetId ? <p role="status">Loading your costs…</p> : <p>Your assigned finance vehicle will appear here when it is enrolled.</p>}</>;
}
