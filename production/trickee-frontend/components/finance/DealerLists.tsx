"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { RecordedInsuranceQueue } from "./RecordedInsurance";
import { useFinance } from "./FinanceWorkspace";
import {
  useDealer,
  amount,
  day,
  count,
  Status,
  Metric,
  DataChart,
  AccountTable,
  Disclosure,
  ExportButton,
  Pagination,
} from "./dealer";
import { FinanceEarningsView } from "./FinanceEarningsView";
import PartnerPage from "@/components/product/PartnerPage";

export function DealerAccounts() {
  const { query, partnerId } = useFinance();
  const params = useSearchParams();
  const oem = params.get("oem") || undefined;
  const { data, error } = useDealer(undefined, oem);
  const [search, setSearch] = useState(""),
    [status, setStatus] = useState("all"),
    [page, setPage] = useState(1);
  useEffect(() => {
    setStatus(
      new URLSearchParams(window.location.search).get("status") || "all",
    );
  }, [params]);
  useEffect(() => setPage(1), [search, status, oem]);
  if (error)
    return (
      <p role="alert" className="f-error">
        {error}
      </p>
    );
  if (!data)
    return (
      <p role="status" className="f-loading">
        Loading accounts…
      </p>
    );
  const rows = data.accounts.filter(
    (a) =>
      (status === "all" || a.status === status) &&
      `${a.customer || ""} ${a.account_ref || ""} ${a.vehicle_ref} ${a.model || ""}`
        .toLowerCase()
        .includes(search.toLowerCase()),
  );
  return (
    <div className="f-page">
      <div className="f-page-head">
        <div>
          <h1>Accounts</h1>
          <p>{data.total_accounts} financed vehicles</p>
        </div>
        <ExportButton
          path={`/finance/emi/export.csv?partner_id=${partnerId}`}
          label="Repayment CSV"
        />
      </div>
      <div className="f-toolbar">
        <input
          className="f-input f-search"
          aria-label="Search accounts"
          placeholder="Search customer, account or vehicle…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        {[
          ["all", "All"],
          ["overdue", "Overdue"],
          ["due_today", "Due today"],
          ["due_soon", "Upcoming"],
          ["verification", "Needs review"],
          ["no_balance", "Paid"],
        ].map(([key, label]) => (
          <button
            key={key}
            className={`f-chip ${status === key ? "active" : ""}`}
            onClick={() => setStatus(key)}
          >
            {label}{" "}
            {key === "all" ? data.total_accounts : data.counts[key] || 0}
          </button>
        ))}
      </div>
      <section className="f-card">
        <AccountTable accounts={rows.slice((page - 1) * 8, page * 8)} />
        <div className="f-pagination">
          <span>
            {rows.length
              ? `${(page - 1) * 8 + 1}–${Math.min(page * 8, rows.length)}`
              : "0"}{" "}
            of {rows.length} accounts
          </span>
          <div className="f-actions">
            <button
              className="f-button"
              disabled={page === 1}
              onClick={() => setPage((p) => p - 1)}
            >
              Previous
            </button>
            <span>Page {page}</span>
            <button
              className="f-button"
              disabled={page * 8 >= rows.length}
              onClick={() => setPage((p) => p + 1)}
            >
              Next
            </button>
          </div>
        </div>
      </section>
      <section className="f-card">
        <div className="f-section-head">
          <h3>Upcoming due dates</h3>
          <small>
            {new Date(data.month + "T12:00:00").toLocaleDateString("en-IN", {
              month: "long",
              year: "numeric",
            })}
          </small>
        </div>
        <div className="f-route-grid">
          {data.accounts
            .filter((a) => a.status === "due_soon" || a.status === "due_today")
            .slice(0, 3)
            .map((a) => (
              <Link
                className="f-route"
                key={a.asset_id}
                href={`/finance/assets/${a.asset_id}?${query}`}
              >
                <small>{day(a.due_date)}</small>
                <strong>{a.customer || a.vehicle_ref}</strong>
                <span>{amount(a.balance, a.currency)}</span>
              </Link>
            ))}
        </div>
        {!data.accounts.some(
          (a) => a.status === "due_soon" || a.status === "due_today",
        ) && <p className="f-caption">No due dates in the next seven days</p>}
      </section>
    </div>
  );
}

export function DealerEarnings() {
  const [page, setPage] = useState(1),
    [selectedDay, setSelectedDay] = useState(""),
    [accountPage, setAccountPage] = useState(1);
  const { partnerId, partner, start, end, revision, query } = useFinance();
  const { data, error } = useDealer();
  if (error)
    return (
      <p role="alert" className="f-error">
        {error}
      </p>
    );
  if (!data) return <p className="f-loading">Loading earnings…</p>;
  if (!data.demo)
    return (
      <FinanceEarningsView
        partnerId={partnerId}
        timezone={partner?.timezone || "Asia/Kolkata"}
        start={start}
        end={end}
        revision={revision}
      />
    );
  const days = [
    ...new Set(data.accounts.flatMap((a) => a.days.map((d) => d.date))),
  ].sort();
  const values = days.map((date) => {
    const records = data.accounts.flatMap((a) =>
      a.days.filter((d) => d.date === date),
    );
    const payout = records.reduce((s, r) => s + Number(r.payout), 0),
      cost = records.every((r) => r.cost !== null)
        ? records.reduce((s, r) => s + Number(r.cost), 0)
        : null;
    const complete = records.every((r) => r.summary);
    const trips = complete
      ? records.reduce((s, r) => s + r.summary!.trip_count, 0)
      : null;
    const gross = complete
      ? records.reduce((s, r) => s + Number(r.summary!.gross), 0)
      : null;
    const fees = complete
      ? records.reduce((s, r) => s + Number(r.summary!.fees), 0)
      : null;
    return {
      date,
      trips,
      gross,
      fees,
      label: day(date).split(" ").slice(0, 2).join(" "),
      payout,
      cost,
      net: cost === null ? null : payout - cost,
      km: records.reduce((s, r) => s + Number(r.km), 0),
    };
  });
  const payout = values.reduce((s, v) => s + v.payout, 0),
    cost = values.every((v) => v.cost !== null)
      ? values.reduce((s, v) => s + v.cost!, 0)
      : null;
  return (
    <div className="f-page">
      <div className="f-page-head">
        <div>
          <h1>Work earnings</h1>
          <p>
            {new Date(data.month + "T12:00:00").toLocaleDateString("en-IN", {
              month: "long",
              year: "numeric",
            })}{" "}
            · Company records
          </p>
        </div>
        <Link href={`/finance/reports?${query}`} className="f-button">
          Download reports
        </Link>
      </div>
      <div className="f-metrics">
        <Metric
          label="Recorded payouts"
          value={amount(payout, data.currency)}
        />
        <Metric label="Work costs" value={amount(cost, data.currency)} />
        <Metric
          label="Operating net"
          value={amount(cost === null ? null : payout - cost, data.currency)}
        />
        <Metric
          label="Completed trips"
          value={
            values.every((v) => v.trips !== null)
              ? String(values.reduce((s, v) => s + v.trips!, 0))
              : "Not available"
          }
          note={`${count(values.reduce((s, v) => s + v.km, 0))} work km`}
        />
      </div>
      <section className="f-card">
        <div className="f-section-head">
          <h3>Open a day’s calculation</h3>
          <small>Trips, charging and other expenses</small>
        </div>
        <div className="f-table-scroll" tabIndex={0}>
          <table className="f-table">
            <thead>
              <tr>
                <th>Date</th>
                <th>Trips</th>
                <th>Trip charges</th>
                <th>Fees</th>
                <th>Payouts</th>
                <th>Work costs</th>
                <th>Operating earnings</th>
                <th>Breakdown</th>
              </tr>
            </thead>
            <tbody>
              {values
                .slice(-7)
                .reverse()
                .map((v) => (
                  <tr key={v.label}>
                    <td>{v.label}</td>
                    <td>{v.trips ?? "Not available"}</td>
                    <td>{amount(v.gross, data.currency)}</td>
                    <td>{amount(v.fees, data.currency)}</td>
                    <td>{amount(v.payout, data.currency)}</td>
                    <td>{amount(v.cost, data.currency)}</td>
                    <td>{amount(v.net, data.currency)}</td>
                    <td>
                      <button
                        className="f-link"
                        aria-expanded={selectedDay === v.date}
                        onClick={() => {
                          setSelectedDay(selectedDay === v.date ? "" : v.date);
                          setAccountPage(1);
                        }}
                      >
                        View accounts →
                      </button>
                    </td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
        <Disclosure title="Choose another recorded day">
          <label>
            Recorded day
            <select
              className="f-input"
              value={selectedDay}
              onChange={(e) => {
                setSelectedDay(e.target.value);
                setAccountPage(1);
              }}
            >
              <option value="">Choose day</option>
              {days.map((d) => (
                <option key={d} value={d}>
                  {day(d)}
                </option>
              ))}
            </select>
          </label>
        </Disclosure>
        {selectedDay && (
          <div>
            <h3>{day(selectedDay)} · Account breakdown</h3>
            <div className="f-table-scroll" tabIndex={0}>
              <table className="f-table">
                <thead>
                  <tr>
                    <th>Account</th>
                    <th>Trips</th>
                    <th>Payouts</th>
                    <th>Charging purchases</th>
                    <th>Other costs</th>
                    <th>Operating earnings</th>
                    <th>Calculation</th>
                  </tr>
                </thead>
                <tbody>
                  {data.accounts
                    .slice((accountPage - 1) * 8, accountPage * 8)
                    .map((a) => {
                      const d = a.days.find((d) => d.date === selectedDay);
                      return (
                        <tr key={a.asset_id}>
                          <td>
                            {a.customer || a.vehicle_ref}
                            <small>{a.account_ref}</small>
                          </td>
                          <td>{d?.summary?.trip_count ?? "Not available"}</td>
                          <td>{amount(d?.payout, data.currency)}</td>
                          <td>
                            {amount(d?.summary?.charging_cash, data.currency)}
                          </td>
                          <td>
                            {amount(d?.summary?.other_cost, data.currency)}
                          </td>
                          <td>
                            {amount(d?.summary?.operating_net, data.currency)}
                          </td>
                          <td>
                            <Link
                              className="f-link"
                              href={`/finance/assets/${a.asset_id}?${query}&tab=work&day=${selectedDay}`}
                            >
                              Trips & receipts →
                            </Link>
                          </td>
                        </tr>
                      );
                    })}
                </tbody>
              </table>
            </div>
            <Pagination
              page={accountPage}
              total={data.accounts.length}
              onChange={setAccountPage}
            />
          </div>
        )}
      </section>
      <DataChart
        title="Daily payouts and operating net"
        unit={data.currency}
        bar
        data={values}
        keys={[
          { key: "payout", name: "Payouts" },
          { key: "net", name: "Operating net" },
        ]}
      />
      <section className="f-card">
        <div className="f-section-head">
          <h3>Earnings by account</h3>
          <small>{data.accounts.length} accounts</small>
        </div>
        <div className="f-table-scroll" tabIndex={0}>
          <table className="f-table">
            <thead>
              <tr>
                <th>Account</th>
                <th>Work km</th>
                <th>Payouts</th>
                <th>Work costs</th>
                <th>Operating net</th>
                <th>Details</th>
              </tr>
            </thead>
            <tbody>
              {data.accounts.slice((page - 1) * 8, page * 8).map((a) => (
                <tr key={a.asset_id}>
                  <td>
                    <strong>{a.customer}</strong>
                    <small>{a.account_ref}</small>
                  </td>
                  <td>{count(a.work?.distance_km)}</td>
                  <td>{amount(a.work?.payout, data.currency)}</td>
                  <td>{amount(a.work?.costs, data.currency)}</td>
                  <td>{amount(a.work?.net, data.currency)}</td>
                  <td>
                    <Link
                      className="f-link"
                      href={`/finance/assets/${a.asset_id}?${query}&tab=work`}
                    >
                      Daily breakdown →
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <Pagination
          page={page}
          total={data.accounts.length}
          onChange={setPage}
        />
        <Disclosure title="Operating net calculation">
          <p>
            Recorded payouts minus work costs. Loan payments, household
            commitments and savings are not subtracted from operating net.
          </p>
        </Disclosure>
      </section>
    </div>
  );
}

export function DealerShared() {
  const [page, setPage] = useState(1);
  const { query } = useFinance();
  const { data, error } = useDealer();
  if (error)
    return (
      <p role="alert" className="f-error">
        {error}
      </p>
    );
  if (!data) return <p className="f-loading">Loading shared plans…</p>;
  const shared = data.accounts.filter((a) => a.work?.sharing === "active");
  return (
    <div className="f-page">
      <div className="f-page-head">
        <div>
          <h1>Shared plans</h1>
          <p>Driver-permitted plan and programme summaries</p>
        </div>
      </div>
      {data.demo ? (
        <>
          <div className="f-metrics">
            <Metric label="Shared summaries" value={String(shared.length)} />
            <Metric
              label="Covered"
              value={String(
                shared.filter((a) => a.work?.funding === "covered").length,
              )}
            />
            <Metric
              label="Tight"
              value={String(
                shared.filter((a) => a.work?.funding === "tight").length,
              )}
            />
            <Metric
              label="Needs attention"
              value={String(
                shared.filter((a) => a.work?.funding === "shortfall").length,
              )}
            />
          </div>
          <section className="f-card">
            <div className="f-section-head">
              <h3>EMI coverage</h3>
              <small>Demonstration plan summaries</small>
            </div>
            <div className="f-table-scroll" tabIndex={0}>
              <table className="f-table">
                <thead>
                  <tr>
                    <th>Account</th>
                    <th>Coverage</th>
                    <th>Next due date</th>
                    <th>Programme</th>
                    <th>Details</th>
                  </tr>
                </thead>
                <tbody>
                  {data.accounts.slice((page - 1) * 8, page * 8).map((a) => (
                    <tr key={a.asset_id}>
                      <td>
                        <strong>{a.customer}</strong>
                        <small>{a.account_ref}</small>
                      </td>
                      <td>
                        {a.work?.sharing === "active" ? (
                          <Status value={a.work.funding} />
                        ) : (
                          <Status value="Not shared" />
                        )}
                      </td>
                      <td>{day(a.due_date)}</td>
                      <td>
                        {a.work?.sharing === "active"
                          ? a.work.rewards.status
                          : "Not shared"}
                      </td>
                      <td>
                        <Link
                          className="f-link"
                          href={`/finance/assets/${a.asset_id}?${query}`}
                        >
                          Open account →
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination
              page={page}
              total={data.accounts.length}
              onChange={setPage}
            />
          </section>
          <Disclosure title="What is shared?">
            <p>
              EMI coverage and programme eligibility summaries. Personal
              household budgets and reward wallet balances remain private.
            </p>
          </Disclosure>
        </>
      ) : (
        <section className="f-card">
          <h3>Open a shared summary</h3>
          <Disclosure title="Use a sharing reference">
            <PartnerPage />
          </Disclosure>
        </section>
      )}
    </div>
  );
}

export function DealerInsurance() {
  const [page, setPage] = useState(1);
  const { query } = useFinance();
  const { data, error } = useDealer();
  if (error)
    return (
      <p role="alert" className="f-error">
        {error}
      </p>
    );
  if (!data) return <p className="f-loading">Loading insurance reviews…</p>;
  const rows = data.accounts.filter((a) => a.work?.insurance);
  return (
    <div className="f-page">
      <div className="f-page-head">
        <div>
          <h1>Insurance & programmes</h1>
          <p>Premium reviews and programme eligibility</p>
        </div>
      </div>
      <div className="f-metrics">
        <Metric
          label="Accounts with programme records"
          value={String(rows.length)}
        />
        <Metric
          label="Premium reviews"
          value={String(
            rows.filter(
              (a) =>
                a.work!.insurance.illustrative_premium !==
                a.work!.insurance.current_premium,
            ).length,
          )}
        />
        <Metric
          label="Reward eligibility"
          value={String(
            rows.filter((a) => a.work!.rewards.status === "Eligible").length,
          )}
        />
        <Metric
          label="Service due"
          value={String(
            rows.filter((a) => a.work!.maintenance.status === "Service due")
              .length,
          )}
        />
      </div>
      {!data.demo ? (
        <RecordedInsuranceQueue />
      ) : (
        <section className="f-card">
          <div className="f-section-head">
            <h3>Review queue</h3>
            <small>Insurer decisions are recorded separately</small>
          </div>
          <div className="f-table-scroll" tabIndex={0}>
            <table className="f-table">
              <thead>
                <tr>
                  <th>Account</th>
                  <th>Recorded premium</th>
                  <th>Illustrative premium</th>
                  <th>Reward eligibility</th>
                  <th>Service</th>
                  <th>Review</th>
                </tr>
              </thead>
              <tbody>
                {rows.slice((page - 1) * 8, page * 8).map((a) => (
                  <tr key={a.asset_id}>
                    <td>
                      <strong>{a.customer || a.vehicle_ref}</strong>
                      <small>{a.account_ref}</small>
                    </td>
                    <td>
                      {amount(a.work!.insurance.current_premium, data.currency)}
                    </td>
                    <td>
                      {amount(
                        a.work!.insurance.illustrative_premium,
                        data.currency,
                      )}
                    </td>
                    <td>
                      <Status value={a.work!.rewards.status} />
                    </td>
                    <td>{a.work!.maintenance.status}</td>
                    <td>
                      <Link
                        className="f-link"
                        href={`/finance/assets/${a.asset_id}?${query}&tab=insurance`}
                      >
                        Open review →
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={page} total={rows.length} onChange={setPage} />
          {!rows.length && (
            <p className="f-empty">No programme records on file</p>
          )}
        </section>
      )}
    </div>
  );
}
