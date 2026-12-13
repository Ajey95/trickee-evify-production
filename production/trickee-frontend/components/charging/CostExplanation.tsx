"use client";
import { useEffect, useState } from "react";
import Image from "next/image";
import { fetcher } from "@/lib/api";
import type { BillPhoto, CostSnapshot, EnergyBreakdown } from "@/types/charging-costing";

const money = (v: string | number, currency = "INR") => new Intl.NumberFormat("en-IN", { style: "currency", currency, maximumFractionDigits: 2 }).format(Number(v));
const num = (v: string) => Number(v).toLocaleString("en-IN", { maximumFractionDigits: 3 });
export function EnergyExplanation({ energy, compact = false }: { energy: EnergyBreakdown; compact?: boolean }) {
  const e = energy, i = e.inputs;
  const [picked, pick] = useState<string | null>(null);
  const readings = [
    ["Battery used", e.net_battery_kwh, "Energy drawn from the battery during the trip."],
    ["Regen recovered", e.regen_kwh, "Energy returned to the battery during braking."],
    ["Charging loss", e.charging_loss_kwh, "Energy lost while charging the battery."],
  ];
  const selected = readings.find(([name]) => name === picked);
  const explanation = <p className="f-caption" aria-live="polite">{selected
    ? <><strong>{selected[0]} · {num(selected[1])} kWh</strong> — {selected[2]}</>
    : "Driving conditions affect battery use. Braking can recover some energy."}</p>;
  return <div className="f-page">
    <div className="f-cost-energy" role="group" aria-label="Trip energy in kWh">
      {readings.map(([label, v]) => <button key={label} type="button" aria-pressed={picked === label}
        onClick={() => pick(picked === label ? null : label)}>
        <span>{label}</span>
        <i style={{ width: `${Math.max(0, Math.min(100, Number(v) / Math.max(.001, Number(e.wall_equivalent_kwh)) * 100))}%` }} />
        <b>{num(v)} kWh</b>
      </button>)}
    </div>
    {!compact && <p>Distance {num(i.distance_km)} km</p>}
    {explanation}
  </div>;
}

function BillViewer({ bill, assetId, partnerId, driver }: { bill: BillPhoto; assetId: string; partnerId?: string; driver?: boolean }) {
  const [open, setOpen] = useState(false), [src, setSrc] = useState(""), [error, setError] = useState("");
  useEffect(() => {
    const c = new AbortController(); setSrc(""); setError("");
    if (open) {
      const query = new URLSearchParams({ asset_id: assetId, ...(!driver && partnerId ? { partner_id: partnerId } : {}) });
      fetcher<BillPhoto & { content_base64: string }>(`${driver ? "/mobile/finance" : "/finance"}/economics/bill-photos/${encodeURIComponent(bill.id)}?${query}`, { signal: c.signal, cacheTtlMs: 0, cache: "no-store" }).then(r => {
        if (c.signal.aborted) return;
        if (r.success) setSrc(`data:image/jpeg;base64,${r.data.content_base64}`); else setError(r.error || "Could not open the bill");
      }).catch(() => { if (!c.signal.aborted) setError("Could not open the bill"); });
    }
    return () => c.abort();
  }, [open, assetId, partnerId, driver, bill.id]);
  return <div><button type="button" className="f-button" aria-expanded={open} onClick={() => setOpen(v => !v)}>{open ? "Close bill photo" : "View bill photo"}</button>{open && <div className="f-page">{error ? <p role="alert">{error}</p> : src ? <Image unoptimized width={bill.width} height={bill.height} src={src} alt={bill.provenance === "declared_demo_bill" ? "Assumed charging bill example, not a payment receipt" : "Driver-supplied charging bill, unverified"} className="f-bill-image" /> : <p role="status">Opening private bill…</p>}<small>{bill.provenance === "declared_demo_bill" ? "Assumed bill example" : "Driver-supplied photo"} · Amount confirmed by the driver; payment has not been verified.</small></div>}</div>;
}

export function CostExplanation({ cost, bill, assetId, partnerId, driver }: { cost: CostSnapshot; bill?: BillPhoto | null; assetId: string; partnerId?: string; driver?: boolean }) {
  const r = cost.reference_estimate;
  return <div className="f-page">
    <p className="f-caption">{cost.provenance === "declared_scenario" && "Assumed record · "}{cost.source_kind === "planning_assumption" ? "Assumed charging allowance; tariff geography and a station visit are unconfirmed." : cost.source_kind === "driver_reported" ? "Driver-reported amount; not a verified operator payment." : "Published-tariff estimate; not a bill or payment."}</p>
    <dl className="f-facts"><div><dt>Station energy</dt><dd>{num(cost.wall_kwh)} kWh</dd></div><div><dt>Energy basis</dt><dd>{cost.quantity_basis === "station_meter" ? "Driver-entered meter kWh; losses already included" : "Includes estimated charging losses"}</dd></div><div><dt>Reported / estimated total</dt><dd>{money(cost.amount, cost.currency)}</dd></div><div><dt>Charging type / duration</dt><dd>{cost.inputs.charger_type} · {cost.inputs.duration_minutes} min</dd></div></dl>
    {cost.ledger_amount_differs && <p role="status">The latest ledger correction is {money(cost.amount)}. The original driver report was {money(cost.original_reported_amount || "0")}.</p>}
    {cost.location.maps_url?<a href={cost.location.maps_url} target="_blank" rel="noopener noreferrer">{cost.location.station_name} · Open location ↗</a>:<p className="f-caption">Location: estimated work area. Geographic applicability needs verification.</p>}
    {r ? <details className="f-disclosure"><summary>{cost.source_kind === "planning_assumption" ? "Assumed rate" : cost.source_kind === "driver_reported" ? "Compare with published-price estimate" : "Price details"} · {money(r.amount)}</summary><div className="f-page"><p>Prices depend on charging time and applicable fees.</p><p className="f-caption">{cost.extra_fee_note}</p><a href={r.source_url} target="_blank" rel="noopener noreferrer">{r.source_title} ↗</a><small>Published {r.source_published_on} · Checked {r.source_checked_on}</small><p className="f-caption">{r.source_note}</p></div></details> : <p className="f-caption">{cost.reference_note}</p>}
    <details className="f-disclosure"><summary>Energy, driving style & regeneration</summary><EnergyExplanation energy={cost.energy} /></details>
    {bill && <BillViewer key={`${partnerId}:${assetId}:${bill.id}`} {...{ bill, assetId, partnerId, driver }} />}
  </div>;
}

export function CostCard({ cost, title, ...props }: { cost: CostSnapshot; title?: string; bill?: BillPhoto | null; assetId: string; partnerId?: string; driver?: boolean }) {
  return <article className="f-card f-page"><div className="f-section-head"><div><small>{cost.source_kind === "planning_assumption" ? "Assumed rate · Estimated inventory refill" : cost.source_kind === "driver_reported" ? cost.evidence_kind === "bill_photo" ? "Driver report · Bill photo" : "Driver report · Manual entry" : "Location estimate · Published tariff"}</small><h3>{title || cost.location.station_name}</h3></div><strong className="f-cost-amount">{money(cost.amount, cost.currency)}</strong></div><p className="f-caption">{cost.location.station_name} · {num(cost.wall_kwh)} kWh · {cost.inputs.charger_type}</p><details className="f-disclosure"><summary>See price details</summary><CostExplanation cost={cost} {...props} /></details></article>;
}
