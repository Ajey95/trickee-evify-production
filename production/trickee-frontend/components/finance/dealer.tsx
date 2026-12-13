"use client";
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  Bar,
  BarChart,
  Brush,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useFinanceRead } from "@/hooks/useFinanceRead";
import { chartBounds, zoomChart, type ChartWindow } from "@/lib/chart-window";
import { downloadAuthenticated } from "@/lib/api";
import { useFinance } from "./FinanceWorkspace";
import type { VehicleLoanEstimate } from "@/types/finance-loan";
import type { DrivingScore, VehicleInsuranceEstimate } from "@/types/finance-insurance";
import type { HistoryAsset } from "@/types/finance";
import type { EmiOutlook } from "@/types/finance-outlook";

export type Scenario = {
  cash_scenario?: {
    basis: string; state: string; opening_cash: string; settlement_delay_days: number;
    daily_payout: string; daily_charging_purchases: string; daily_other_cost: string;
    minimum_balance: string | null; method: string; source_note: string;
    prior_obligations: {date:string;amount:string;label:string}[];
    rows: {date:string;opening:string|null;receipts:string;charging_purchases:string;other_work_cost:string;prior_obligations:string;emi_due:string|null;closing:string|null}[];
  } | null;
  charts: {
    projection: { label: string; projected_net: string }[];
    daily: {
      label: string;
      payout: string;
      net: string | null;
      km: number;
      avoided_kg: number | null;
    }[];
    scenarios: {
      label: string;
      contribution: string | null;
      required_km: number | null;
      capacity_km: number | null;
    }[];
  };
  distance_km: number;
  payout: string;
  costs: string | null;
  net: string | null;
  net_per_km: string | null;
  required_km: number | null;
  capacity_km: number | null;
  funding: string;
  remaining_days: number;
  routes: {
    name: string;
    km: number;
    wh_per_km: number;
    range_km: number | null;
    arrival_soc: number;
    minutes: number;
  }[];
  usable_kwh: number | null;
  soc: number | null;
  reserve: number | null;
  weekly: { label: string; km: number; net: number | null }[];
  carbon: {
    fuel_kg: number;
    grid_kg: number | null;
    avoided_kg: number | null;
    energy_kwh: number | null;
    fuel_factor: string;
    grid_factor: string;
    status: string;
  };
  insurance: VehicleInsuranceEstimate | null;
  maintenance: {
    interval_days: number;
    status: string;
    next_date: string;
    last_service: string;
    service: string;
    history: { date: string; work: string; status: string }[];
  };
  rewards: {
    status: string;
    eligible_trips: number;
    benefit: string;
    events: { date: string; action: string; reference: string }[];
  };
  sharing: string;
  method: Record<string, string>;
};
export type ActivityAlignment = { version: string; observed_days?: number; start: string; end: string; observed_km: string; estimated_km: string; total_km: string; dataset_as_of?: string; rates?: Record<string,string> };
export type Account = {
  alignment?: ActivityAlignment;
  emi_outlook?: EmiOutlook | null;
  driving_score?: DrivingScore | null;
  insurance_estimate?: VehicleInsuranceEstimate | null;
  loan_estimate?: VehicleLoanEstimate | null;
  has_history: boolean;
  asset_id: string;
  vehicle: string;
  vehicle_ref: string;
  oem: string;
  model: string | null;
  customer: string | null;
  account_ref: string | null;
  owner: string | null;
  status: string;
  due_date: string | null;
  follow_up_date: string | null;
  repayment_scenario?: { kind: string; label: string; description: string; reporting_date: string; recorded_start: string; recorded_end: string };
  balance: string | null;
  instalment_balance: string | null;
  overdue_balance: string | null;
  scheduled: string | null;
  paid: string | null;
  source_as_of: string | null;
  source_ref: string | null;
  steps: string[];
  suggestion: string | null;
  days_past_due: number | null;
  currency: string;
  payments: {
    instalment_ref: string;
    due_date: string;
    scheduled_amount: string;
    confirmed_paid: string | null;
    outstanding: string | null;
    verification: string;
    receipt_ref: string;
    kind: string;
  }[];
  work: Scenario | null;
  days: {
    date: string;
    km: string;
    payout: string;
    cost: string | null;
    energy_kwh: string | null;
    alignment?: { version: string; observed_available: boolean; observed_km: string; estimated_km: string; total_km: string; estimate_basis: string; dataset_as_of?: string; source_hash?: string };
    detail_available?: boolean;
    summary?: {
      trip_count: number;
      gross: string;
      payout: string;
      operating_net: string;
      fees: string;
      charging_cash: string;
      other_cost: string;
      work_cash_surplus: string;
    } | null;
  }[];
  demo: boolean;
};
export type Dealer = {
  work_window?: {start:string;end:string}; alignment_version?: string|null;
  partner_id: string;
  demo: boolean;
  as_of: string;
  month: string;
  currency: string;
  has_statement: boolean;
  statement_revision: string | null;
  source_as_of: string | null;
  accounts: Account[];
  summary_counts: Record<string, number | null>;
  counts: Record<string, number>;
  total_accounts: number;
  summary: {
    overdue: string | null;
    due_today: string | null;
    due_soon: string | null;
    collected: string | null;
    expected: string | null;
  };
  daily: { date: string; expected: string; received: string | null }[];
  ageing: { label: string; count: number }[];
};
export function useDealer(assetId?: string, oem?: string) {
  const { partnerId, revision, asOf, start, end } = useFinance();
  return useFinanceRead<Dealer>(partnerId ? `/finance/dealer?${new URLSearchParams({ partner_id: partnerId, ...(assetId ? { asset_id: assetId } : {}), ...(oem ? { oem } : {}), ...(start ? {start:start.slice(0,10)} : {}), ...(end ? {end:end.slice(0,10)} : {}) })}` : null, revision, asOf);
}
export const amount = (
  value: string | number | null | undefined,
  currency = "INR",
) =>
  value == null
    ? "Needs verification"
    : new Intl.NumberFormat("en-IN", {
        style: "currency",
        currency,
        maximumFractionDigits: 2,
        minimumFractionDigits: 0,
      }).format(Number(value));
export const count = (value: number | null | undefined) =>
  value == null
    ? "Not available"
    : value.toLocaleString("en-IN", { maximumFractionDigits: 1 });
export const day = (value: string | null | undefined) =>
  value
    ? new Date(
        value.includes("T") ? value : value + "T12:00:00",
      ).toLocaleDateString("en-IN", {
        timeZone: "Asia/Kolkata",
        day: "numeric",
        month: "short",
        year: "numeric",
      })
    : "Not recorded";
export const companyName = (oem: string) =>
  ({
    bajaj: "Bajaj",
    euler: "Euler",
    jsa: "JSA",
    mahindra: "Mahindra",
    montra: "Montra",
    piaggio: "Piaggio",
    unmapped: "Other vehicles",
  })[oem] || oem;
const statuses: Record<string, string> = {
  overdue: "Overdue",
  due_today: "Due today",
  due_soon: "Due soon",
  verification: "Needs verification",
  no_balance: "Paid",
  future: "Upcoming",
  unknown: "Needs verification",
  covered: "Covered",
  tight: "Tight",
  shortfall: "Shortfall",
  on_track: "On track",
  projected_gap: "Projected gap",
  needs_data: "Needs verification",
};
export function historyDistance(asset: Pick<HistoryAsset, "distance_km"> & {distance_status?: string}) {
  if (asset.distance_km == null) return "Needs verification";
  return `${count(asset.distance_km)} km${asset.distance_status === "partial" ? " · partial" : ""}`;
}
export function Status({ value, provenance }: { value: string; provenance?: string }) {
  return (
    <span className={`f-status f-status-${value}`}>
      {provenance === "declared_scenario" && ["on_track", "tight", "projected_gap", "needs_data"].includes(value) ? "Estimated · " : ""}{statuses[value] || value.replaceAll("_", " ")}
    </span>
  );
}
export function Metric({
  label,
  value,
  note,
  tone,
  href,
}: {
  label: string;
  value: string;
  note?: string;
  tone?: string;
  href?: string;
}) {
  const body = (
    <>
      <span className="f-metric-label">{label}</span>
      <strong>{value}</strong>
      {note && <small>{note}</small>}
    </>
  );
  return href ? (
    <Link className={`f-metric ${tone || ""}`} href={href}>
      {body}
    </Link>
  ) : (
    <div className={`f-metric ${tone || ""}`}>{body}</div>
  );
}
export function Disclosure({
  title = "About this estimate",
  detailsRef,
  children,
}: {
  title?: string;
  detailsRef?: React.Ref<HTMLDetailsElement>;
  children: React.ReactNode;
}) {
  const [open, setOpen] = useState(false);
  return (
    <details
      ref={detailsRef}
      className="f-disclosure"
      onToggle={(e) => setOpen(e.currentTarget.open)}
    >
      <summary>{title}</summary>
      {open && <div className="f-disclosure-body">{children}</div>}
    </details>
  );
}
export function ExportButton({
  path,
  label = "Download CSV",
  filename = "trickee-finance.csv",
}: {
  path: string;
  label?: string;
  filename?: string;
}) {
  const [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const { partnerId, revision } = useFinance();
  const live = useRef(true),
    scope = JSON.stringify([path, partnerId, revision]),
    active = useRef(scope);
  active.current = scope;
  useEffect(() => {
    live.current = true;
    return () => {
      live.current = false;
    };
  }, []);
  useEffect(() => {
    setBusy(false);
    setError("");
  }, [scope]);
  return (
    <span className="f-export">
      <button
        className="f-button"
        disabled={busy}
        onClick={async () => {
          setBusy(true);
          setError("");
          try {
            await downloadAuthenticated(
              path,
              filename,
              () => live.current && active.current === scope,
            );
          } catch (e) {
            if (live.current && active.current === scope)
              setError((e as Error).message);
          } finally {
            if (live.current && active.current === scope) setBusy(false);
          }
        }}
      >
        {busy ? "Preparing…" : label}
      </button>
      {error && <span role="alert">{error}</span>}
    </span>
  );
}
type ChartRow = {
  label: string;
  time?: number;
  evidence?: Record<string, unknown>;
  [key: string]: string | number | null | undefined | Record<string, unknown>;
};
const formatRawReading = (value: number) => value.toLocaleString("en-IN", {
  maximumSignificantDigits: 12, useGrouping: false,
});

export function DataChart({
  title,
  data,
  keys = [{ key: "value", name: "Value" }],
  bar = false,
  unit = "",
  xLabel,
  totalColumns = [],
  displayDecimals,
  xDomain,
  waterfall = false,
  pointsOnly = false,
  yDomain,
}: {
  title: string;
  data: ChartRow[];
  keys?: { key: string; name: string }[];
  bar?: boolean;
  unit?: string;
  xLabel?: string;
  totalColumns?: string[];
  displayDecimals?: 2 | 3;
  xDomain?: [number, number];
  waterfall?: boolean;
  pointsOnly?: boolean;
  yDomain?: [number, number];
}) {
  const { partner } = useFinance();
  const formatReading = (value: number) => displayDecimals == null
    ? formatRawReading(value)
    : value.toLocaleString("en-IN", {maximumFractionDigits: displayDecimals, useGrouping: false});
  const [window, changeWindow] = useState<ChartWindow>(null);
  const [selection, select] = useState<number | null>(null);
  const pointer = useRef<{x: number; y: number} | null>(null);
  const [series, setSeries] = useState<string | null>(null);
  const details = useRef<HTMLDetailsElement>(null);
  function setWindow(next: ChartWindow) {
    select(null);
    changeWindow(next);
  }
  const temporal = data.some((d) => typeof d.time === "number");
  const bounds = chartBounds(data.length, window);
  const zoomed = bounds.count < data.length;
  const times = data.slice(bounds.start, bounds.end + 1).flatMap((row) => typeof row.time === "number" ? [row.time] : []);
  const intraday = times.length > 1 && Math.max(...times) - Math.min(...times) < 86_400_000;
  const domain: [number, number] | [string, string] = zoomed && times.length ? [Math.min(...times), Math.max(...times)] : xDomain || ["dataMin", "dataMax"];
  const xAxis = xLabel ?? (temporal ? "Date and time" : "Date");
  const suffix = unit ? " (" + unit.split(" · ")[0] + ")" : "";
  const visible = data.slice(bounds.start, bounds.end + 1);
  const selected = selection != null && selection >= bounds.start && selection <= bounds.end
    ? data[selection] : null;
  const rows = selected ? [selected] : visible;
  const columns = selected && series ? keys.filter(k => k.key === series) : keys;
  // Only additive series opt in. A chart click or zoom changes rows, never the denominator.
  const totals = new Map<string, string>();
  for (const {key} of columns) {
    if (!totalColumns.includes(key)) continue;
    const amounts = data.flatMap(row => {
      const value = row[key];
      if (value == null || value === "") return [];
      return [Number(value)];
    });
    if (amounts.some(value => !Number.isFinite(value) || value < 0)) continue;
    const sum = amounts.reduce((total, value) => total + value, 0);
    if (sum > 0) totals.set(key, formatReading(sum));
  }
  const hasSource = rows.some(row => row.evidence);
  function inspect(index: number, key?: string) {
    if (!Number.isInteger(index) || index < bounds.start || index > bounds.end) return;
    select(index);
    setSeries(key ?? null);
    if (details.current) details.current.open = true;
  }
  function clickPoint(point: {activeTooltipIndex?: number; activePayload?: {payload?: unknown}[]} | null, event?: {target?: EventTarget | null}) {
    if (!point) return;
    const index = visible.findIndex(row => row === point.activePayload?.[0]?.payload);
    const match = index >= 0 ? index : point.activeTooltipIndex;
    if (match == null || match < 0 || match >= visible.length) return;
    // A line segment between dots still belongs to a single series.
    const target = event?.target as Element | undefined;
    const line = target?.closest?.(".recharts-line");
    const key = line ? keys.find((_, i) => line.classList.contains(`finance-series-${i}`))?.key : undefined;
    // Recharts reports the nearest tick even for empty grid space and the brush.
    // Bars and dots handle their own clicks. Only curves use the chart fallback.
    if (target && (!key || !target.closest?.(".recharts-line-curve"))) return;
    if (key && visible[match][key] == null) return;
    inspect(bounds.start + match, key);
  }
  const brush = data.length > 1 ? <Brush ariaLabel={`${title} zoom range`} dataKey="label" height={26} travellerWidth={10} stroke="#07877b" fill="var(--bg-primary)" startIndex={bounds.start} endIndex={bounds.end} onChange={({ startIndex, endIndex }) => {
    if (startIndex != null && endIndex != null) setWindow(startIndex === 0 && endIndex === data.length - 1 ? null : { start: startIndex, end: endIndex });
  }} /> : null;
  const colors = ["var(--accent-teal)", "var(--text-dim)", "var(--accent-amber)", "var(--accent-red)"];
  const valid = data.some((d) => keys.some((k) => d[k.key] != null));
  return (
    <section className="f-card f-chart">
      <div className="f-section-head">
        <h3>{title}</h3>
        {unit && <small>{unit}</small>}
      </div>
      {keys.length > 1 && (
        <div className="f-chart-legend">
          {keys.map((k, i) => (
            <button key={k.key} type="button" disabled={!selected || selected[k.key] == null}
              aria-pressed={!!selected && series === k.key}
              onClick={() => { if (selection != null) inspect(selection, k.key); }}>
              <i style={{ background: colors[i % colors.length] }} />
              {k.name}
            </button>
          ))}
        </div>
      )}
      {valid ? (
        <>
          <div className="f-chart-controls" role="group" aria-label={`${title} zoom controls`}>
            <button type="button" className="f-button" aria-label={`Zoom in ${title}`} disabled={bounds.count <= (temporal ? 2 : 1)} onClick={() => setWindow(zoomChart(data.length, window, "in", temporal ? 2 : 1))}>Zoom in</button>
            <button type="button" className="f-button" aria-label={`Zoom out ${title}`} disabled={!zoomed} onClick={() => setWindow(zoomChart(data.length, window, "out", temporal ? 2 : 1))}>Zoom out</button>
            <button type="button" className="f-button" aria-label={`Reset zoom ${title}`} disabled={!window && !selected} onClick={() => setWindow(null)}>Reset</button>
            <small role="status">{bounds.count} of {data.length} points</small>
          </div>
          <div className="f-chart-controls">
            <span className="f-caption"><strong>X</strong> · {xAxis}</span>
            <span className="f-caption"><strong>Y</strong> · {title}{suffix}</span>
          </div>
          <p className="f-caption" aria-live="polite">
            {selected ? <><strong>{selected.label}</strong> · {columns.map(k => {
              const value = selected[k.key];
              return (k.name === "Value" ? title : k.name) + " " +
                (value == null || value === "" ? "Not available" : (typeof value === "number" ? formatReading(value) : String(value)) + " " + unit.split(" · ")[0]);
            }).join(" · ")}</> : "Click a point or bar to see only that reading below."}
          </p>
          <div
            className="f-chart-plot cursor-pointer"
            onPointerDownCapture={e => { pointer.current = {x: e.clientX, y: e.clientY}; }}
            onPointerCancel={() => { pointer.current = null; }}
            role="group"
            aria-label={`${title}; values available below`}
          >
            <ResponsiveContainer width="100%" height="100%">
              {bar ? (
                <BarChart data={data} accessibilityLayer onClick={clickPoint}>
                  <CartesianGrid stroke="var(--bg-border)" vertical={false} />
                  <XAxis
                    dataKey={temporal ? "time" : "label"}
                    type={temporal ? "number" : "category"}
                    domain={
                      temporal ? domain : undefined
                    }
                    tickFormatter={
                      temporal
                        ? (v) =>
                            new Date(v).toLocaleString("en-IN", {
                              timeZone: partner?.timezone || "Asia/Kolkata",
                              ...(intraday ? { hour: "2-digit", minute: "2-digit", hour12: false } : { day: "numeric", month: "short" }),
                            })
                        : undefined
                    }
                    tick={{ fill: "var(--text-dim)", fontSize: 11 }}
                    axisLine={false}
                    tickLine={false}
                    minTickGap={30}
                  />
                  <YAxis
                    domain={yDomain}
                    tickFormatter={(v) =>
                      new Intl.NumberFormat("en-IN", {
                        notation: "compact",
                        maximumFractionDigits: 1,
                      }).format(Number(v))
                    }
                    tick={{ fill: "var(--text-dim)", fontSize: 11 }}
                    axisLine={false}
                    tickLine={false}
                    width={46}
                  />
                  <Tooltip content={() => null} cursor={false} />
                  {waterfall && (
                    <Bar
                      dataKey="base"
                      stackId="allocation"
                      fill="transparent"
                      tooltipType="none"
                      isAnimationActive={false}
                    />
                  )}{" "}
                  {keys.map((k, i) => (
                    <Bar
                      isAnimationActive={false}
                      onClick={(_, index, event) => {
                        event.stopPropagation();
                        inspect(bounds.start + index, k.key);
                      }}
                      stackId={waterfall ? "allocation" : undefined}
                      key={k.key}
                      dataKey={k.key}
                      name={k.name}
                      fill={colors[i % colors.length]}
                      radius={[3, 3, 0, 0]}
                    />
                  ))}
                  {brush}
                </BarChart>
              ) : (
                <LineChart data={data} accessibilityLayer onClick={clickPoint}>
                  <CartesianGrid stroke="var(--bg-border)" vertical={false} />
                  <XAxis
                    dataKey={temporal ? "time" : "label"}
                    type={temporal ? "number" : "category"}
                    domain={
                      temporal ? domain : undefined
                    }
                    tickFormatter={
                      temporal
                        ? (v) =>
                            new Date(v).toLocaleString("en-IN", {
                              timeZone: partner?.timezone || "Asia/Kolkata",
                              ...(intraday ? { hour: "2-digit", minute: "2-digit", hour12: false } : { day: "numeric", month: "short" }),
                            })
                        : undefined
                    }
                    tick={{ fill: "var(--text-dim)", fontSize: 11 }}
                    axisLine={false}
                    tickLine={false}
                    minTickGap={35}
                  />
                  <YAxis
                    domain={yDomain}
                    tickFormatter={(v) =>
                      new Intl.NumberFormat("en-IN", {
                        notation: "compact",
                        maximumFractionDigits: 1,
                      }).format(Number(v))
                    }
                    tick={{ fill: "var(--text-dim)", fontSize: 11 }}
                    axisLine={false}
                    tickLine={false}
                    width={48}
                  />
                  <Tooltip content={() => null} cursor={false} />
                  {keys.map((k, i) => (
                    <Line
                      key={k.key}
                      className={`finance-series-${i}`}
                      // A hover dot can unmount between mouse down and mouse up.
                      // Keep the stable point below it as the click target.
                      activeDot={{r: 5, pointerEvents: "none"}}
                      type="stepAfter"
                      dataKey={k.key}
                      name={k.name}
                      stroke={colors[i % colors.length]}
                      strokeWidth={pointsOnly ? 0 : 2.3}
                      strokeDasharray={
                        k.key === "projected_net" || k.key === "target" ? "6 4" : undefined
                      }
                      connectNulls={false}
                      dot={(props: unknown) => {
                        const {cx, cy, index, payload} = props as {
                          cx?: number; cy?: number; index: number; payload: ChartRow;
                        };
                        // Isolated samples between gaps have no line segment to click.
                        const isolated = visible[index - 1]?.[k.key] == null && visible[index + 1]?.[k.key] == null;
                        if (cx == null || cy == null || payload[k.key] == null) return <g key={index} />;
                        const dense = !pointsOnly && !isolated && visible.length > 80;
                        return <circle key={index} cx={cx} cy={cy} r={dense ? 2 : 3}
                          data-reading={index} data-series={k.key}
                          fill={dense ? "transparent" : colors[i % colors.length]}
                          stroke="transparent" strokeWidth={dense ? 2 : 6}
                          onClick={event => {
                            event.stopPropagation();
                            // Dense traces overlap in time as well as across series. Use
                            // subpixel pointer coordinates before click rounding where available.
                            const pos = pointer.current ?? {x: event.clientX, y: event.clientY};
                            pointer.current = null;
                            let nearest = k.key;
                            let row = index;
                            let distance = Infinity;
                            const svg = event.currentTarget.ownerSVGElement;
                            svg?.querySelectorAll<SVGCircleElement>("circle[data-reading]").forEach(dot => {
                              const rect = dot.getBoundingClientRect();
                              if (!rect.height) return;
                              const delta = Math.hypot(rect.left + rect.width / 2 - pos.x,
                                rect.top + rect.height / 2 - pos.y);
                              if (delta < distance) {
                                nearest = dot.dataset.series || k.key;
                                row = Number(dot.dataset.reading);
                                distance = delta;
                              }
                            });
                            inspect(bounds.start + row, nearest);
                          }} />;
                      }}
                      isAnimationActive={false}
                    />
                  ))}
                  {brush}
                </LineChart>
              )}
            </ResponsiveContainer>
          </div>
          <Disclosure title="View values" detailsRef={details}>
            {(selected || zoomed) && <div className="f-chart-controls">
              <strong role="status">{selected?.label ?? "Visible range"} · {rows.length} {rows.length === 1 ? "reading" : "readings"}</strong>
              <button type="button" className="f-button" onClick={() => setWindow(null)}>Show all values</button>
            </div>}
            {totals.size > 0 && <p className="f-caption">Value / column total for the full period. Missing readings are excluded.</p>}
            <div key={selection} className="f-table-scroll" tabIndex={0}>
              <table className="f-table">
                <thead>
                  <tr>
                    <th>{xAxis}</th>
                    {columns.map((k) => (
                      <th scope="col" key={k.key}>{k.name === "Value" ? title : k.name}{suffix}{totals.has(k.key) && <small className="block">Value / total</small>}</th>
                    ))}
                    {hasSource && <th>Source</th>}
                  </tr>
                </thead>
                <tbody>
                  {rows.map((d, i) => (
                    <tr key={String(d.time) + ":" + i}>
                      <td>{d.label}</td>
                      {columns.map((k) => (
                        <td key={k.key}>
                          {d[k.key] == null || d[k.key] === ""
                            ? "Not available"
                            : totals.has(k.key)
                              ? formatReading(Number(d[k.key])) + "/" + totals.get(k.key)
                              : typeof d[k.key] === "number" ? formatReading(Number(d[k.key])) : String(d[k.key])}
                        </td>
                      ))}
                      {hasSource && (
                        <td>
                          {d.evidence && (
                            <Disclosure title="Source reference">
                              <dl>
                                {Object.entries(d.evidence).map(
                                  ([key, value]) => (
                                    <div key={key}>
                                      <dt>{key.replaceAll("_", " ")}</dt>
                                      <dd className="break-all">
                                        {value == null
                                          ? "Not recorded"
                                          : typeof value === "object"
                                            ? JSON.stringify(value)
                                            : String(value)}
                                      </dd>
                                    </div>
                                  ),
                                )}
                              </dl>
                            </Disclosure>
                          )}
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Disclosure>
        </>
      ) : (
        <div className="f-empty">No eligible values for this period</div>
      )}
    </section>
  );
}
export function AccountTable({
  accounts,
  compact = false,
}: {
  accounts: Account[];
  compact?: boolean;
}) {
  const { query } = useFinance();
  return (
    <div className="f-table-scroll" tabIndex={0}>
      <table className="f-table">
        <thead>
          <tr>
            <th>Account / vehicle</th>
            <th>Due date</th>
            <th>Balance</th>
            <th>Status</th>
            {!compact && accounts.some((a) => a.emi_outlook) && <th>Upcoming EMI outlook</th>}
            {!compact && <th>Follow-up</th>}
            <th>
              <span className="sr-only">Open account</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {accounts.map((a) => (
            <tr key={a.asset_id}>
              <td>
                <strong>{a.customer || a.vehicle_ref}</strong>
                <small>
                  {a.account_ref || companyName(a.oem)} ·{" "}
                  {a.model || a.vehicle_ref}
                </small>
              </td>
              <td>{day(a.due_date)}</td>
              <td className="f-money">{amount(a.balance, a.currency)}</td>
              <td>
                <Status value={a.status} />
              </td>
              {!compact && accounts.some((row) => row.emi_outlook) && <td>{a.emi_outlook ? <><Status value={a.emi_outlook.state} provenance={a.emi_outlook.provenance} /><small>{day(a.emi_outlook.due_date)} · Gap {amount(a.emi_outlook.gap, a.currency)}</small></> : "More data needed"}</td>}
              {!compact && (
                <td>
                  {a.owner || "Unassigned"}
                  <small>{day(a.follow_up_date)}</small>
                </td>
              )}
              <td>
                <Link
                  className="f-link"
                  href={`/finance/assets/${a.asset_id}?${query}`}
                >
                  Review →
                </Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {!accounts.length && <p className="f-empty">No matching accounts</p>}
    </div>
  );
}
