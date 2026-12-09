"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { financeApi } from "@/lib/finance-api";
import type { FinanceDetail, MetricValue } from "@/types/finance";
import { useFinance } from "./FinanceWorkspace";
import {
  DataChart,
  Disclosure,
  Metric,
  ExportButton,
  day,
  amount,
  type Account,
} from "./dealer";
import { RecordedInsurance } from "./RecordedInsurance";
import { InputNeeded } from "./DealerAnalytics";

export function RecordedVehicle({ account }: { account: Account }) {
  const { partnerId, start, end, revision, query, partner } = useFinance();
  const [data, setData] = useState<FinanceDetail | null>(null),
    [error, setError] = useState(""),
    [tab, setTab] = useState("Finance");
  useEffect(() => {
    const c = new AbortController();
    setData(null);
    setError("");
    financeApi
      .detail(account.asset_id, partnerId, start, end, c.signal)
      .then((r) => {
        if (!c.signal.aborted) setData(r);
      })
      .catch((e) => {
        if (!c.signal.aborted) setError(e.message);
      });
    return () => c.abort();
  }, [account.asset_id, partnerId, start, end, revision]);
  if (error)
    return (
      <p role="alert" className="f-error">
        {error}
      </p>
    );
  if (!data)
    return (
      <p role="status" className="f-loading">
        Loading vehicle records…
      </p>
    );
  const series =
    (
      data.analytics as typeof data.analytics & {
        series?: {
          time: string;
          soc: number | null;
          speed: number | null;
          current: number | null;
          temp_max: number | null;
        }[];
      }
    ).series || [];
  const trace = (field: "soc" | "speed" | "current" | "temp_max") =>
    series.map((r) => ({
      label: new Date(r.time).toLocaleString("en-IN", {
        timeZone: partner?.timezone || "Asia/Kolkata",
      }),
      time: Date.parse(r.time),
      value: r[field],
    }));
  const metric = (m: MetricValue) =>
    m.value == null
      ? "Not available"
      : typeof m.value === "object"
        ? "Location recorded"
        : `${m.value} ${m.unit}`;
  return (
    <div className="f-page">
      <div className="f-page-head">
        <div>
          <Link className="f-link" href={`/finance?${query}`}>
            Portfolio →
          </Link>
          <h1>{account.customer || data.label || data.external_asset_id}</h1>
          <p>
            {data.external_asset_id} · Last reading{" "}
            {day(data.analytics.quality.last_reading)}
          </p>
        </div>
        <ExportButton
          path={`/finance/emi/export.csv?partner_id=${partnerId}&asset_id=${account.asset_id}`}
          label="Account CSV"
        />
      </div>
      <div
        className="f-actions"
        role="group"
        aria-label="Vehicle record sections"
      >
        {["Finance", "Usage", "Battery", "Insurance"].map((t) => (
          <button
            key={t}
            className={`f-chip ${tab === t ? "active" : ""}`}
            aria-pressed={tab === t}
            onClick={() => setTab(t)}
          >
            {t}
          </button>
        ))}
      </div>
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
            />
            <Metric label="Due date" value={day(account.due_date)} />
          </div>
          <section className="f-card">
            <h3>EMI schedule</h3>
            <div className="f-table-scroll" tabIndex={0}>
              <table className="f-table">
                <thead>
                  <tr>
                    <th>Due date</th>
                    <th>Scheduled</th>
                    <th>Recorded paid</th>
                    <th>Verification</th>
                  </tr>
                </thead>
                <tbody>
                  {account.payments.map((p) => (
                    <tr key={p.instalment_ref}>
                      <td>{day(p.due_date)}</td>
                      <td>{amount(p.scheduled_amount, account.currency)}</td>
                      <td>{amount(p.confirmed_paid, account.currency)}</td>
                      <td>{p.verification}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Disclosure title="Payment calculation">
              <p>
                Total due balance: {amount(account.balance, account.currency)}
              </p>
              {account.steps.map((s, i) => (
                <p key={i}>{s}</p>
              ))}
            </Disclosure>
          </section>
          {data.earnings.totals.map((t) => (
            <section key={t.currency + t.evidence_level} className="f-card">
              <h3>Recorded payouts · {t.currency}</h3>
              <p className="f-caption">
                {t.evidence_level.replaceAll("_", " ")} · {t.ride_count} rides
              </p>
              <DataChart
                title="Daily recorded payout"
                unit={t.currency}
                bar
                data={data.earnings.daily
                  .filter(
                    (d) =>
                      d.currency === t.currency &&
                      d.evidence_level === t.evidence_level,
                  )
                  .map((d) => ({ label: day(d.date), value: d.payout }))}
              />
            </section>
          ))}
        </>
      )}
      {tab === "Usage" && (
        <>
          <DataChart
            title="Daily observed distance"
            unit="km"
            bar
            data={data.analytics.daily.map((d) => ({
              label: day(d.date),
              value: d.km,
            }))}
          />
          <div className="f-chart-grid">
            <DataChart title="Charge history" unit="%" data={trace("soc")} />
            <DataChart
              title="Measured speed"
              unit="km/h"
              data={trace("speed")}
            />
          </div>
          <Disclosure title="Additional vehicle measurements">
            <div className="f-facts">
              {Object.entries(data.analytics.metrics).map(([key, m]) => (
                <div key={key}>
                  <dt>{m.label}</dt>
                  <dd>{metric(m)}</dd>
                  <small>{m.reason}</small>
                </div>
              ))}
            </div>
          </Disclosure>
        </>
      )}
      {tab === "Battery" && (
        <>
          <div className="f-chart-grid">
            <DataChart
              title="Reported temperature"
              unit="°C"
              data={trace("temp_max")}
            />
            <DataChart title="Pack current" unit="A" data={trace("current")} />
          </div>
          <InputNeeded
            title="Service history"
            reason="No service record is attached to this vehicle."
            action="Add documented inspections and next-service dates through the authorised service workflow."
          />
        </>
      )}
      {tab === "Insurance" && <RecordedInsurance assetId={account.asset_id} />}
    </div>
  );
}
