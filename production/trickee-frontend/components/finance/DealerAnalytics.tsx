"use client";
import { useState } from "react";
import Link from "next/link";
import type { HistoryPortfolio, HistoryAsset } from "@/types/finance";
import { useFinance } from "./FinanceWorkspace";
import { EmiFundingOutlook } from "./FinanceOutlook";
import {
  DataChart,
  ExportButton,
  Disclosure,
  count,
  historyDistance,
  day,
  amount,
  type Account,
} from "./dealer";

export function InputNeeded({
  title,
  reason,
  action,
}: {
  title: string;
  reason: string;
  action: string;
}) {
  return (
    <section className="f-card f-prerequisite">
      <h3>{title}</h3>
      <span className="f-status">Inputs needed</span>
      <p>{reason}</p>
      <Disclosure title="Required inputs">
        <p>{action}</p>
      </Disclosure>
    </section>
  );
}
export function ActivityHeatmap({ history }: { history: HistoryPortfolio }) {
  const { query } = useFinance();
  const dates = [
      ...new Set(history.assets.flatMap((a) => a.daily.map((d) => d.date))),
    ].sort();
  const peak = Math.max(
    1,
    ...history.assets.flatMap((a) => a.daily.map((d) => d.distance_km || 0)),
  );
  return (
    <section className="f-card">
      <div className="f-section-head">
        <h3>Vehicle activity by day</h3>
        <small>Observed km · {history.assets.length} {history.assets.length === 1 ? "vehicle" : "vehicles"}</small>
      </div>
      <p className="f-caption">X · Date　 Y · Vehicle　 Cells · Distance (km)</p>
      <div
        className="f-heatmap-scroll"
        tabIndex={0}
        role="region"
        aria-label="Vehicle daily activity"
      >
        <table className="f-heatmap">
          <thead>
            <tr>
              <th>Vehicle</th>
              {dates.map((d) => (
                <th key={d}>{day(d).split(" ").slice(0, 2).join(" ")}</th>
              ))}
              <th>Period km</th>
            </tr>
          </thead>
          <tbody>
            {history.assets.map((a) => (
              <tr key={a.id}>
                <th>
                  <Link
                    className="f-link"
                    href={`/finance/assets/${a.id}?${query}&tab=usage`}
                  >
                    {a.external_asset_id}
                  </Link>
                </th>
                {dates.map((date) => {
                  const km = a.daily.find((d) => d.date === date)?.distance_km;
                  const params = new URLSearchParams(query);
                  params.set("start", date);
                  params.set("end", date);
                  return (
                    <td key={date}>
                      <Link
                        className={
                          km == null ? "f-heat-cell unknown" : "f-heat-cell"
                        }
                        style={
                          km == null
                            ? undefined
                            : {
                                background: `rgba(7,135,123,${0.08 + (km / peak) * 0.55})`,
                              }
                        }
                        aria-label={`${a.external_asset_id}, ${date}: ${km == null ? "unknown" : count(km) + " km"}`}
                        href={`/finance/assets/${a.id}?${params}&tab=usage`}
                      >
                        {km == null ? "—" : count(km)}
                      </Link>
                    </td>
                  );
                })}
                <td>{historyDistance(a)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="f-heat-legend">
        <span>— No eligible distance</span>
        <span>0 Qualified recorded zero</span>
        <span>Darker = more km</span>
      </div>
    </section>
  );
}
export function ActivityCharts({ history }: { history: HistoryPortfolio }) {
  const rows = history.assets
    .flatMap((a) => a.daily)
    .filter((d) => d.distance_km !== null);
  return (
    <>
      <p className="f-caption">Dataset history only. {history.assets.filter((a) => a.distance_status === "needs_verification").length} vehicles need distance verification. Estimated work kilometres are shown separately.</p>
      <ActivityHeatmap history={history} />
      <div className="f-chart-grid">
        <DataChart
          title="Daily-distance distribution" totalColumns={["value"]} xLabel="Daily distance (km)"
          unit="Eligible vehicle-days"
          bar
          data={rows.length ? Array.from({ length: 6 }, (_, i) => ({
            label: i === 5 ? "100+ km" : `${i * 20}–${i * 20 + 20} km`,
            value: rows.filter(
              (d) => Math.min(5, Math.floor(d.distance_km! / 20)) === i,
            ).length,
          })) : []}
        />
        <DataChart
          title="Dataset distance by vehicle" totalColumns={["value"]} xLabel="Vehicle"
          unit="km"
          bar
          data={history.assets.map((a) => ({
            label: a.external_asset_id,
            value: a.distance_km,
          }))}
        />
      </div>
      <Disclosure title="Activity coverage">
        <p>
          {rows.length} eligible partial vehicle-days across{" "}
          {history.assets.length} vehicles. Missing days are excluded from the
          distribution. These small, mixed-variant samples are not a
          manufacturer ranking.
        </p>
      </Disclosure>
    </>
  );
}
export function HourHeatmap({ asset }: { asset: HistoryAsset }) {
  const [detail,setDetail]=useState("");
  return (
    <section className="f-card">
      <div className="f-section-head">
        <h3>Moving observation share by hour</h3>
        <small>Moving / observed samples</small>
      </div>
      <p className="f-caption">X · Hour　 Y · Weekday　 Cells · Moving / observed samples</p>
      <div
        className="f-heatmap-scroll"
        tabIndex={0}
        role="region"
        aria-label="Hourly movement samples"
      >
        <table className="f-heatmap">
          <thead>
            <tr>
              <th>Day</th>
              {Array.from({ length: 24 }, (_, h) => (
                <th key={h}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map((d, i) => (
              <tr key={d}>
                <th>{d}</th>
                {Array.from({ length: 24 }, (_, h) => {
                  const r =
                    asset.moving_hours?.[`${i}-${String(h).padStart(2, "0")}`];
                  return (
                    <td key={h}>
                      <button type="button" onClick={()=>setDetail(d+" "+String(h).padStart(2,"0")+":00 · "+(r ? r.moving+" moving samples out of "+r.observed : "No observations"))}
                        className={r ? "f-heat-cell" : "f-heat-cell unknown"}
                        style={
                          r
                            ? {
                                background: `rgba(7,135,123,${0.08 + (r.observed ? r.moving / r.observed : 0) * 0.55})`,
                              }
                            : undefined
                        }
                      >
                        {r ? `${r.moving}/${r.observed}` : "—"}
                      </button>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {detail&&<p role="status">{detail} <button type="button" onClick={()=>setDetail("")}>Clear</button></p>}
      <Disclosure title="Exposure basis">
        <p>
          This shows how often the vehicle was moving by weekday and hour. Sample share does
          not establish hours worked or lost earnings.
        </p>
      </Disclosure>
    </section>
  );
}
export function QualityCharts({ history }: { history: HistoryPortfolio }) {
  const [detail,setDetail]=useState("");
  const fields = [
    "soc",
    "speed",
    "odometer_km",
    "temp_max",
    "soh",
    "cycles",
    "current",
    "battery_voltage",
  ];
  return (
    <>
      <section className="f-card">
        <div className="f-section-head">
          <h3>Signal availability & eligibility</h3>
          <small>{history.assets.length} {history.assets.length === 1 ? "vehicle" : "vehicles"}</small>
        </div>
        <p className="f-caption">X · Signal　 Y · Vehicle　 Cells · Eligible / present samples</p>
      <div
          className="f-heatmap-scroll"
          tabIndex={0}
          role="region"
          aria-label="Signal availability matrix"
        >
          <table className="f-heatmap">
            <thead>
              <tr>
                <th>Vehicle</th>
                {fields.map((f) => (
                  <th key={f}>{f.replaceAll("_", " ")}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {history.assets.map((a) => (
                <tr key={a.id}>
                  <th>{a.external_asset_id}</th>
                  {fields.map((f) => {
                    const v = a.fields[f],
                      eligible = v?.eligible ?? v?.observed ?? 0,
                      present = v?.present ?? v?.observed ?? 0;
                    return (
                      <td key={f}>
                        <button type="button" onClick={()=>setDetail(a.external_asset_id+" · "+f.replaceAll("_"," ")+" · "+eligible+" eligible, "+present+" present")}
                          className={`f-heat-cell ${!present ? "unknown" : eligible < present ? "review" : ""}`}
                          title={v?.states.join(", ").replaceAll("_", " ")}
                        >
                          {eligible}/{present}
                          <small>
                            {v?.states.join(", ").replaceAll("_", " ") ||
                              "Absent"}
                          </small>
                        </button>
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <Disclosure title="Read this matrix">
          <p>
            Eligible / present readings, with source states shown in each cell.
            Present values can remain ineligible. Zero and false count as
            present. Scope: {day(history.window_start)}–
            {day(history.window_end)} · {history.timezone}.
          </p>
        </Disclosure>
      </section>
      {detail&&<p role="status">{detail} <button type="button" onClick={()=>setDetail("")}>Clear</button></p>}
      {history.assets.length === 1 && (
        <div className="f-chart-grid">
          <DataChart
            title="Largest within-day signal gap" xLabel="Signal"
            unit="minutes"
            bar
            data={Object.entries(history.assets[0].cadence || {}).map(
              ([label, c]) => ({
                label: label.replaceAll("_", " "),
                value:
                  c.max_gap_seconds == null ? null : c.max_gap_seconds / 60,
              }),
            )}
          />
          <DataChart
            title="Gaps over ten minutes" xLabel="Signal"
            unit="Within-day gaps"
            bar
            data={Object.entries(history.assets[0].cadence || {}).map(
              ([label, c]) => ({
                label: label.replaceAll("_", " "),
                value: c.gaps_over_10min,
              }),
            )}
          />
        </div>
      )}
      {history.assets.length === 1 && <SignalGapDistribution key={history.assets[0].id} asset={history.assets[0]} />}
      <Disclosure title="Signal clocks and age">
        {history.assets.map((a) => (
          <div key={a.id}>
            <strong>{a.external_asset_id}</strong>
            {Object.entries(a.cadence || {}).map(([f, c]) => (
              <p key={f}>
                {f.replaceAll("_", " ")}: {c.instants} instants · Last
                measurement{" "}
                {c.last
                  ? new Date(c.last).toLocaleString("en-IN", {
                      timeZone: history.timezone,
                    })
                  : "Not recorded"}
              </p>
            ))}
          </div>
        ))}
        <p>
          Gaps are measured within reporting days. Source age refers to the
          selected historical cutoff.
        </p>
      </Disclosure>
    </>
  );
}
function SignalGapDistribution({asset}:{asset:HistoryAsset}) {
  const entries=Object.entries(asset.cadence || {});
  const [field,setField]=useState(entries.some(([name]) => name === "speed") ? "speed" : entries[0]?.[0] || "");
  const cadence=asset.cadence?.[field];
  return <section className="f-card f-page"><div className="f-section-head"><h3>Signal-gap distribution</h3><label>Signal<select className="f-input" value={field} onChange={e => setField(e.target.value)}>{entries.map(([name]) => <option key={name} value={name}>{name.replaceAll("_"," ")}</option>)}</select></label></div>{cadence?.gap_bins ? <><DataChart key={field} title="Consecutive original signal intervals" totalColumns={["value"]} xLabel="Time gap" unit="interval count" bar data={Object.entries(cadence.gap_bins).map(([label,value]) => ({label,value}))} /><p className="f-caption">{cadence.interval_count} intervals across {cadence.distribution_days}/{cadence.reporting_days} reporting days with a distribution. {cadence.distribution_basis}.</p></> : <p className="f-caption">No interval distribution is available for this signal in the selected period. Other charts remain usable; missing interval counts are not zero.</p>}</section>;
}
export function FinancialGraphs({ account }: { account: Account }) {
  const {partnerId}=useFinance();
  const w = account.work;
  const observedDays = [...account.days].sort((a, b) => a.date.localeCompare(b.date));
  if (account.emi_outlook) return <>
    <EmiFundingOutlook account={account} />
    <div className="f-chart-grid">
      <DataChart title="Observed daily work distance" totalColumns={["value"]} unit="km · declared work records" data={observedDays.map((d) => ({ label: day(d.date), value: Number(d.km) }))} />
      <DataChart title="Observed cash contribution" unit="INR · after charging purchases and work costs" data={observedDays.map((d) => ({ label: day(d.date), value: d.summary?.work_cash_surplus == null ? null : Number(d.summary.work_cash_surplus) }))} />
    </div>
  </>;
  if (!w)
    return (
      <InputNeeded
        title="Earnings & EMI graphs"
        reason="Recorded work costs and payout evidence are needed for contribution and work targets."
        action="Add reconciled company payout and work-cost records, or open a driver-permitted coverage summary."
      />
    );
  const dates = [
    ...new Set([
      ...w.charts.daily.map((r) => r.label),
      ...w.charts.projection.map((r) => r.label),
    ]),
  ].sort();
  const cumulative = dates.map((date) => {
    const r = w.charts.daily.find((r) => r.label === date),
      p = w.charts.projection.find((r) => r.label === date);
    return {
      label: day(date).split(" ").slice(0, 2).join(" "),
      payout: r ? Number(r.payout) : null,
      net: r?.net == null ? null : Number(r.net),
      projected_net: p ? Number(p.projected_net) : null,
    };
  });
  return (
    <>
      <div className="f-chart-grid">
        <DataChart
          title="Payout allocation" xLabel="Payout component"
          unit={account.currency}
          bar
          waterfall
          data={[
            { label: "Recorded payout", base: 0, value: Number(w.payout) },
            {
              label: "Work costs",
              base: w.net == null ? 0 : Number(w.net),
              value: w.costs == null ? null : Number(w.costs),
            },
            {
              label: "Earnings before EMI",
              base: 0,
              value: w.net == null ? null : Number(w.net),
            },
          ]}
        />
        <DataChart
          title="Earning progress & projection"
          unit={account.currency}
          data={cumulative}
          keys={[
            { key: "payout", name: "Payouts" },
            { key: "net", name: "Recorded operating net" },
            { key: "projected_net", name: "Projected operating net" },
          ]}
        />
      </div>
      <div className="f-chart-grid">
        <DataChart
          title="Required work vs available work" xLabel="Work category"
          unit="km before due date"
          bar
          data={[
            { label: "Required km", value: w.required_km },
            { label: "Available work", value: w.capacity_km },
          ]}
        />
        <DataChart
          title="Contribution sensitivity" xLabel="Scenario"
          unit="Required km"
          bar
          data={w.charts.scenarios.map((s) => ({
            label: s.label,
            required: s.required_km,
            capacity: s.capacity_km,
          }))}
          keys={[
            { key: "required", name: "Required work" },
            { key: "capacity", name: "Available work" },
          ]}
        />
      </div>
      <Disclosure title="About these charts">
        <p>
          Work costs include charging once.
        </p>
        <p>
          Required work uses {amount(account.balance, account.currency)} total
          due balance and {amount(w.net_per_km, account.currency)}{" "}
          contribution/km. Available work uses recent recorded work and{" "}
          {w.remaining_days} remaining days.
        </p>
        <p>
          Downside/base/upside use 80% / 100% / 120% of recorded contribution
          per km, with the same work capacity. These are declared scenarios, not
          probabilities.
        </p>
        <p>
          The dashed projection extends recent average work and contribution per
          km to the due-date horizon, capped at 31 days. It estimates operating
          earnings, not settled cash available.
        </p>
      </Disclosure>
      {w.cash_scenario ? <section className="f-card f-page">
        <div className="f-section-head"><h3>Cash to EMI due dates</h3><span className="f-seed-label">Declared cash scenario</span></div>
        <DataChart title="Projected closing cash" unit={account.currency} data={w.cash_scenario.rows.map(r => ({label:day(r.date),value:r.closing == null ? null : Number(r.closing)}))} />
        <p>{w.cash_scenario.state === "needs_review" ? "A repayment amount needs review. Closing cash after that date is unresolved." : w.cash_scenario.state === "shortfall" ? `This scenario falls short by ${amount(Math.abs(Number(w.cash_scenario.minimum_balance)),account.currency)} at its lowest point.` : "This scenario remains above zero; confirm actual available funds before repayment."}</p>
        <Disclosure title="Daily cash assumptions">
          <p>Opening cash {amount(w.cash_scenario.opening_cash,account.currency)}. Settlement delay {w.cash_scenario.settlement_delay_days} days. Daily payout {amount(w.cash_scenario.daily_payout,account.currency)}, charging purchases {amount(w.cash_scenario.daily_charging_purchases,account.currency)} and other work costs {amount(w.cash_scenario.daily_other_cost,account.currency)}.</p>
          <p>{w.cash_scenario.method}</p><p>{w.cash_scenario.source_note}</p>
          {w.cash_scenario.prior_obligations.map((o,i) => <p key={i}>{day(o.date)} · {o.label} · {amount(o.amount,account.currency)}</p>)}
          <div className="f-table-scroll" tabIndex={0}><table className="f-table"><caption>Declared daily cash reconciliation · {account.currency}</caption><thead><tr><th>Date</th><th>Opening</th><th>Receipts</th><th>Charging purchases</th><th>Other work costs</th><th>Prior obligations</th><th>EMI due</th><th>Closing</th></tr></thead><tbody>{w.cash_scenario.rows.map(r => <tr key={r.date}><th scope="row">{day(r.date)}</th>{[r.opening,r.receipts,r.charging_purchases,r.other_work_cost,r.prior_obligations,r.emi_due,r.closing].map((v,i) => <td key={i}>{v == null ? "Needs review" : amount(v,account.currency)}</td>)}</tr>)}</tbody></table></div>
        </Disclosure>
        <ExportButton path={`/finance/dealer/cash.csv?${new URLSearchParams({partner_id:partnerId,asset_id:account.asset_id})}`} label="Cash scenario CSV" filename="cash-scenario.csv" />
      </section> : <InputNeeded
        title="Cash available by EMI due date"
        reason="A funding target is available; a settled-cash forecast is not shared for this account."
        action="Use the driver's consented coverage summary. A cash path requires authorised opening cash, settlement dates and preceding obligations; private household budgets stay with the driver."
      />}
    </>
  );
}
