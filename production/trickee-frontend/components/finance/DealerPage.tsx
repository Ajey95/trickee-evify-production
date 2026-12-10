"use client";
import { useEffect, useState } from "react";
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
import { RecordedInsurance } from "./RecordedInsurance";
import { ChevronRight } from "lucide-react";
import { financeRead } from "@/lib/finance-api";
import type { HistoryPortfolio, HistoryAsset } from "@/types/finance";
import { useFinance } from "./FinanceWorkspace";
import {
  type Account,
  type Dealer,
  useDealer,
  amount,
  count,
  day,
  companyName,
  Status,
  Metric,
  DataChart,
  Disclosure,
  ExportButton,
  Pagination,
} from "./dealer";

function FinancialCards({ data, oem }: { data: Dealer; oem?: string }) {
  const { query } = useFinance();
  const scopeQuery = query + (oem ? `&oem=${oem}` : "");
  return (
    <div className="f-metrics">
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
          value={amount(data.summary[m.key], data.currency)}
          note={
            m.key === "collected"
              ? new Date(data.month + "T12:00:00").toLocaleDateString("en-IN", {
                  month: "long",
                  year: "numeric",
                })
              : data.has_statement
                ? `${data.summary_counts[m.key] || 0} accounts`
                : "Statement pending"
          }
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
      {rows.slice(0, 3).map((a) => (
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
      {!rows.length && (
        <div className="f-empty">
          {data.has_statement
            ? "No urgent accounts"
            : "Repayment statement pending"}
        </div>
      )}
      <small className="f-source">
        {data.source_as_of
          ? `Payments as of ${day(data.source_as_of)}`
          : "No repayment records received"}
      </small>
    </section>
  );
}
function CollectionsCharts({ data }: { data: Dealer }) {
  return (
    <div className="f-chart-grid">
      <DataChart
        title="Scheduled vs received"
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
        <div className="f-ageing">
          {data.ageing.map((a) => (
            <div className="f-age-row" key={a.label}>
              <span>{a.label}</span>
              <span className="f-age-bar">
                <i
                  style={{
                    width: `${(a.count / Math.max(1, ...data.ageing.map((x) => x.count))) * 100}%`,
                  }}
                />
              </span>
              <strong>{a.count}</strong>
            </div>
          ))}
        </div>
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
  const [view, setView] = useState(operating ? "Activity" : "Collections");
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
        <CollectionsCharts data={data} />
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
                  <small>{o.vehicle_count} vehicles</small>
                </div>
                <ChevronRight
                  size={17}
                  style={{ marginLeft: "auto", color: "#7c91a5" }}
                />
              </div>
              <div className="f-oem-balance">
                <strong>
                  {data.has_statement
                    ? amount(
                        balances.reduce((s, b) => s + Number(b), 0),
                        data.currency,
                      )
                    : "No EMI records"}
                </strong>
                <small>{data.has_statement ? "recorded overdue" : ""}</small>
              </div>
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
  const [page, setPage] = useState(1);
  useEffect(() => setPage(1), [search, history.scope_fingerprint]);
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
      <div className="f-vehicles">
        {vehicles.slice((page - 1) * 9, page * 9).map((a) => {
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
                  <small>Observed distance</small>
                  <strong>
                    {count(a.distance_km)}
                    {a.distance_km !== null ? " km" : ""}
                  </strong>
                </div>
              </div>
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
      <div className="f-pagination">
        <span>
          {vehicles.length} vehicles · Page {page}
        </span>
        <div className="f-actions">
          <button
            className="f-button"
            disabled={page === 1}
            onClick={() => setPage((p) => p - 1)}
          >
            Previous
          </button>
          <button
            className="f-button"
            disabled={page * 9 >= vehicles.length}
            onClick={() => setPage((p) => p + 1)}
          >
            Next
          </button>
        </div>
      </div>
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
      <div className="f-table-scroll" tabIndex={0}>
        <table className="f-table">
          <thead>
            <tr>
              <th>Due date</th>
              <th>Scheduled</th>
              <th>Recorded paid</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {account.payments.map((p) => (
              <tr key={p.instalment_ref}>
                <td>{day(p.due_date)}</td>
                <td>{amount(p.scheduled_amount, account.currency)}</td>
                <td>{amount(p.confirmed_paid, account.currency)}</td>
                <td>
                  <Status value={p.kind} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!account.payments.length && (
        <p className="f-empty">No repayment statement on file</p>
      )}
    </section>
  );
}
function AccountEvidence({ account }: { account: Account }) {
  return (
    <section className="f-card">
      <h3>Payment calculation</h3>
      <p className="f-caption">
        Total due balance:{" "}
        <strong>{amount(account.balance, account.currency)}</strong>
      </p>
      <Disclosure>
        <ol>
          {account.steps.map((step, i) => (
            <li key={i}>{step}</li>
          ))}
        </ol>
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
              label="Operating contribution"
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
              title="Weekly work"
              unit="km"
              bar
              data={work.weekly.map((w) => ({ label: w.label, value: w.km }))}
            />
            <section className="f-card">
              <h3>Work-plan calculation</h3>
              <Disclosure>
                <p>
                  {amount(account.balance, account.currency)} total due balance
                  ÷ {amount(work.net_per_km, account.currency)} contribution per
                  kilometre = {count(work.required_km)} km.
                </p>
                <p>
                  Operating contribution = recorded payouts − work costs.
                  Available work uses the recent seven-day average and remaining
                  days.
                </p>
                <p className="f-source">{work.method.basis}</p>
              </Disclosure>
              <dl className="f-facts" style={{ marginTop: 16 }}>
                <div>
                  <dt>Recorded payouts</dt>
                  <dd>{amount(work.payout, account.currency)}</dd>
                </div>
                <div>
                  <dt>Work costs</dt>
                  <dd>{amount(work.costs, account.currency)}</dd>
                </div>
                <div>
                  <dt>Operating net</dt>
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
              <div className="f-facts" style={{ marginTop: 22 }}>
                <div>
                  <dt>Estimated range above reserve</dt>
                  <dd>{count(selected.range_km)} km</dd>
                </div>
                <div>
                  <dt>Estimated arrival charge</dt>
                  <dd>{count(selected.arrival_soc)}%</dd>
                </div>
              </div>
              <DataChart
                title="Arrival charge by route"
                unit="% · declared planning scenario"
                bar
                data={work.routes.map((r) => ({
                  label: r.name,
                  value: r.arrival_soc,
                }))}
              />
              <Disclosure title="Range calculation">
                <p>
                  {work.usable_kwh} kWh usable battery × ({work.soc}% charge −{" "}
                  {work.reserve}% reserve) ÷ {selected.wh_per_km} Wh/km.
                </p>
                <p>
                  Route consumption: {selected.wh_per_km} Wh/km. These route
                  scenarios use declared planning inputs.
                </p>
              </Disclosure>
            </>
          )}
        </section>
      )}
    </>
  );
}
function WorkDetails({ account }: { account: Account }) {
  const [view, setView] = useState(
    account.days.some((d) => d.detail_available)
      ? "Daily earnings"
      : "EMI plan & graphs",
  );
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
        <DailyEarnings account={account} />
      ) : view === "Range by route" ? (
        <WorkRange account={account} view="routes" />
      ) : (
        <>
          <WorkRange account={account} />
          <FinancialGraphs account={account} />
        </>
      )}
    </>
  );
}
function Programmes({
  account,
  kind,
}: {
  account: Account;
  kind: "battery" | "insurance" | "carbon";
}) {
  const work = account.work;
  if (!work && kind === "insurance")
    return <RecordedInsurance assetId={account.asset_id} />;
  if (!work)
    return (
      <div className="f-card f-empty">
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
          <p className="f-caption" style={{ marginTop: 12 }}>
            Service records and battery readings are reviewed separately.
          </p>
          <Disclosure title="Schedule basis">
            <p>
              Last service {day(work.maintenance.last_service)} +{" "}
              {work.maintenance.interval_days} days = next service{" "}
              {day(work.maintenance.next_date)}. This is the declared demo
              service policy. Service records do not clear a driving safety
              hold.
            </p>
          </Disclosure>
        </section>
      </div>
    );
  if (kind === "insurance")
    return (
      <>
        <div className="f-metrics">
          <Metric
            label="Recorded premium"
            value={amount(work.insurance.current_premium, account.currency)}
          />
          <Metric
            label="Illustrative premium"
            value={amount(
              work.insurance.illustrative_premium,
              account.currency,
            )}
            note="Subject to insurer review"
          />
          <Metric
            label="Qualifying trips"
            value={String(work.insurance.eligible_trips)}
            note="Programme examples"
          />
          <Metric
            label="Reward eligibility"
            value={work.rewards.status}
            note={work.rewards.benefit}
          />
        </div>
        <div className="f-detail-grid">
          <section className="f-card">
            <h3>Driving & insurance review</h3>
            <dl className="f-facts" style={{ marginTop: 16 }}>
              <div>
                <dt>Recorded braking events</dt>
                <dd>{work.insurance.braking_events}</dd>
              </div>
              <div>
                <dt>Recorded acceleration events</dt>
                <dd>{work.insurance.acceleration_events}</dd>
              </div>
            </dl>
            <Disclosure title="Recommendation basis">
              <p>
                {work.insurance.basis}. {work.insurance.status}.
              </p>
              <p>
                At least {work.insurance.rule.min_trips} qualifying trips, at
                most {work.insurance.rule.max_braking} braking events and{" "}
                {work.insurance.rule.max_acceleration} acceleration events
                qualify for an illustrative {work.insurance.rule.discount_pct}%
                reduction.
              </p>
              <p>
                This account: {work.insurance.eligible_trips} trips,{" "}
                {work.insurance.braking_events} braking events,{" "}
                {work.insurance.acceleration_events} acceleration events.
                Applied illustrative reduction: {work.insurance.discount_pct}%.
              </p>
              <p>
                {amount(work.insurance.current_premium, account.currency)} × (1
                − {work.insurance.discount_pct}/100) ={" "}
                {amount(work.insurance.illustrative_premium, account.currency)}.
              </p>
              <p>
                Driving examples are separate from the imported vehicle history.
                An insurer decision has not been recorded.
              </p>
            </Disclosure>
          </section>
          <section className="f-card">
            <h3>Programme history</h3>
            {work.rewards.events.map((e) => (
              <div className="f-timeline-item" key={e.reference}>
                <span>
                  {e.action}
                  <small>{day(e.date)}</small>
                </span>
                <Status value={work.rewards.status} />
              </div>
            ))}
            <p className="f-source">
              Benefits are subject to programme review.
            </p>
          </section>
        </div>
      </>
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
          title="Emissions comparison"
          unit="kg CO₂"
          bar
          data={[
            { label: "Fuel comparator", value: work.carbon.fuel_kg },
            { label: "Electricity", value: work.carbon.grid_kg },
            { label: "Avoided", value: work.carbon.avoided_kg },
          ]}
        />
        <section className="f-card">
          <h3>Carbon calculation</h3>
          <Disclosure>
            <p>
              Fuel comparator: {count(work.distance_km)} km ×{" "}
              {work.carbon.fuel_factor} kg/km = {count(work.carbon.fuel_kg)} kg
              CO₂.
            </p>
            <p>
              Electricity: {count(work.carbon.energy_kwh)} kWh ×{" "}
              {work.carbon.grid_factor} kg/kWh = {count(work.carbon.grid_kg)} kg
              CO₂.
            </p>
            <p>
              Signed difference: {count(work.carbon.fuel_kg)} −{" "}
              {count(work.carbon.grid_kg)} = {count(work.carbon.avoided_kg)} kg
              CO₂.
            </p>
            <p className="f-source">
              Demonstration factors. Credit issuance and proceeds are not
              recorded.
            </p>
          </Disclosure>
        </section>
      </div>
    </>
  );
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
  const { query, partner } = useFinance();
  const [tab, setTab] = useState("Finance"),
    [issuePage, setIssuePage] = useState(1);
  useEffect(() => {
    const t = new URLSearchParams(window.location.search).get("tab");
    if (t === "work") setTab("Work & range");
    else if (t === "usage") setTab("Usage");
    else if (t === "quality") setTab("Data");
    else if (t === "insurance") setTab("Insurance & rewards");
  }, []);
  const tabs = [
    "Finance",
    "Work & range",
    "Usage",
    "Battery & service",
    "Insurance & rewards",
    "Carbon",
    "Data",
  ];
  const trace = (field: string) =>
    (asset.series[field] || []).map((p) => ({
      label: new Date(p.time).toLocaleString("en-IN", {
        timeZone: partner?.timezone || "Asia/Kolkata",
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
        {tab === "Finance" && (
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
            <div className="f-detail-grid">
              <Payments account={account} />
              <AccountEvidence account={account} />
            </div>
          </>
        )}
        {tab === "Work & range" && <WorkDetails account={account} />}
        {tab === "Usage" && (
          <>
            <div className="f-metrics">
              <Metric
                label="Observed distance"
                value={`${count(asset.distance_km)}${asset.distance_km == null ? "" : " km"}`}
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
                title="Daily observed distance"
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
                title="Measured speed distribution"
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
                value={
                  asset.fields.soh?.mean == null
                    ? "Not available"
                    : `${count(asset.fields.soh.mean)}%`
                }
              />
              <Metric
                label="Highest reported temperature"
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
            <Programmes account={account} kind="battery" />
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
        {tab === "Insurance & rewards" && (
          <Programmes account={account} kind="insurance" />
        )}
        {tab === "Carbon" && <Programmes account={account} kind="carbon" />}
        {tab === "Data" && (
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
                {asset.issues
                  .slice((issuePage - 1) * 10, issuePage * 10)
                  .map((i) => (
                    <p key={i.id}>
                      {i.message.replace(`${asset.external_asset_id}: `, "")} ·{" "}
                      {day(i.detected_at)}
                    </p>
                  ))}
                <Pagination
                  page={issuePage}
                  total={asset.issues.length}
                  size={10}
                  onChange={setIssuePage}
                />
              </Disclosure>
            </section>
          </>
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
  const { partnerId, partner, start, end, revision, query } = useFinance();
  const { data, error } = useDealer(assetId, oem);
  const [history, setHistory] = useState<HistoryPortfolio | null>(null),
    [failure, setFailure] = useState(""),
    [search, setSearch] = useState("");
  useEffect(() => {
    const c = new AbortController();
    setHistory(null);
    setFailure("");
    const route = assetId
      ? `/finance/assets/${assetId}/history`
      : oem
        ? `/finance/oems/${oem}`
        : "/finance/oems";
    financeRead<HistoryPortfolio>(`${route}?${query}`, c.signal)
      .then((r) => {
        if (!c.signal.aborted) setHistory(r);
      })
      .catch((e) => {
        if (!c.signal.aborted) setFailure(e.message);
      });
    return () => c.abort();
  }, [partnerId, start, end, revision, query, oem, assetId]);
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
            {oem ? "" : ` across ${history.oems.length} OEMs`} · {partner?.name}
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
          <div className="f-home-grid">
            <OemCards history={history} data={data} />
            <UrgentAccounts data={data} />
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
              title="Daily observed distance"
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
            <UrgentAccounts data={data} />
          </div>
        </>
      )}
    </div>
  );
}
