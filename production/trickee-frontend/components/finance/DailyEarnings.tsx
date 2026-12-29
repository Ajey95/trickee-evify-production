"use client";
import { useEffect, useState } from "react";
import { WorkdayCharts } from "./WorkdayCharts";
import {ActivityEvidence} from '@/components/activity/ActivityEvidence';
import type {ActivityDay} from '@/types/activity';
import { useFinanceRead } from "@/hooks/useFinanceRead";
import { useFinance } from "./FinanceWorkspace";
import {
  amount,
  count,
  day,
  DataChart,
  Disclosure,
  ExportButton,
  type Account,
} from "./dealer";

import { CostExplanation, EnergyExplanation } from "@/components/charging/CostExplanation";
import type { CostSnapshot, EnergyBreakdown, BillPhoto } from "@/types/charging-costing";

export type DayDetail = Omit<ActivityDay,'trips'|'alignment'> & {
  provenance?: string;
  rates?: Record<string,string>;
  alignment?: {estimate_inputs?:{mean_speed:string;used_hours:string;signal_hours:string;max_hours:string;result_km:string};observed_available:boolean;observed_km:string;estimated_km:string;total_km:string;estimate_basis:string;method:string;dataset_as_of?:string;source_hash?:string};
  cost_scope?: {
    included: { label: string; amount: string; basis: string }[];
    excluded: string[]; earnings_basis: string; cash_basis: string; financing_basis: string; evidence: string;
  };
  date: string;
  customer: string;
  account_ref: string;
  currency: string;
  as_of: string;
  allocation: string;
  earnings_source: string;
  trips: {
    reference: string;
    time: string;
    route: string;
    maps_url: string | null;
    started_at?:string; ended_at?:string; departure_window?:string[]|null; arrival_window?:string[]|null;
    distance_basis: string;
    energy: EnergyBreakdown;
    starting_battery_kwh: string;
    ending_battery_kwh: string;
    unit_cost_per_battery_kwh: string;
    km: string;
    gross: string;
    fees: string;
    payout: string;
    energy_cost: string;
    other_cost: string;
    operating_net: string;
    payment_status: string;
    source: string;
  }[];
  charging: {
    reference: string;
    after_trip: number;
    costing: CostSnapshot;
    bill?: BillPhoto;
    battery_delivered_kwh: string;
    charging_loss_kwh: string;
    starting_battery_kwh: string;
    ending_battery_kwh: string;
    time: string;
    duration_minutes: number;
    kwh: string;
    tariff: string;
    cost: string;
    source: string;
  }[];
  expenses: { reference: string; category: string; cost: string }[];
  totals: {
    trip_count: number;
    km: string;
    gross: string;
    fees: string;
    payout: string;
    consumed_energy_cost: string;
    charging_cash: string;
    other_cost: string;
    operating_net: string;
    work_cash_surplus: string;
  };
  battery_ledger: { usable_kwh: string; opening_kwh: string; closing_kwh: string; opening_energy_value: string; closing_energy_value: string; net_consumed_kwh: string; wall_purchased_kwh: string; method: string; opening_price_source: string; source_url: string };
  goal: {
    declared_goal: string;
    emi_daily_target: string | null;
    target: string | null;
    remaining_emi: string | null;
    due_date: string;
    remaining_days: number;
    gap: string | null;
    extra_km: number | null;
    extra_trips: number | null;
    daily_capacity_km: number;
    state: string;
    emi_cash_status: string;
    basis: string;
  };
};
export function DailyEarnings({ account }: { account: Account }) {
  const { partnerId, revision, asOf } = useFinance();
  const [date, setDate] = useState(""),
    [open, setOpen] = useState(false);
  const dates = account.days
    .filter((d) => d.detail_available)
    .map((d) => d.date)
    .sort();
  const selected = date || dates[dates.length - 1] || "";
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const requested = params.get("day");
    if (requested) {
      setDate(requested);
      setOpen(true);
    }
  }, []);
  const { data, error } = useFinanceRead<DayDetail>(open && selected ? `/finance/dealer/day?${new URLSearchParams({ partner_id: partnerId, asset_id: account.asset_id, local_date: selected })}` : null, revision, asOf);
  if (!dates.length)
    return (
      <section className="f-card">
        <h3>Daily trip receipts</h3>
        <p className="f-caption">
          Trip charges, charging receipts and complete work expenses have not
          been recorded for this account. Open Work earnings to review the
          available company ledger.
        </p>
      </section>
    );
  const summary = account.days.find((d) => d.date === selected)?.summary;
  return (
    <section className="f-card f-page">
      <div className="f-section-head">
        <div>
          <h3>Daily earnings</h3>
          <small>Trips, charging, expenses and EMI goal</small>
        </div>
        <div className="f-actions">
          <label className="sr-only" htmlFor="earnings-day">
            Earnings date
          </label>
          <select
            id="earnings-day"
            className="f-input"
            style={{ width: "auto" }}
            value={selected}
            onChange={(e) => setDate(e.target.value)}
          >
            {dates.map((d) => (
              <option key={d} value={d}>
                {day(d)}
              </option>
            ))}
          </select>
          <button
            className="f-button primary"
            aria-expanded={open}
            onClick={() => setOpen((v) => !v)}
          >
            {open ? "Hide breakdown" : "See trips & expenses"}
          </button>
        </div>
      </div>
      {summary && (
        <div className="f-day-flow">
          <div>
            <small>Estimated work trips</small>
            <strong>{summary.trip_count}</strong>
          </div>
          <div>
            <small>Passenger / delivery charges</small>
            <strong>{amount(summary.gross, account.currency)}</strong>
          </div>
          <div>
            <small>Estimated payout</small>
            <strong>{amount(summary.payout, account.currency)}</strong>
          </div>
          <div>
            <small>Earnings before EMI</small>
            <strong>{amount(summary.operating_net, account.currency)}</strong>
          </div>
        </div>
      )}
      {open &&
        (error ? (
          <p role="alert" className="f-error">
            {error}
          </p>
        ) : !data ? (
          <p role="status">Loading the day’s receipts…</p>
        ) : (
          <>
            <div className="f-section-head">
              <p className="f-caption">
                {data.account_ref} · {day(data.date)} · Aligned trip & cost estimates
              </p>
              <ExportButton
                path={`/finance/dealer/day.csv?${new URLSearchParams({ partner_id: partnerId, asset_id: account.asset_id, local_date: selected })}`}
                label="Day breakdown CSV"
                filename="trickee-day-breakdown.csv"
              />
            </div>
            {data.alignment && <section className="f-card" aria-label="Daily distance alignment"><h3>Distance behind these earnings</h3><p>Dataset {data.alignment.observed_available ? count(Number(data.alignment.observed_km))+" km" : "not available for this day"} + estimated gaps {count(Number(data.alignment.estimated_km))} km = {count(Number(data.alignment.total_km))} km.</p><Disclosure title="How the gaps were estimated"><p>{data.alignment.estimate_basis}</p>{data.alignment.estimate_inputs && <p>Sampled speed mean {Number(data.alignment.estimate_inputs.mean_speed).toFixed(4)} km/h × {Number(data.alignment.estimate_inputs.used_hours).toFixed(2)} h (signal span capped at {data.alignment.estimate_inputs.max_hours} h) = {data.alignment.estimate_inputs.result_km} estimated km. Sparse samples are assumed representative; this is not integrated measured distance.</p>}<p>{data.alignment.method}</p><p style={{overflowWrap:"anywhere"}}>Dataset as of {day(data.alignment.dataset_as_of)} · Source {data.alignment.source_hash || "No day-specific dataset evidence; explicit gap estimate"}</p></Disclosure>{data.rates && <p className="f-caption">Assumed fare rates: {amount(data.rates.gross_per_km)}/km gross − {amount(data.rates.fees_per_km)}/km fees; {amount(data.rates.other_per_km)}/km running allowance. The retained charging rate is a planning assumption; geographic eligibility is unconfirmed.</p>}</section>}
            {data.activity&&<ActivityEvidence data={data}/>}
            <div className="f-chart-grid">
              <DataChart
                title="From trip charges to operating earnings"
                unit={data.currency}
                bar
                waterfall
                data={[
                  {
                    label: "Trip charges",
                    base: 0,
                    value: Number(data.totals.gross),
                  },
                  {
                    label: "Fees",
                    base: Number(data.totals.payout),
                    value: Number(data.totals.fees),
                  },
                  {
                    label: "Energy used",
                    base:
                      Number(data.totals.payout) -
                      Number(data.totals.consumed_energy_cost),
                    value: Number(data.totals.consumed_energy_cost),
                  },
                  {
                    label: "Other costs",
                    base: Number(data.totals.operating_net),
                    value: Number(data.totals.other_cost),
                  },
                  {
                    label: "Earnings before EMI",
                    base: 0,
                    value: Number(data.totals.operating_net),
                  },
                ]}
              />
              <section className={`f-goal f-goal-${data.goal.state}`}>
                <h3>
                  {data.goal.state === "goal_met"
                    ? "Daily contribution goal reached"
                    : data.goal.state === "unknown"
                      ? "EMI coverage needs review"
                      : "Daily contribution gap"}
                </h3>
                <strong>{amount(data.goal.gap, data.currency)}</strong>
                <p>
                  {data.goal.state === "more_work"
                    ? `About ${count(data.goal.extra_km)} more km or ${data.goal.extra_trips} similar ${data.goal.extra_trips === 1 ? "trip" : "trips"} at this day’s calculated contribution.`
                    : data.goal.state === "review_plan"
                      ? "The target exceeds declared daily work capacity. Review the repayment plan with the account owner."
                      : data.goal.state === "goal_met"
                        ? "The day’s operating contribution reaches the current daily funding target."
                        : "Current payment evidence is unresolved, so an EMI funding target cannot be confirmed."}
                </p>
                <div className="f-facts">
                  <div>
                    <dt>Current daily target</dt>
                    <dd>{amount(data.goal.target, data.currency)}</dd>
                  </div>
                  <div>
                    <dt>Remaining EMI</dt>
                    <dd>{amount(data.goal.remaining_emi, data.currency)}</dd>
                  </div>
                  <div>
                    <dt>EMI due date</dt>
                    <dd>{day(data.goal.due_date)}</dd>
                  </div>
                  <div>
                    <dt>Declared daily capacity</dt>
                    <dd>{data.goal.daily_capacity_km} km</dd>
                  </div>
                </div>
                <Disclosure title="Why this suggestion?">
                  <p>{data.goal.basis}</p>
                  <p>
                    Declared contribution goal:{" "}
                    {amount(data.goal.declared_goal, data.currency)}. EMI per
                    remaining day:{" "}
                    {amount(data.goal.emi_daily_target, data.currency)}. Gap =
                    target − calculated operating earnings, floored at zero.
                  </p>
                  <p>
                    Extra work uses this day’s contribution per km and average
                    contribution per trip. Confirm work availability and vehicle
                    clearance before planning more work.
                  </p>
                  <p>
                    {data.goal.emi_cash_status}. Plan as of {day(data.as_of)}.
                  </p>
                </Disclosure>
              </section>
            </div>
            <Disclosure title="What counts as a running cost?">
              <p>{data.cost_scope?.earnings_basis || "Trip charges minus platform fees, energy consumed and other work expenses. EMI is separate."}</p>
              <dl className="f-facts">{data.cost_scope?.included.map((item) => <div key={item.label}><dt>{item.label}</dt><dd>{amount(item.amount, data.currency)}</dd><small>{item.basis}</small></div>)}</dl>
              <p>{data.cost_scope?.cash_basis}</p>
              <p>{data.cost_scope?.financing_basis}</p>
              <p>Excluded here: {data.cost_scope?.excluded.join("; ")}.</p>
              <p>{data.cost_scope?.evidence}</p>
            </Disclosure>
            <Disclosure title="Energy efficiency & charging graphs"><WorkdayCharts data={data} /></Disclosure>
            <div>
              <h3>Trip-by-trip charges</h3>
              <div className="f-table-scroll" tabIndex={0}>
                <table className="f-table">
                  <caption className="sr-only">
                    Trip charges and allocated work costs in {data.currency}
                  </caption>
                  <thead>
                    <tr>
                      <th>Trip / time</th>
                      <th>Work km</th>
                      <th>Charged</th>
                      <th>Fees</th>
                      <th>Payout</th>
                      <th>Energy used</th>
                      <th>Other costs</th>
                      <th>Earnings before EMI</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.trips.map((t, i) => (
                      <tr key={t.reference}>
                        <td>
                          <strong>
                            Trip {i + 1} · {t.time}
                          </strong>
                          <small>
                            {t.route} · {t.payment_status}
                          </small>
                          <Disclosure title="Trip calculation and sources">
                            <p>{t.reference}</p>
                            <p>{t.source}</p>
                            {t.maps_url?<a href={t.maps_url} target="_blank" rel="noopener noreferrer">{t.route} · Open route ↗</a>:<><p>Estimated ledger timing: {t.started_at?new Date(t.started_at).toLocaleString():t.time} – {t.ended_at?new Date(t.ended_at).toLocaleTimeString():"Needs verification"}.</p><p>Inferred departure window: {t.departure_window?.map(v=>new Date(v).toLocaleString()).join(" – ")||"Needs verification"}. Inferred arrival window: {t.arrival_window?.map(v=>new Date(v).toLocaleString()).join(" – ")||"Needs verification"}.</p></>}
                            <p>{t.distance_basis}</p>
                            <EnergyExplanation energy={t.energy} provenance={data.provenance} />
                            <p>{Number(t.starting_battery_kwh).toFixed(3)} → {Number(t.ending_battery_kwh).toFixed(3)} kWh in the battery. {Number(t.energy.net_battery_kwh).toFixed(3)} kWh consumed × {amount(t.unit_cost_per_battery_kwh, data.currency)}/battery kWh = {amount(t.energy_cost, data.currency)}.</p>
                          </Disclosure>
                        </td>
                        <td>{t.km}</td>
                        <td>{amount(t.gross, data.currency)}</td>
                        <td>{amount(t.fees, data.currency)}</td>
                        <td>{amount(t.payout, data.currency)}</td>
                        <td>{amount(t.energy_cost, data.currency)}</td>
                        <td>{amount(t.other_cost, data.currency)}</td>
                        <td>{amount(t.operating_net, data.currency)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
            <div className="f-chart-grid">
              <div>
                <h3>Charging between trips</h3>
                {data.charging.map((c) => (
                  <div key={c.reference} className="f-timeline-item">
                    <div>
                      <strong>
                        {c.time} · {c.after_trip === 0 ? "Before first trip" : `After trip ${c.after_trip}`}
                      </strong>
                      <small>
                        {c.kwh} kWh × {amount(c.tariff, data.currency)}/kWh ·{" "}
                        {c.duration_minutes} min
                      </small>
                      <Disclosure title="Charging receipt">
                        <p>{c.reference}</p>
                        <p>{c.source}</p>
                        <CostExplanation cost={c.costing} bill={c.bill} assetId={account.asset_id} partnerId={partnerId} />
                        <p>{Number(c.kwh).toFixed(3)} wall kWh − {Number(c.charging_loss_kwh).toFixed(3)} loss = {Number(c.battery_delivered_kwh).toFixed(3)} kWh stored. Battery: {Number(c.starting_battery_kwh).toFixed(3)} → {Number(c.ending_battery_kwh).toFixed(3)} kWh.</p>
                      </Disclosure>
                    </div>
                    <strong>{amount(c.cost, data.currency)}</strong>
                  </div>
                ))}
              </div>
              <div>
                <h3>Other work expenses</h3>
                {data.expenses.map((e) => (
                  <div className="f-timeline-item" key={e.reference}>
                    <span>
                      {e.category}
                      <Disclosure title="Expense receipt">
                        <p>{e.reference} · Assumed expense</p>
                      </Disclosure>
                    </span>
                    <strong>{amount(e.cost, data.currency)}</strong>
                  </div>
                ))}
              </div>
            </div>
            <div className="f-chart-grid">
              <section className="f-reconciliation">
                <h3>Earnings before EMI</h3>
                <p>
                  {amount(data.totals.payout, data.currency)} payout −{" "}
                  {amount(data.totals.consumed_energy_cost, data.currency)}{" "}
                  consumed energy −{" "}
                  {amount(data.totals.other_cost, data.currency)} other costs
                </p>
                <strong>
                  {amount(data.totals.operating_net, data.currency)}
                </strong>
              </section>
              <section className="f-reconciliation">
                <h3>Cash after charging purchases · before EMI</h3>
                <p>
                  {amount(data.totals.payout, data.currency)} received −{" "}
                  {amount(data.totals.charging_cash, data.currency)} charging
                  purchases − {amount(data.totals.other_cost, data.currency)}{" "}
                  other expenses
                </p>
                <strong>
                  {amount(data.totals.work_cash_surplus, data.currency)}
                </strong>
              </section>
            </div>
            <Disclosure title="How the day reconciles">
              <p>{data.allocation}</p>
              <p>{data.battery_ledger.opening_price_source}. <a href={data.battery_ledger.source_url} target="_blank" rel="noopener noreferrer">Opening-stock price reference ↗</a></p>
              <p>
                {data.battery_ledger.method}. Opening energy value {amount(data.battery_ledger.opening_energy_value, data.currency)} + charging purchases {amount(data.totals.charging_cash, data.currency)} − consumed energy {amount(data.totals.consumed_energy_cost, data.currency)} = closing energy value {amount(data.battery_ledger.closing_energy_value, data.currency)}. Battery: {Number(data.battery_ledger.opening_kwh).toFixed(3)} kWh opening, {Number(data.battery_ledger.closing_kwh).toFixed(3)} kWh closing. Purchases include charging losses; only delivered energy enters battery stock. Neither earnings nor the cash scenario confirms an available bank balance.
              </p>
              <p>
                {data.earnings_source} · {day(data.as_of)}
              </p>
            </Disclosure>
          </>
        ))}
    </section>
  );
}
