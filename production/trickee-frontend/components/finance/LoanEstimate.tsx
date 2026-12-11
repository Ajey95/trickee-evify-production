"use client";

import { useEffect, useId, useRef, useState } from "react";
import { fetcher } from "@/lib/api";
import { downloadEstimateCsv } from "@/lib/finance-estimate-csv";
import type { LoanCalculation, LoanTerms, VehicleLoanEstimate } from "@/types/finance-loan";
import { useFinance } from "./FinanceWorkspace";
import { amount, day, DataChart, Disclosure, Metric, type Account } from "./dealer";

const money = (value: string) => new Intl.NumberFormat("en-IN", {
  style: "currency", currency: "INR", minimumFractionDigits: 2,
}).format(Number(value));

const fields: { key: Exclude<keyof LoanTerms, "months">; label: string; max: number }[] = [
  { key: "ex_showroom", label: "Vehicle base price · ₹", max: 10000000 },
  { key: "insurance", label: "Insurance allowance · ₹", max: 10000000 },
  { key: "registration_other", label: "Registration & other allowance · ₹", max: 10000000 },
  { key: "accessories", label: "Accessories / body allowance · ₹", max: 10000000 },
  { key: "down_payment", label: "Down payment · ₹", max: 10000000 },
  { key: "financed_fees", label: "Fees added to loan · ₹", max: 10000000 },
  { key: "upfront_fees", label: "Fees paid upfront · ₹", max: 10000000 },
  { key: "annual_rate", label: "Annual interest · % reducing", max: 60 },
];

function download(result: LoanCalculation, seed: VehicleLoanEstimate, vehicle: string, edited: boolean) {
  const rows: (string | number)[][] = [
    ["Vehicle", vehicle], ["Evidence", "Illustrative estimate; not a lender agreement"],
    ["Terms basis", edited ? "User-adjusted what-if; not saved to account" : "Seeded vehicle assumptions"],
    ["Currency", "INR"], ["Assumed model", seed.assumed_model], ["Assumed purchase city", seed.city],
    ["Assumptions date", seed.assumed_on], ["Price reference", seed.source_url],
    ["Reference checked", seed.source_checked_on], ["Reference limitations", seed.source_note],
    ["Default assumptions", seed.assumptions], ["Identity conflicts", seed.identity_conflicts.join(", ")],
    ...Object.entries(result.terms), ["Interest method", "Annual nominal rate, monthly reducing balance"],
    ["Formula", result.formula], ["Formula source", result.formula_source],
    ["On-road estimate", result.on_road], ["Principal", result.principal], ["Monthly EMI", result.emi],
    ["Total interest", result.total_interest], ["Loan repayments", result.total_repaid],
    ["Upfront payment", result.upfront], ["Total outlay", result.total_outlay], [],
    ["Month", "Opening principal", "Payment", "Principal repaid", "Interest", "Closing principal"],
    ...result.schedule.map((r) => [r.month, r.opening, r.payment, r.principal, r.interest, r.closing]),
  ];
  downloadEstimateCsv(rows, "trickee-emi-estimate.csv");
}

export function LoanEstimate({ account }: { account: Account }) {
  const seed = account.loan_estimate;
  return seed ? <Estimate key={`${account.asset_id}:${seed.version}`} account={account} seed={seed} /> : null;
}

function Estimate({ account, seed }: { account: Account; seed: VehicleLoanEstimate }) {
  const { partnerId } = useFinance();
  const id = useId();
  const [terms, setTerms] = useState(seed.terms);
  const [months, setMonths] = useState(String(seed.terms.months));
  const [result, setResult] = useState<LoanCalculation>(seed);
  const [dirty, setDirty] = useState(false);
  const [edited, setEdited] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);
  const change = (key: keyof LoanTerms, value: string) => {
    setTerms((t) => ({ ...t, [key]: value }));setDirty(true);setError("");
  };
  return (
    <section className="f-card" aria-label="Vehicle EMI estimate">
      <div className="f-section-head">
        <div><h3>Vehicle EMI estimate</h3><small className="f-source">{seed.assumed_model} · {seed.city} assumed purchase city</small></div>
        <strong>{amount(seed.emi, "INR")} / month</strong>
      </div>
      <p className="f-caption">{seed.terms.annual_rate}% annual reducing balance · {seed.terms.months} months · Assumed prices</p>
      <Disclosure title="View calculation & adjust assumptions">
        <p className="f-alert-note">Purchase estimate only. Actual lender terms take precedence. Adjustments below do not change account dues or alerts.</p>
        {seed.identity_conflicts.length > 0 && <p className="f-caption">Vehicle records disagree on {seed.identity_conflicts.join(", ").replaceAll("_", " ")}. {seed.candidate_model} is the assumed match; confirm against the invoice.</p>}
        <form onSubmit={async (event) => {
          event.preventDefault();
          if (busy) return;
          const controller = new AbortController();request.current = controller;
          setBusy(true);setError("");
          try {
            const response = await fetcher<LoanCalculation>(`/finance/dealer/loan-estimate?${new URLSearchParams({ partner_id: partnerId, asset_id: account.asset_id })}`, {
              method: "POST", body: JSON.stringify({ ...terms, months: Number(months) }), cacheTtlMs: 0, signal: controller.signal,
            });
            if (controller.signal.aborted) return;
            if (!response.success) throw new Error(response.error || "Check the amounts and try again.");
            setResult(response.data);setDirty(false);setEdited(true);
          } catch (e) {
            if (!controller.signal.aborted) setError(e instanceof Error ? e.message : "Unable to calculate this estimate.");
          } finally { if (!controller.signal.aborted) setBusy(false); }
        }}>
          <fieldset disabled={busy} className="f-loan-fields">
            <legend>Loan assumptions · INR</legend>
            {fields.map((field) => <label key={field.key} htmlFor={`${id}-${field.key}`}>
              {field.label}
              <input id={`${id}-${field.key}`} className="f-input" type="number" inputMode="decimal" required min="0" max={field.max} step="0.01" value={terms[field.key]} onChange={(e) => change(field.key, e.target.value)} />
            </label>)}
            <label htmlFor={`${id}-months`}>Tenure · months
              <input id={`${id}-months`} className="f-input" type="number" required min="1" max="84" step="1" value={months} onChange={(e) => { setMonths(e.target.value);setDirty(true);setError(""); }} />
            </label>
            <div className="f-actions"><button className="f-button primary" type="submit">{busy ? "Calculating…" : "Calculate estimate"}</button><button className="f-button" type="button" onClick={() => {
              setTerms(seed.terms);setMonths(String(seed.terms.months));setResult(seed);setDirty(false);setEdited(false);setError("");
            }}>Reset</button></div>
          </fieldset>
        </form>
        {error && <p className="f-error" role="alert">{error}</p>}
        {dirty ? <p className="f-caption" role="status">Calculate to update the breakdown for these amounts.</p> : <>
          <p className="f-caption" role="status">{edited ? "Your what-if estimate · not saved to account" : "Seeded purchase estimate"}</p>
          <div className="f-metrics">
            <Metric label="Estimated monthly EMI" value={money(result.emi)} />
            <Metric label="Loan principal" value={money(result.principal)} />
            <Metric label="Total loan interest" value={money(result.total_interest)} />
            <Metric label="Upfront payment" value={money(result.upfront)} />
          </div>
          <ol className="f-loan-steps">
            <li>On-road estimate = base {money(result.terms.ex_showroom)} + insurance {money(result.terms.insurance)} + registration / other {money(result.terms.registration_other)} + accessories {money(result.terms.accessories)} = <strong>{money(result.on_road)}</strong>.</li>
            <li>Loan principal = {money(result.on_road)} − down payment {money(result.terms.down_payment)} + financed fees {money(result.terms.financed_fees)} = <strong>{money(result.principal)}</strong>.</li>
            <li>Monthly rate = {result.terms.annual_rate}% ÷ 12 = {Number(result.monthly_rate_percent).toFixed(6)}%. Tenure = {result.terms.months} monthly payments.</li>
            <li>{result.formula}. P = {money(result.principal)}, r = {Number(result.monthly_rate_percent) / 100}, n = {result.terms.months}. EMI = <strong>{money(result.emi)}</strong>.</li>
            <li>Loan repayments {money(result.total_repaid)} − principal {money(result.principal)} = <strong>{money(result.total_interest)} interest</strong>. Upfront = down payment + upfront fees {money(result.terms.upfront_fees)}. Overall outlay = repayments + upfront = <strong>{money(result.total_outlay)}</strong>.</li>
          </ol>
          <p className="f-caption">Interest is charged on the opening principal each month. Amounts round to paise; the final payment clears the balance. This is a nominal interest rate, not a fee-inclusive APR.</p>
          <DataChart title="Principal remaining" unit="INR" data={[{ label: "Start", value: Number(result.principal) }, ...result.schedule.map((r) => ({ label: `Month ${r.month}`, value: Number(r.closing) }))]} />
          <button className="f-button" onClick={() => download(result, seed, account.vehicle_ref, edited)}>Download estimate CSV</button>
          <Disclosure title="Monthly principal & interest breakdown">
            <div className="f-table-scroll" tabIndex={0} role="region" aria-label="Illustrative amortisation schedule">
              <table className="f-table"><thead><tr><th>Month</th><th>Payment</th><th>Principal</th><th>Interest</th><th>Balance</th></tr></thead>
                <tbody>{result.schedule.map((r) => <tr key={r.month}><td>{r.month}</td><td>{money(r.payment)}</td><td>{money(r.principal)}</td><td>{money(r.interest)}</td><td>{money(r.closing)}</td></tr>)}</tbody>
              </table>
            </div>
          </Disclosure>
        </>}
        <Disclosure title="Price reference & assumptions">
          <p>{seed.source_note}</p>
          <p><a className="f-link" href={seed.source_url} target="_blank" rel="noopener noreferrer">View price reference ↗</a> · Checked {day(seed.source_checked_on)}</p>
          <p>{seed.city_basis} · Assumptions dated {day(seed.assumed_on)}</p>
          <p>{seed.assumptions}</p>
          <a className="f-link" href={seed.formula_source} target="_blank" rel="noopener noreferrer">EMI calculation reference ↗</a>
        </Disclosure>
      </Disclosure>
    </section>
  );
}
