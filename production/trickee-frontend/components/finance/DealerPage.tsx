"use client";
import { useState } from "react";
import {SocEnergyPlanning} from "./SocEnergyPlanning";
import Link from "next/link";
import {
  ActivityCharts,
  FinancialGraphs,
  HourHeatmap,
  QualityCharts,
  InputNeeded,
} from "./DealerAnalytics";
import { AccountWorkdayCharts } from "./WorkdayCharts";
import { DailyEarnings } from "./DailyEarnings";
import { RecordedVehicle } from "./RecordedVehicle";
import { LoanEstimate } from "./LoanEstimate";
import { EmiFundingOutlook } from "./FinanceOutlook";
import { InsuranceEstimate, DrivingScoreCard } from "./InsuranceEstimate";
import { RecordedInsurance } from "./RecordedInsurance";
import { ChevronRight } from "lucide-react";
import { useFinanceRead } from "@/hooks/useFinanceRead";
import { useFinanceView } from "@/hooks/useFinanceView";
import type { HistoryPortfolio, HistoryAsset } from "@/types/finance";
import { useFinance } from "./FinanceWorkspace";
import {
  type Account,
  type Dealer,
  useDealer,
  amount,
  count,
  historyDistance,
  day,
  companyName,
  Status,
  Metric,
  DataChart,
  Disclosure,
  ExportButton,
} from "./dealer";

function FinancialCards({ data, oem }: { data: Dealer; oem?: string }) {
  const { query } = useFinance();
  if (data.partner_id === "company-telemetry") return null;
  const scopeQuery = query + (oem ? `&oem=${oem}` : "");
  return (
    <div className="f-metrics f-account-metrics">
      {(
        [
          { key: "overdue", label: "Recorded overdue", tone: "danger" },
          { key: "due_today", label: "Due today", tone: "warning" },
          { key: "due_soon", label: "Next 7 days", tone: "" },
          { key: "collected", label: "Payments received", tone: "success" },
        ] as const
      ).map((m) => (
        <Metric
          key={m.key}
          label={m.label}
          value={data.has_statement && data.summary_counts[m.key] != null ? `${data.summary_counts[m.key]} account${data.summary_counts[m.key]===1?"":"s"}` : "Needs verification"}
          note={`${amount(data.summary[m.key], data.currency)}${m.key === 'collected' ? ' · ' + new Date(data.month + 'T12:00:00').toLocaleDateString('en-IN', {month:'long',year:'numeric'}) : ''}`}
          tone={m.tone}
          href={`/finance/attention?${scopeQuery}&status=${m.key === "collected" ? "all" : m.key}`}
        />
      ))}
    </div>
  );
}
function UrgentAccounts({ data }: { data: Dealer }) {
  const { query } = useFinance();
  const rows = data.accounts.filter((a) =>
    ["overdue", "due_today", "verification", "due_soon"].includes(a.status),
  );
  return (
    <section className="f-card">
      <div className="f-section-head">
        <h3>Accounts needing attention</h3>
        <Link className="f-link" href={`/finance/attention?${query}`}>
          View all →
        </Link>
      </div>
      <div className="f-urgent-list" role="region" aria-label="Priority accounts" tabIndex={0}>
        {rows.map((a) => (
          <Link
            key={a.asset_id}
            href={`/finance/assets/${a.asset_id}?${query}`}
            className="f-urgent-row"
          >
            <strong>{a.customer || a.vehicle_ref}</strong>
            <span className="f-money">{amount(a.balance, a.currency)}</span>
            <small>
              {a.account_ref || companyName(a.oem)} · Due {day(a.due_date)}
            </small>
            <Status value={a.status} />
          </Link>
        ))}
      </div>
      {!rows.length && (
        <div className="f-empty">
          {data.has_statement
            ? "No urgent accounts"
            : "Repayment statement pending"}
        </div>
      )}
      {data.demo && <div className="f-outlook-attention"><Link className="f-link" href={`/finance/attention?${query}&outlook=projected_gap`}>Upcoming EMI forecast: {data.accounts.filter((a) => a.emi_outlook?.state === "projected_gap").length} projected gaps →</Link><Link className="f-link" href={`/finance/attention?${query}&outlook=tight`}>{data.accounts.filter((a) => a.emi_outlook?.state === "tight").length} tight plans →</Link><small>Declared scenarios · Payment evidence is checked separately</small></div>}
      <small className="f-source">
        {data.source_as_of
          ? `Payments as of ${day(data.source_as_of)}`
          : "No repayment records received"}
      </small>
    </section>
  );
}
export function CollectionsCharts({ data }: { data: Dealer }) {
  const {query} = useFinance();
  const [bucket, selectBucket] = useState<string | null>(null);
  const selected = data.ageing.find(row => row.label === bucket);
  const accounts = selected ? data.accounts.filter(account => {
    if (account.status !== "overdue") return false;
    const days = account.days_past_due ?? 0;
    return selected.label === (days <= 7 ? "1–7 days" : days <= 30 ? "8–30 days" : "31+ days");
  }) : [];
  return (
    <div className="f-chart-grid">
      <DataChart
        title="Scheduled vs received" totalColumns={["scheduled", "received"]}
        unit={data.currency}
        data={data.daily.map((d) => ({
          label: day(d.date).split(" ").slice(0, 2).join(" "),
          scheduled: Number(d.expected),
          received: d.received == null ? null : Number(d.received),
        }))}
        keys={[
          { key: "scheduled", name: "Scheduled" },
          { key: "received", name: "Received" },
        ]}
      />
      <section className="f-card">
        <div className="f-section-head">
          <h3>Overdue ageing</h3>
          <small>Accounts</small>
        </div>
        <p className="f-caption">X · Accounts &nbsp; Y · Days overdue</p>
        <div className="f-ageing">
          {data.ageing.map((a) => (
            <button type="button" className="f-age-row cursor-pointer" key={a.label}
              aria-pressed={bucket === a.label}
              onClick={() => selectBucket(bucket === a.label ? null : a.label)}>
              <span>{a.label}</span>
              <span className="f-age-bar">
                <i
                  style={{
                    width: `${(a.count / Math.max(1, ...data.ageing.map((x) => x.count))) * 100}%`,
                  }}
                />
              </span>
              <strong>{a.count}</strong>
            </button>
          ))}
        </div>
        {selected && <div className="f-table-scroll">
          <p role="status">{selected.label} · {selected.count} overdue {selected.count === 1 ? "account" : "accounts"}</p>
          {accounts.length > 0 && <table className="f-table">
            <thead><tr><th>Vehicle</th><th>Days overdue</th><th>Overdue balance</th></tr></thead>
            <tbody>{accounts.map(a => <tr key={a.asset_id}>
              <td><Link className="f-link" href={`/finance/assets/${a.asset_id}?${query}`}>{a.vehicle}</Link></td>
              <td>{a.days_past_due ?? "Not available"}</td>
              <td>{amount(a.overdue_balance, a.currency)}</td>
            </tr>)}</tbody>
          </table>}
        </div>}
      </section>
    </div>
  );
}
function PortfolioInsights({
  history,
  data,
  operating = false,
}: {
  history: HistoryPortfolio;
  data: Dealer;
  operating?: boolean;
}) {
  const [view, setView] = useFinanceView("insights", {collections:"Collections",activity:"Activity",coverage:"Data coverage"}, operating || !data.has_statement ? "Activity" : "Collections");
  return (
    <section id="finance-insights" className="f-page">
      <div className="f-section-head">
        <h2>Portfolio insights</h2>
        <div
          className="f-actions"
          role="group"
          aria-label="Portfolio graph views"
        >
          {["Collections", "Activity", "Data coverage"].map((v) => (
            <button
              key={v}
              className={`f-chip ${view === v ? "active" : ""}`}
              aria-pressed={view === v}
              onClick={() => setView(v)}
            >
              {v}
            </button>
          ))}
        </div>
      </div>
      {view === "Collections" ? (
        data.has_statement ? <CollectionsCharts data={data} /> : <p className="f-card">Collections unavailable. No repayment statement was supplied.</p>
      ) : view === "Activity" ? (
        <ActivityCharts history={history} />
      ) : (
        <QualityCharts history={history} />
      )}
    </section>
  );
}
function OemCards({
  history,
  data,
}: {
  history: HistoryPortfolio;
  data: Dealer;
}) {
  const { query } = useFinance();
  return (
    <section>
      <div className="f-section-head">
        <h2>Your OEM portfolio</h2>
        <small>
          {history.total_assets} vehicles · {history.oems.length} OEMs
        </small>
      </div>
      <div className="f-oems" role="region" aria-label="OEM portfolios">
        {history.oems.map((o) => {
          const accounts = data.accounts.filter((a) => a.oem === o.key),
            overdue = accounts.filter((a) => a.status === "overdue"),
            balances = overdue
              .map((a) => a.overdue_balance)
              .filter((v): v is string => v !== null);
          return (
            <Link
              key={o.key}
              className="f-oem"
              href={`/finance/oems/${o.key}?${query}`}
            >
              <div className="f-oem-top">
                <span className="f-oem-mark">
                  {companyName(o.key).slice(0, 2).toUpperCase()}
                </span>
                <div>
                  <h3>{companyName(o.key)}</h3>
                  <small>{data.has_statement ? amount(balances.reduce((s,b)=>s+Number(b),0),data.currency)+' overdue' : 'No EMI records'}</small>
                </div>
                <ChevronRight
                  size={17}
                  style={{ marginLeft: "auto", color: "#7c91a5" }}
                />
              </div>
              <div className="f-oem-balance"><strong>{accounts.length}</strong><small>accounts · {o.vehicle_count} vehicles</small></div>
              <div className="f-oem-bottom">
                <span>
                  {overdue.length
                    ? `${overdue.length} overdue`
                    : `${o.attention_count} data reviews`}
                </span>
                <b>Open portfolio ↗</b>
              </div>
            </Link>
          );
        })}
      </div>
    </section>
  );
}
function VehicleCards({
  history,
  data,
  search,
}: {
  history: HistoryPortfolio;
  data: Dealer;
  search: string;
}) {
  const { query } = useFinance();
  const vehicles = history.assets.filter((a) => {
    const account = data.accounts.find((c) => c.asset_id === a.id);
    return `${a.external_asset_id} ${a.profile.variant || ""} ${account?.customer || ""} ${account?.account_ref || ""}`
      .toLowerCase()
      .includes(search.toLowerCase());
  });
  return (
    <section>
      <div className="f-section-head">
        <h2>Vehicles & accounts</h2>
        <small>{vehicles.length} vehicles</small>
      </div>
      <div className="f-vehicles f-scroll-list" tabIndex={0} role="region" aria-label="Vehicles and accounts">
        {vehicles.map((a) => {
          const loan = data.accounts.find((c) => c.asset_id === a.id);
          return (
            <Link
              key={a.id}
              className="f-card f-vehicle"
              href={`/finance/assets/${a.id}?${query}`}
            >
              <div className="f-vehicle-header">
                <h3>{loan?.customer || a.external_asset_id}</h3>
                <Status value={loan?.status || "unknown"} />
              </div>
              <p>
                {a.profile.variant || companyName(a.profile.oem || "unmapped")}{" "}
                · {a.external_asset_id}
              </p>
              <div className="f-vehicle-values">
                <div>
                  <small>Total due balance</small>
                  <strong>{amount(loan?.balance, loan?.currency)}</strong>
                </div>
                <div>
                  <small>Dataset distance</small>
                  <strong>
                    {historyDistance(a)}
                  </strong>
                </div>
              </div>
              {loan?.alignment && <small style={{display:"block"}}>Aligned work {count(Number(loan.alignment.total_km))} km · {count(Number(loan.alignment.estimated_km))} km estimated</small>}
              {loan?.driving_score?.value != null && <small style={{ display: "block" }}>Estimated driving {loan.driving_score.value} / 100 · {loan.driving_score.style}</small>}
              {loan?.emi_outlook && <small style={{ display: "block" }}>Upcoming EMI · <Status value={loan.emi_outlook.state} provenance={loan.emi_outlook.provenance} /> · {day(loan.emi_outlook.due_date)}</small>}
              <div className="f-oem-bottom" style={{ marginTop: 17 }}>
                <span>Due {day(loan?.due_date)}</span>
                <b>View account →</b>
              </div>
            </Link>
          );
        })}
      </div>
      {!vehicles.length && (
        <div className="f-card f-empty">No matching vehicles</div>
      )}

    </section>
  );
}
function Payments({ account }: { account: Account }) {
  return (
    <section className="f-card">
      <div className="f-section-head">
        <h3>EMI schedule & payments</h3>
        <small>{account.payments.length} instalments</small>
      </div>
      {account.repayment_scenario && <p className="f-caption"><strong>{account.demo?"Assumed payment history":account.repayment_scenario.label}</strong> · {account.repayment_scenario.description} · As of {day(account.repayment_scenario.reporting_date)}</p>}
      <div className="f-table-scroll" tabIndex={0}>
        <table className="f-table">
          <thead>
            <tr>
              <th>Due date</th>
              <th>Scheduled</th>
              <th>Recorded paid</th>
              <th>Outstanding</th>
              <th>Status</th>
              <th>Receipt / confirmation</th>
            </tr>
          </thead>
          <tbody>
            {account.payments.map((p) => (
              <tr key={p.instalment_ref}>
                <td>{day(p.due_date)}</td>
                <td>{amount(p.scheduled_amount, account.currency)}</td>
                <td>{amount(p.confirmed_paid, account.currency)}</td>
                <td>{amount(p.outstanding, account.currency)}</td>
                <td>
                  <Status value={p.kind} />
                </td>
                <td>{account.demo&&p.receipt_ref?"Assumed receipt":p.receipt_ref || "No receipt recorded"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {account.demo && !account.repayment_scenario && <p className="f-caption"><strong>Assumed payment history</strong> · Illustrative schedule, separate from dataset driving.</p>}
      {!account.payments.length && (
        <p className="f-empty">No repayment statement on file</p>
      )}
    </section>
  );
}
function AccountEvidence({ account }: { account: Account }) {
  return (
    <section className="f-card">
      <h3>Payment details</h3>
      <p className="f-caption">
        Total due balance:{" "}
        <strong>{amount(account.balance, account.currency)}</strong>
      </p>
      <Disclosure>
          <p>The balance reflects payments recorded so far.</p>
        <p className="f-source">
          {account.source_ref || "No statement recorded"} ·{" "}
          {day(account.source_as_of)}
        </p>
      </Disclosure>
      <div className="f-facts" style={{ marginTop: 16 }}>
        <div>
          <dt>Account owner</dt>
          <dd>{account.owner || "Unassigned"}</dd>
        </div>
        <div>
          <dt>Follow-up date</dt>
          <dd>{day(account.follow_up_date)}</dd>
        </div>
      </div>
      {account.suggestion && (
        <p className="f-alert-note" style={{ marginTop: 18 }}>
          {account.suggestion}
        </p>
      )}
    </section>
  );
}
function WorkRange({
  account,
  view = "plan",
}: {
  account: Account;
  view?: "plan" | "routes";
}) {
  const work = account.work;
  const [route, setRoute] = useState(0);
  if (!work)
    return (
      <div className="f-card f-empty">
        Work-plan and route estimates are not available for this account.
      </div>
    );
  const selected = work.routes[route];
  return (
    <>
      {view === "plan" && (
        <>
          <div className="f-metrics">
            <Metric
              label="Work needed for EMI balance"
              value={
                work.required_km == null
                  ? "Not available"
                  : `${count(work.required_km)} km`
              }
              note="At recorded contribution per km"
            />
            <Metric
              label="Earnings before EMI"
              value={amount(work.net_per_km, account.currency)}
              note="Per work kilometre"
            />
            <Metric
              label="Work before due date"
              value={
                work.capacity_km == null
                  ? "Not available"
                  : `${count(work.capacity_km)} km`
              }
              note={`${work.remaining_days} remaining days`}
            />
            <Metric
              label="Funding outlook"
              value={
                {
                  covered: "Covered",
                  tight: "Tight",
                  shortfall: "Shortfall",
                  unknown: "Not available",
                }[work.funding] || "Not available"
              }
              note="Planning estimate"
            />
          </div>
          <div className="f-detail-grid">
            <DataChart
              title="Weekly work" totalColumns={["value"]} xLabel="Week"
              unit="km"
              bar
              data={work.weekly.map((w) => ({ label: w.label, value: w.km }))}
            />
            <section className="f-card">
              <h3>Work outlook</h3>
              <Disclosure>
                <p>Estimated work depends on the balance due, recent earnings and remaining days.</p>
                <p className="f-source">{work.method.basis}</p>
              </Disclosure>
              <dl className="f-facts" style={{ marginTop: 16 }}>
                <div>
                  <dt>Estimated payouts</dt>
                  <dd>{amount(work.payout, account.currency)}</dd>
                </div>
                <div>
                  <dt>Work costs</dt>
                  <dd>{amount(work.costs, account.currency)}</dd>
                </div>
                <div>
                  <dt>Earnings before EMI</dt>
                  <dd>{amount(work.net, account.currency)}</dd>
                </div>
                <div>
                  <dt>Work distance</dt>
                  <dd>{count(work.distance_km)} km</dd>
                </div>
              </dl>
            </section>
          </div>
        </>
      )}
      {view === "routes" && (
        <section className="f-card">
          <div className="f-section-head">
            <h3>Range by route</h3>
            <span className="f-seed-label">Planning scenario</span>
          </div>
          <div className="f-route-grid">
            {work.routes.map((r, i) => (
              <button
                key={r.name}
                className="f-route"
                aria-pressed={route === i}
                onClick={() => setRoute(i)}
              >
                <strong>{r.name}</strong>
                <small>
                  {r.km} km · {r.minutes} min
                </small>
              </button>
            ))}
          </div>
          {selected && (
            <>
              <SocEnergyPlanning assetId={account.asset_id} routeKm={Number(selected.km)} comparisonRoutes={work.routes} />
            </>
          )}
        </section>
      )}
    </>
  );
}
function WorkDetails({ account }: { account: Account }) {
  const [view, setView] = useFinanceView("work_view", {daily:"Daily earnings",plan:"EMI plan & graphs",range:"Range by route"}, account.days.some((d) => d.detail_available) ? "Daily earnings" : "EMI plan & graphs");
  return (
    <>
      <div className="f-actions" role="group" aria-label="Work and range views">
        {["Daily earnings", "EMI plan & graphs", "Range by route"].map((v) => (
          <button
            key={v}
            className={`f-chip ${view === v ? "active" : ""}`}
            aria-pressed={view === v}
            onClick={() => setView(v)}
          >
            {v}
          </button>
        ))}
      </div>
      {view === "Daily earnings" ? (
        <>
        {account.alignment && <section className="f-card"><h3>Distance behind this work plan</h3><p>{day(account.alignment.start)} – {day(account.alignment.end)} · Dataset {account.alignment.observed_days ? count(Number(account.alignment.observed_km))+" km" : "not available (no anchored km)"} · Estimated gaps {count(Number(account.alignment.estimated_km))} km · Total {count(Number(account.alignment.total_km))} km.</p><p className="f-caption">The trips, fares and costs below use this same distance ledger. Trip boundaries and gap activity remain estimates.</p></section>}
        <DailyEarnings account={account} />
        </>
      ) : view === "Range by route" ? (
        <WorkRange account={account} view="routes" />
      ) : (
        <>
          {!account.emi_outlook && <WorkRange account={account} />}
          <FinancialGraphs account={account} />
        </>
      )}
    </>
  );
}
// Public JSON map keyed by "oem/model" or "oem" (case-insensitive).
// Only configure a manufacturer-wide value if it applies to every model.
export function temperatureLimit(oem: string, model: string | null,
  config = process.env.NEXT_PUBLIC_BATTERY_TEMP_LIMITS_C) {
  if (!config || !oem?.trim()) return null;
  try {
    const limits = JSON.parse(config);
    const lookup = (name: string) => Object.entries(limits).find(
      ([key]) => key.trim().toLowerCase() === name.toLowerCase()
    )?.[1];
    const limit = (model?.trim() ? lookup(oem.trim() + "/" + model.trim()) : undefined)
      ?? lookup(oem.trim());
    return typeof limit === "number" && Number.isFinite(limit) && limit > 0 ? limit : null;
  } catch {
    return null;
  }
}

export function batteryReview(soh: number | null | undefined, temp: number | null | undefined, limit: number | null) {
  const health = soh == null || !Number.isFinite(soh) || soh < 0 || soh > 100 ? "" :
    soh < 70 ? "red" : soh < 80 ? "orange" : soh < 90 ? "yellow" : "green";
  const heat = temp == null || !Number.isFinite(temp) || limit == null ? "" : temp > limit ? "red" : "green";
  const messages = [];
  if (health === "red") messages.push("Critical — battery health is below 70%. Contact a service station immediately.");
  if (heat === "red") messages.push(`Critical — battery temperature exceeded the ${limit} °C limit. Request an immediate service review.`);
  if (health === "orange") messages.push("Arrange an urgent battery check.");
  if (health === "yellow") messages.push("Plan a battery check at the next service.");
  return {health, heat, messages};
}

function Programmes({
  account,
  kind,
  messages = [],
}: {
  messages?: string[];
  account: Account;
  kind: "battery" | "insurance" | "carbon";
}) {
  const work = account.work;
  if (kind === "insurance")
    return account.insurance_estimate ? <InsuranceEstimate account={account} /> : <RecordedInsurance assetId={account.asset_id} />;
  const review = messages.map(message => (
    <p key={message} className={message.startsWith("Critical") ? "f-error" : "f-caption"}>{message}</p>
  ));
  if (!work)
    return (
      <div className="f-card f-empty">
        {messages.length > 0 && <><h3>Maintenance review</h3>{review}</>}
        No {kind === "battery" ? "service" : kind} records for this account
      </div>
    );
  if (kind === "battery")
    return (
      <div className="f-detail-grid">
        <section className="f-card">
          <div className="f-section-head">
            <h3>Service schedule</h3>
            <Status value={work.maintenance.status} />
          </div>
          <dl className="f-facts">
            <div>
              <dt>Next service</dt>
              <dd>{day(work.maintenance.next_date)}</dd>
            </div>
            <div>
              <dt>Last service</dt>
              <dd>{day(work.maintenance.last_service)}</dd>
            </div>
          </dl>
          <p style={{ marginTop: 18 }}>{work.maintenance.service}</p>
          <Disclosure title="Service history">
            {work.maintenance.history.map((s) => (
              <div key={s.date} className="f-timeline-item">
                <span>
                  {s.work}
                  <small>{day(s.date)}</small>
                </span>
                <span>{s.status}</span>
              </div>
            ))}
          </Disclosure>
        </section>
        <section className="f-card">
          <h3>Maintenance review</h3>
          {messages.length ? review : <p className="f-caption" style={{ marginTop: 12 }}>
            Service records and battery readings are reviewed separately.
          </p>}
          <Disclosure title="Schedule basis">
            <p>
              Next service is estimated for {day(work.maintenance.next_date)}. Check any safety holds separately.
            </p>
          </Disclosure>
        </section>
      </div>
    );
  return (
    <>
      <div className="f-metrics">
        <Metric
          label="Estimated avoided emissions"
          value={`${count(work.carbon.avoided_kg)} kg CO₂`}
        />
        <Metric
          label="Fuel comparator"
          value={`${count(work.carbon.fuel_kg)} kg CO₂`}
        />
        <Metric
          label="Electricity emissions"
          value={`${count(work.carbon.grid_kg)} kg CO₂`}
        />
        <Metric label="Credit status" value="Awaiting verification" />
      </div>
      <DataChart
        title="Cumulative estimated avoided emissions"
        unit="kg CO₂"
        data={work.charts.daily.map((d) => ({
          label: day(d.label).split(" ").slice(0, 2).join(" "),
          value: d.avoided_kg,
        }))}
      />
      <div className="f-detail-grid">
        <DataChart
          title="Emissions comparison" xLabel="Energy source"
          unit="kg CO₂"
          bar
          data={[
            { label: "Fuel comparator", value: work.carbon.fuel_kg },
            { label: "Electricity", value: work.carbon.grid_kg },
            { label: "Avoided", value: work.carbon.avoided_kg },
          ]}
        />
        <section className="f-card">
          <h3>Emissions estimate</h3>
          <Disclosure>
            <p>Estimated emissions compare electric driving with a fuel vehicle.</p>
            <p className="f-source">
              Assumed factors. Credit issuance and proceeds are not
              recorded.
            </p>
          </Disclosure>
        </section>
      </div>
    </>
  );
}
function historyChartData(asset: HistoryAsset, history: HistoryPortfolio) {
  const trace = (field: string) =>
    (asset.series[field] || []).map((p) => ({
      label: new Date(p.time).toLocaleString("en-IN", {
        timeZone: history.timezone || "Asia/Kolkata",
        day: "numeric",
        month: "short",
        hour: "2-digit",
        minute: "2-digit",
      }),
      time: Date.parse(p.time),
      value: p.value,
      ...(p.evidence ? { evidence: p.evidence } : {}),
    }));
  const domain =
    history.window_start_at && history.window_end_at
      ? ([
          Date.parse(history.window_start_at),
          Date.parse(history.window_end_at),
        ] as [number, number])
      : undefined;
  return {trace, domain};
}

type VehicleHistory = { history: HistoryPortfolio; asset: HistoryAsset };

export function VehicleData({history, asset}: VehicleHistory) {
  const {partnerId, revision, asOf} = useFinance();
  const [date, setDate] = useState("");
  const [retry, setRetry] = useState(0);
  const valid = !!date && date >= history.window_start && date <= history.window_end;
  // Calendar dates are inclusive in the partner timezone. Ask for fresh daily
  // aggregates because the full-period traces have already been downsampled.
  const path = valid ? `/finance/assets/${encodeURIComponent(asset.id)}/history?${new URLSearchParams({
    partner_id: partnerId, start: date, end: date,
  })}` : null;
  const {data, error} = useFinanceRead<HistoryPortfolio>(path, revision + retry, asOf);
  const selected = date ? data : history;
  const vehicle = date ? data?.assets.find(a => a.id === asset.id) : asset;
  return <>
    <section className="f-card f-section-head">
      <div>
        <h3>{date ? day(date) : "All dates"}</h3>
        <small>{day(history.window_start)} – {day(history.window_end)} · {history.timezone}</small>
      </div>
      <div className="f-actions">
        <label>Data date <input type="date" className="f-input" min={history.window_start}
          max={history.window_end} value={date} onChange={e => setDate(e.target.value)} /></label>
        <button type="button" className="f-button" disabled={!date} onClick={() => setDate("")}>All dates</button>
      </div>
    </section>
    {date && !valid ? <p role="alert">Choose a date within the reporting period.</p>
      : date && error ? <p role="alert">{error} <button className="f-button" type="button" onClick={() => setRetry(n => n + 1)}>Retry</button></p>
      : !selected ? <p role="status">Loading data for {day(date)}…</p>
      : date && (selected.window_start !== date || selected.window_end !== date) ?
        <p role="alert">The returned period does not match the selected date.</p>
      : !vehicle || (date && !vehicle.daily.some(d => d.date === date) && !vehicle.issues.length) ?
        <p role="status" className="f-card">No records for {day(date)}.</p>
      : <VehicleDataResults key={date} asset={vehicle} history={selected} />}
  </>;
}

function VehicleDataResults({history, asset}: VehicleHistory) {
  const {trace, domain} = historyChartData(asset, history);
  return (
    <>
      <QualityCharts history={history} />
      <div className="f-chart-grid">
        <DataChart
          title="Odometer consistency"
          unit="km"
          xDomain={domain}
          data={trace("odometer_km")}
        />
        <DataChart
          title="Independent movement evidence"
          unit="km/h"
          xDomain={domain}
          data={trace("speed")}
        />
      </div>
      <section className="f-card">
        <div className="f-section-head">
          <h3>Signal coverage</h3>
          <small>{day(history.data_through)}</small>
        </div>
        <div className="f-table-scroll" tabIndex={0}>
          <table className="f-table">
            <thead>
              <tr>
                <th>Signal</th>
                <th>Present readings</th>
                <th>Eligible readings</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(asset.fields).map(([field, v]) => (
                <tr key={field}>
                  <td>{field.replaceAll("_", " ")}</td>
                  <td>{count(v.present ?? v.observed)}</td>
                  <td>{count(v.eligible ?? v.observed)}</td>
                  <td>
                    {v.states
                      .map((s) => s.replaceAll("_", " "))
                      .join(", ")}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section className="f-card">
        <h3>Items to review</h3>
        <Disclosure title={`${asset.issues.length} data items`}>
          <div className="f-scroll-list" tabIndex={0} aria-label="Data items">{asset.issues.map((i) => (
              <p key={i.id}>
                {i.message.replace(`${asset.external_asset_id}: `, "")} ·{" "}
                {day(i.detected_at)}
              </p>
            ))}
          </div>
        </Disclosure>
      </section>
    </>
  );
}

function RecordedMap({ asset }: { asset: HistoryAsset }) {
  const positions = asset.gps_samples ?? [];
  const [choice, choose] = useState("");
  const [shared, share] = useState("");
  const date = (time: string) => new Date(Date.parse(time) + 330 * 60000).toISOString().slice(0, 10);
  const days = [...new Set(positions.map(p => date(p.time)))].sort().reverse();
  const [selectedDay, selectDay] = useState("");
  const activeDay = days.includes(selectedDay) ? selectedDay : days[0];
  const samples = positions.filter(p => date(p.time) === activeDay);
  const point = samples.find(p => p.time === choice) ?? samples.at(-1);
  if (!point) return <p className="f-card">No qualified GPS readings in this period.</p>;
  const coords = point.lat + "," + point.lng;
  const maps = "https://www.google.com/maps";
  return <section className="f-card f-page" aria-label="Recorded positions">
    <div className="f-section-head"><h3>Recorded GPS · {asset.external_asset_id}</h3><span>Masked coordinates · IST</span></div>
    <div className="f-toolbar">
      <label>Recording date <select className="f-input" value={activeDay}
        onChange={e => {selectDay(e.target.value); choose(""); share("");}}>
        {days.map(d => <option key={d}>{d}</option>)}
      </select></label>
      <label>Sample time <select className="f-input" value={point.time}
        onChange={e => {choose(e.target.value); share("");}}>
        {samples.map(p => <option key={p.time} value={p.time}>{new Date(p.time).toLocaleTimeString("en-GB", {timeZone:"Asia/Kolkata"})}</option>)}
      </select></label>
    </div>
    <div className="trip-map-frame">
      {shared === coords ? <iframe title="Recorded position on Google Maps" src={maps+"?q="+coords+"&z=16&output=embed"} referrerPolicy="no-referrer" allowFullScreen /> :
        <div className="trip-map-empty">
          <strong>{coords}</strong>
          <p>Opening the map shares this position with Google.</p>
          <button type="button" className="f-button" onClick={() => share(coords)}>Show on Google Maps</button>
        </div>}
    </div>
    <div className="f-section-head"><span>{point.proxy ? "Provider event time" : "GPS time"} · {point.clock} · Up to 24 samples per day</span>
      <a className="f-link" target="_blank" rel="noreferrer" href={maps+"/search/?api=1&query="+coords}>Open Google Maps ↗</a>
    </div>
    <p className="f-caption">The export may mask locations. A recorded position alone cannot confirm a trip, parking or charging.</p>
  </section>;
}

function AssetRecord({
  asset,
  account,
  history,
}: {
  asset: HistoryAsset;
  account: Account;
  history: HistoryPortfolio;
}) {
  const { query, partnerId } = useFinance();
  const telemetryOnly = partnerId === "company-telemetry";
  const [tab, setTab] = useFinanceView("tab", {finance:"Finance",work:"Work & range",usage:"Usage",battery:"Battery & service",insurance:"Insurance & rewards",carbon:"Carbon",quality:"Data",map:"Map"}, telemetryOnly ? "Usage" : "Finance");
  const tabs = [
    "Finance",
    "Work & range",
    ...(telemetryOnly ? ["Map"] : []),
    "Usage",
    "Battery & service",
    "Insurance & rewards",
    "Carbon",
    "Data",
  ];
  const limit = temperatureLimit(account.oem, account.model);
  const {health, heat, messages} = batteryReview(asset.fields.soh?.mean, asset.fields.temp_max?.max, limit);
  const {trace, domain} = historyChartData(asset, history);
  return (
    <div className="f-page">
      <div>
        <div className="f-breadcrumb">
          <Link href={`/finance?${query}`}>Portfolio</Link>
          <span>/</span>
          <Link href={`/finance/oems/${account.oem}?${query}`}>
            {companyName(account.oem)}
          </Link>
          <span>/</span>
          <span>{account.account_ref || account.vehicle_ref}</span>
        </div>
        <div className="f-page-head">
          <div>
            <h1>{account.customer || asset.external_asset_id}</h1>
            <p>
              {asset.profile.variant || companyName(account.oem)} ·{" "}
              {asset.external_asset_id}
            </p>
          </div>
          <div className="f-actions">
            <Status value={account.status} />
            <ExportButton
              path={`/finance/emi/export.csv?${new URLSearchParams({ partner_id: history.partner_scope, asset_id: asset.id })}`}
              label="Account CSV"
              filename="trickee-account.csv"
            />
          </div>
        </div>
      </div>
      <div className="f-tabs" role="tablist" aria-label="Account details">
        {tabs.map((t) => (
          <button
            key={t}
            id={`account-tab-${tabs.indexOf(t)}`}
            role="tab"
            aria-controls="account-tab-panel"
            tabIndex={tab === t ? 0 : -1}
            aria-selected={tab === t}
            onClick={() => setTab(t)}
            onKeyDown={(e) => {
              const i = tabs.indexOf(t);
              const next =
                e.key === "ArrowRight"
                  ? tabs[(i + 1) % tabs.length]
                  : e.key === "ArrowLeft"
                    ? tabs[(i + tabs.length - 1) % tabs.length]
                    : e.key === "Home"
                      ? tabs[0]
                      : e.key === "End"
                        ? tabs[tabs.length - 1]
                        : null;
              if (next) {
                e.preventDefault();
                setTab(next);
                document
                  .getElementById(`account-tab-${tabs.indexOf(next)}`)
                  ?.focus();
              }
            }}
          >
            {t}
          </button>
        ))}
      </div>
      <div
        id="account-tab-panel"
        role="tabpanel"
        aria-labelledby={`account-tab-${tabs.indexOf(tab)}`}
        className="f-page"
      >
        {telemetryOnly && tab === "Map" && <RecordedMap asset={asset} />}
        {telemetryOnly && !["Map", "Usage", "Battery & service", "Data"].includes(tab) && (
          <section className="f-card" role="status">
            <h3>{tab} unavailable</h3>
            <p>The company export contains vehicle readings only. Select Usage, Battery &amp; service or Data to review them.</p>
          </section>
        )}
        {!telemetryOnly && tab === "Finance" && (
          <>
            <div className="f-metrics">
              <Metric
                label="Scheduled EMI"
                value={amount(account.scheduled, account.currency)}
              />
              <Metric
                label="Recorded paid"
                value={amount(account.paid, account.currency)}
              />
              <Metric
                label="Instalment balance"
                value={amount(account.instalment_balance, account.currency)}
                tone={account.status === "overdue" ? "danger" : ""}
              />
              <Metric label="Due date" value={day(account.due_date)} />
            </div>
            <EmiFundingOutlook account={account} />
            <div className="f-detail-grid">
              <Payments account={account} />
              <AccountEvidence account={account} />
            </div>
            <LoanEstimate account={account} />
          </>
        )}
        {!telemetryOnly && tab === "Work & range" && <WorkDetails account={account} />}
        {tab === "Usage" && (
          <>
            <div className="f-metrics">
              <Metric
                label="Dataset distance"
                value={historyDistance(asset)}
                note={asset.distance_reason}
              />
              <Metric
                label="Days with readings"
                value={String(asset.observed_days)}
              />
              <Metric
                label="Distance coverage"
                value={`${asset.eligible_days} days`}
              />
              <Metric label="Data through" value={day(history.data_through)} />
            </div>
            <div className="f-chart-grid">
              <DataChart
                title="Daily observed distance" totalColumns={["value"]}
                unit="km"
                bar
                data={asset.daily.map((d) => ({
                  label: day(d.date).split(" ").slice(0, 2).join(" "),
                  value: d.distance_km,
                }))}
              />
              <DataChart
                title="Charge history"
                unit="%"
                xDomain={domain}
                data={trace("soc")}
              />
            </div>
            <DrivingScoreCard score={account.driving_score} />
            <ActivityCharts history={history} />
            <HourHeatmap asset={asset} />
            <div className="f-chart-grid">
              <DataChart
                title="Measured speed"
                unit="km/h"
                xDomain={domain}
                data={trace("speed")}
              />
              <DataChart
                title="Reported odometer"
                unit="km"
                xDomain={domain}
                data={trace("odometer_km")}
              />
            </div>
            <div className="f-chart-grid">
              <DataChart
                title="Cumulative eligible distance"
                unit="km"
                xDomain={domain}
                data={trace("eligible_distance_km")}
              />
              <DataChart
                title="Measured speed distribution" totalColumns={["value"]} xLabel="Speed (km/h)"
                unit="De-duplicated observations"
                bar
                data={Object.entries(asset.speed_bins || {}).map(
                  ([label, value]) => ({ label, value }),
                )}
              />
            </div>
            {account.demo ? <AccountWorkdayCharts key={account.asset_id} account={account} /> : (
            <div className="f-chart-grid">
              <InputNeeded
                title="SOC efficiency by discharge window"
                reason="Qualified discharge windows have not been established for this history."
                action="Confirm aligned distance and SOC, charging or swap boundaries, and an applicable battery profile. A qualifying window needs at least 5 km and a 5-point SOC drop."
              />
              <InputNeeded
                title="Charging timeline & duration"
                reason="Verified charging session boundaries and duration are not available."
                action="Provide documented mode semantics and continuous start/end observations. SOC rises or stationary samples alone do not establish a completed charging session."
              />
            </div>
            )}
            <Disclosure title="Distance and coverage">
              <p>
                Only accepted observed intervals contribute to distance. Missing
                or excluded intervals are not zero work.
              </p>
              <p>
                {day(history.window_start)}–{day(history.window_end)} ·{" "}
                {history.timezone}
              </p>
            </Disclosure>
          </>
        )}
        {tab === "Battery & service" && (
          <>
            <div className="f-metrics">
              <Metric
                label="Reported battery health"
                tone={health && "battery-" + health}
                note={health === "red" ? "Critical" : undefined}
                value={
                  asset.fields.soh?.mean == null
                    ? "Not available"
                    : `${count(asset.fields.soh.mean)}%`
                }
              />
              <Metric
                label="Highest reported temperature"
                tone={heat && "battery-" + heat}
                note={heat === "red" ? "Critical" : asset.fields.temp_max?.max != null && !limit ? "Manufacturer limit unavailable" : undefined}
                value={
                  asset.fields.temp_max?.max == null
                    ? "Not available"
                    : `${count(asset.fields.temp_max.max)} °C`
                }
              />
              <Metric
                label="Reported charge cycles"
                value={count(asset.fields.cycles?.max)}
              />
              <Metric
                label="Data reviews"
                value={String(asset.issues.length)}
              />
            </div>
            {telemetryOnly ? <p className="f-caption">No service records supplied.</p> : <Programmes account={account} kind="battery" messages={messages} />}
            <div className="f-chart-grid">
              <DataChart
                title="Battery temperature"
                unit="°C"
                xDomain={domain}
                data={trace("temp_max")}
              />
              <DataChart
                title="Reported battery health"
                unit="%"
                xDomain={domain}
                data={trace("soh")}
              />
            </div>
            <DataChart
              title="Reported charge cycles"
              unit="cycles"
              xDomain={domain}
              data={trace("cycles")}
            />
          </>
        )}
        {!telemetryOnly && tab === "Insurance & rewards" && (
          <Programmes account={account} kind="insurance" />
        )}
        {!telemetryOnly && tab === "Carbon" && <Programmes account={account} kind="carbon" />}
        {tab === "Data" && (
          <VehicleData key={query} history={history} asset={asset} />
        )}
      </div>
    </div>
  );
}

export function DealerPage({
  oem,
  assetId,
}: {
  oem?: string;
  assetId?: string;
}) {
  const { partner, revision, query, asOf } = useFinance();
  const { data, error } = useDealer(assetId, oem);
  const [search, setSearch] = useState("");
  const route = assetId ? `/finance/assets/${assetId}/history` : oem ? `/finance/oems/${oem}` : "/finance/oems";
  const { data: history, error: failure } = useFinanceRead<HistoryPortfolio>(`${route}?${query}`, revision, asOf);
  // Collections do not depend on provider-history decoding. Keep urgent accounts
  // usable while the independent OEM read warms up or needs a retry.
  if(data&&!assetId&&!oem&&!history)return <div className="f-page">
    <div className="f-page-head"><div><h1>Portfolio overview</h1><p>{data.accounts.length} vehicles · {partner?.id==='dealer-finance-demo'?'Trickee Finance':partner?.name}</p></div><div className="f-actions"><Link className="f-button" href={`/finance/reports?${query}`}>Reports & email</Link><ExportButton path={`/finance/reports/showcase.csv?${query}`}/></div></div>
    <FinancialCards data={data}/>
    {data.partner_id !== "company-telemetry" && <UrgentAccounts data={data}/>}
    {failure?<div role="alert" className="f-error">Vehicle history: {failure}<button type="button" className="f-button" onClick={()=>window.dispatchEvent(new Event('trickee:finance-refresh'))}>Retry vehicle history</button></div>:<section className="f-card" role="status">Loading vehicle history and OEM charts… Financial accounts above are ready.</section>}
  </div>;
  if (error || failure)
    return (
      <div role="alert" className="f-error">
        {error || failure}
        <button className="f-button" onClick={() => window.location.reload()}>
          Try again
        </button>
      </div>
    );
  if (!data || !history)
    return (
      <div role="status" className="f-loading">
        Loading portfolio…
      </div>
    );
  if (assetId) {
    const asset = history.assets[0],
      account = data.accounts[0];
    if (account && !account.has_history)
      return <RecordedVehicle account={account} />;
    return asset && account ? (
      <AssetRecord
        key={assetId}
        asset={asset}
        account={account}
        history={history}
      />
    ) : (
      <div className="f-card f-empty">This account is unavailable.</div>
    );
  }
  const dailyDates = [
    ...new Set(history.assets.flatMap((a) => a.daily.map((d) => d.date))),
  ].sort();
  return (
    <div className="f-page">
      <div className="f-page-head">
        <div>
          {oem && (
            <div className="f-breadcrumb">
              <Link href={`/finance?${query}`}>Portfolio</Link>
              <span>/</span>
              <span>{companyName(oem)}</span>
            </div>
          )}
          <h1>
            {oem ? `${companyName(oem)} portfolio` : "Portfolio overview"}
          </h1>
          <p>
            {history.total_assets} vehicles
            {oem ? "" : ` across ${history.oems.length} OEMs`} · {partner?.id==='dealer-finance-demo'?'Trickee Finance':partner?.name}
          </p>
        </div>
        <div className="f-actions">
          <a className="f-button" href="#finance-insights">
            View graphs
          </a>
          <Link className="f-button" href={`/finance/reports?${query}`}>
            Reports & email
          </Link>
          <ExportButton
            path={`/finance/reports/showcase.csv?${query}${oem ? `&oem=${oem}` : ""}`}
          />
        </div>
      </div>
      <FinancialCards data={data} oem={oem} />
      {!oem ? (
        <>
          <div className={data.partner_id === "company-telemetry" ? "f-page" : "f-home-grid"}>
            <OemCards history={history} data={data} />
            {data.partner_id !== "company-telemetry" && <UrgentAccounts data={data} />}
          </div>
          <PortfolioInsights history={history} data={data} />
        </>
      ) : (
        <>
          <div className="f-toolbar">
            <input
              aria-label="Find vehicle or account"
              className="f-input f-search"
              placeholder="Find a vehicle or customer…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <small>
              {day(history.window_start)}–{day(history.window_end)} vehicle
              history
            </small>
          </div>
          <VehicleCards history={history} data={data} search={search} />
          <PortfolioInsights history={history} data={data} operating />
          <div className="f-chart-grid">
            <DataChart
              title="Daily observed distance" totalColumns={["value"]}
              unit="km"
              bar
              data={dailyDates.map((date) => {
                const values = history.assets.flatMap((a) =>
                  a.daily
                    .filter((d) => d.date === date && d.distance_km !== null)
                    .map((d) => d.distance_km!),
                );
                return {
                  label: day(date).split(" ").slice(0, 2).join(" "),
                  value: values.length
                    ? values.reduce((s, v) => s + v, 0)
                    : null,
                };
              })}
            />
            {data.partner_id !== "company-telemetry" && <UrgentAccounts data={data} />}
          </div>
        </>
      )}
    </div>
  );
}
