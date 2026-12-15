"use client";
import {archetypeLabel} from '@/lib/archetype-label';

import { useEffect, useId, useRef, useState } from "react";
import { fetcher } from "@/lib/api";
import { downloadEstimateCsv } from "@/lib/finance-estimate-csv";
import type { DrivingScore, InsuranceCalculation, InsuranceTerms, VehicleInsuranceEstimate } from "@/types/finance-insurance";
import { useFinance } from "./FinanceWorkspace";
import { InsuranceRenewalOutlook } from "./FinanceOutlook";
import { amount, day, DataChart, Disclosure, Metric, type Account } from "./dealer";

export function DrivingScoreCard({ score }: { score?: DrivingScore | null }) {
  const details = useRef<HTMLDetailsElement>(null);
  return <section className="f-card">
    <div className="f-section-head"><h3>Driving score</h3><strong>{score?.value == null ? "Not scored yet" : `${score.value} / 100`}</strong></div>
    {score?.value != null && <><p className="f-caption">{archetypeLabel(score.style)} · {score.provenance === "declared_scenario" ? "Estimated driving profile; provider observations are separate" : "Qualified driving trips"}</p><button type="button" className="w-full cursor-pointer" aria-label="Toggle driving score details" onClick={() => { if (details.current) details.current.open = !details.current.open; }}><progress className="f-driving-progress" max={100} value={score.value} aria-label={`Driving score ${score.value} out of 100`} /></button></>}
    <Disclosure detailsRef={details} title="How is the driving score calculated?">
      <p>{score?.reason || "Qualified braking, acceleration and moving exposure are needed. Vehicle energy-use labels do not establish a driving score."}</p>
      {score && <>
        <p>{score.eligible_trips} qualifying trips · {(score.moving_seconds / 60).toFixed(1)} moving minutes · {score.braking_events} braking events · {score.acceleration_events} acceleration events.</p>
        <p>{score.method}</p>
        {score.components.length > 0 && <div className="f-table-scroll" tabIndex={0}><table className="f-table"><thead><tr><th>Behaviour</th><th>Events / hour</th><th>Weight</th><th>Maximum deduction</th><th>Deduction</th></tr></thead><tbody>{score.components.map((c) => <tr key={c.label}><th scope="row">{c.label}</th><td>{c.per_hour}</td><td>{c.weight}</td><td>{c.cap}</td><td>{c.penalty}</td></tr>)}</tbody></table></div>}
        <p>80–100 Smooth · 60–79.9 Normal · Below 60 Harsh. {score.limitations}</p>
        <p>Keep a safe following distance and use gradual acceleration when conditions allow. Emergency braking can be necessary; always put safety first.</p>
      </>}
    </Disclosure>
  </section>;
}

const fields: { key: Exclude<keyof InsuranceTerms, "effective_on">; label: string; max: number }[] = [
  { key: "insured_value", label: "Insured vehicle value · ₹", max: 10000000 },
  { key: "own_damage_rate", label: "Own-damage rate · % / year", max: 20 },
  { key: "no_claim_discount", label: "No-claim discount · %", max: 50 },
  { key: "third_party", label: "Third-party allowance · ₹ / year", max: 10000000 },
  { key: "personal_accident", label: "Personal-accident allowance · ₹ / year", max: 10000000 },
  { key: "add_ons", label: "Add-on allowance · ₹ / year", max: 10000000 },
  { key: "tax_rate", label: "Assumed tax · %", max: 30 },
];

function exportQuote(result: InsuranceCalculation, seed: VehicleInsuranceEstimate, vehicle: string, edited: boolean) {
  downloadEstimateCsv([
    ["Vehicle", vehicle], ["Evidence", "Assumed driving and policy inputs; provider history is separate; insurer approval needs verification"],
    ["Terms basis", edited ? "Unsaved what-if" : "Seeded assumptions"], ["Frequency", "Annual"], ["Currency", "INR"],
    ["Assumed model", seed.assumed_model], ["Assumed purchase city", seed.city],
    ["Driving score", result.driving_score.value ?? "Not scored"], ["Style", archetypeLabel(result.driving_score.style)], ["Source style label", result.driving_score.style],
    ["Score provenance", result.driving_score.provenance], ["Score method", result.driving_score.method],
    ["Score evidence", result.driving_score.reason], ["Moving seconds", result.driving_score.moving_seconds],
    ["Qualifying trips", result.qualifying_trips], ["Distinct days", result.distinct_days],
    ...result.driving_score.components.map((c) => [c.label, `${c.events} events; ${c.per_hour}/hour; weight ${c.weight}; penalty ${c.penalty}`]),
    ...Object.entries(result.terms), ["Base own damage", result.base_own_damage],
    ["No-claim reduction", result.no_claim_reduction], ["Driving discount percent", result.score_discount_pct],
    ["Driving reduction", result.driving_reduction], ["Own damage after discounts", result.own_damage_after_driving],
    ["Subtotal", result.subtotal], ["Tax", result.tax], ["Annual premium estimate", result.annual_premium],
    ["Annual premium without driving discount", result.baseline_annual], ["Annual saving estimate", result.annual_saving],
    ["Monthly budgeting equivalent", result.monthly_equivalent], ["Assumed renewal", result.renewal_on],
    ["Programme", result.programme.status], ["Discount reason", result.reason], ["Rule version", result.rule_version],
    ["Minimum qualifying trips", result.programme.minimum_trips], ["Minimum days", result.programme.minimum_days],
    ["Minimum moving seconds", result.programme.minimum_moving_seconds], ["Assumptions", result.assumptions],
    ["Cost treatment", result.cost_scope], ["Insurance reference", result.reference_url],
    ["Reference limitation", result.reference_note], ["Price reference", seed.price_reference_url],
    ["Price limitation", seed.price_reference_note], ["Reference checked", result.reference_checked_on],
  ], "trickee-insurance-estimate.csv");
}

export function InsuranceEstimate({ account }: { account: Account }) {
  const seed = account.insurance_estimate;
  return seed ? <Estimate key={`${account.asset_id}:${seed.rule_version}`} account={account} seed={seed} /> : null;
}

function Estimate({ account, seed }: { account: Account; seed: VehicleInsuranceEstimate }) {
  const { partnerId } = useFinance();
  const id = useId();
  const [terms, setTerms] = useState(seed.terms);
  const [result, setResult] = useState<InsuranceCalculation>(seed);
  const [dirty, setDirty] = useState(false), [edited, setEdited] = useState(false);
  const [error, setError] = useState(""), [busy, setBusy] = useState(false);
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);
  return <div className="f-page">
    <div className="f-metrics">
      <Metric label="Base annual estimate" value={amount(seed.baseline_annual, "INR")} />
      <Metric label="After driving discount" value={amount(seed.annual_premium, "INR")} note="Illustrative annual premium" />
      <Metric label="Estimated annual saving" value={amount(seed.annual_saving, "INR")} note={`${seed.score_discount_pct}% off own damage only`} />
      <Metric label="Assumed renewal" value={day(seed.renewal_on)} />
    </div>
    <div className="f-detail-grid">
      <DrivingScoreCard score={seed.driving_score} />
      <section className="f-card"><h3>Programme review</h3><strong>{seed.programme.status}</strong><p className="f-caption">{seed.qualifying_trips} / {seed.programme.minimum_trips} trips · {seed.distinct_days} / {seed.programme.minimum_days} driving days · {(seed.driving_score.moving_seconds / 3600).toFixed(1)} / 1 moving hours</p>
        <Disclosure title="Score tiers & programme conditions"><p>10% own-damage discount for scores 80–100; 5% for 60–79.9; 0% below 60. At least 10 qualifying trips, 3 days and one hour of qualified driving are required.</p><p>{seed.reason}</p><p>{seed.programme.benefit}. No surcharge is applied to a lower score.</p></Disclosure>
        {!!account.work?.rewards.events.length && <Disclosure title="Programme history">{account.work.rewards.events.map((e) => <p key={e.reference}>{day(e.date)} · {e.action} · {e.reference}</p>)}</Disclosure>}
      </section>
    </div>
    <InsuranceRenewalOutlook account={account} />
    <section className="f-card">
      <div className="f-section-head"><div><h3>Annual insurance estimate</h3><small>{seed.assumed_model} · {seed.city}</small></div><strong>{amount(seed.annual_premium, "INR")} / year</strong></div>
      <p className="f-caption">Vehicle-based assumptions · Insurer approval required</p>
      <Disclosure title="View premium calculation & adjust assumptions">
        <form onSubmit={async (event) => {
          event.preventDefault();if (busy) return;
          const controller = new AbortController();request.current = controller;setBusy(true);setError("");
          try {
            const response = await fetcher<InsuranceCalculation>(`/finance/dealer/insurance-estimate?${new URLSearchParams({ partner_id: partnerId, asset_id: account.asset_id })}`, { method: "POST", body: JSON.stringify(terms), cacheTtlMs: 0, signal: controller.signal });
            if (controller.signal.aborted) return;
            if (!response.success) throw new Error(response.error || "Check the policy assumptions and try again.");
            setResult(response.data);setDirty(false);setEdited(true);
          } catch (e) { if (!controller.signal.aborted) setError(e instanceof Error ? e.message : "Unable to calculate this estimate."); }
          finally { if (!controller.signal.aborted) setBusy(false); }
        }}>
          <fieldset className="f-loan-fields" disabled={busy}><legend>Annual policy assumptions · INR</legend>
            {fields.map((f) => <label key={f.key} htmlFor={`${id}-${f.key}`}>{f.label}<input id={`${id}-${f.key}`} className="f-input" type="number" inputMode="decimal" required min={f.key === "insured_value" ? "0.01" : "0"} max={f.max} step="0.01" value={terms[f.key]} onChange={(e) => { setTerms((t) => ({ ...t, [f.key]: e.target.value }));setDirty(true);setError(""); }} /></label>)}
            <label htmlFor={`${id}-effective`}>Assumed policy start<input id={`${id}-effective`} className="f-input" type="date" min="2000-01-01" max="2099-12-31" required value={terms.effective_on} onChange={(e) => { setTerms((t) => ({ ...t, effective_on: e.target.value }));setDirty(true); }} /></label>
            <div className="f-actions"><button className="f-button primary" type="submit">{busy ? "Calculating…" : "Calculate estimate"}</button><button className="f-button" type="button" onClick={() => { setTerms(seed.terms);setResult(seed);setDirty(false);setEdited(false);setError(""); }}>Reset</button></div>
          </fieldset>
        </form>
        <p className="f-caption">The driving score comes from the account evidence. Previewing these terms does not update a policy, account balance or reward.</p>
        {error && <p className="f-error" role="alert">{error}</p>}
        {dirty ? <p role="status">Calculate to update the breakdown.</p> : <>
          <p className="f-caption" role="status">{edited ? "Your what-if estimate · not saved to account" : "Assumed annual policy and driving inputs"}</p>
          <ol className="f-loan-steps">
            <li>Own damage = insured value {amount(result.terms.insured_value, "INR")} × {result.terms.own_damage_rate}% = <strong>{amount(result.base_own_damage, "INR")}</strong>.</li>
            <li>No-claim reduction = {result.terms.no_claim_discount}% of base own damage = {amount(result.no_claim_reduction, "INR")}. Remaining own damage = {amount(result.own_damage_after_ncb, "INR")}.</li>
            <li>Driving score {result.driving_score.value ?? "not scored"} / 100 → {result.score_discount_pct}% reduction on remaining own damage = <strong>{amount(result.driving_reduction, "INR")}</strong>. {result.reason}</li>
            <li>Subtotal = own damage {amount(result.own_damage_after_driving, "INR")} + third party {amount(result.terms.third_party, "INR")} + personal accident {amount(result.terms.personal_accident, "INR")} + add-ons {amount(result.terms.add_ons, "INR")} = {amount(result.subtotal, "INR")}.</li>
            <li>Assumed tax = {result.terms.tax_rate}% × subtotal = {amount(result.tax, "INR")}. Annual estimate = <strong>{amount(result.annual_premium, "INR")}</strong>; estimated annual saving {amount(result.annual_saving, "INR")}.</li>
          </ol>
          <DataChart title="Annual premium comparison" unit="INR" bar data={[{ label: "Without driving discount", value: Number(result.baseline_annual) }, { label: "With driving discount", value: Number(result.annual_premium) }]} />
          <p>{amount(result.monthly_equivalent, "INR")} / month is a budgeting equivalent of the annual estimate, not an insurer instalment. Assumed renewal {day(result.renewal_on)}.</p>
          <p>{result.cost_scope}</p>
          {account.loan_estimate && <p>Vehicle financing currently includes {amount(account.loan_estimate.terms.insurance, "INR")} as a purchase-time insurance allowance. This preview does not replace that financing assumption.</p>}
          <button className="f-button" onClick={() => exportQuote(result, seed, account.vehicle_ref, edited)}>Download insurance CSV</button>
        </>}
        <Disclosure title="Price reference, policy assumptions & limits"><p>{seed.assumptions}</p><p>{seed.reference_note}</p><p><a className="f-link" href={seed.reference_url} target="_blank" rel="noopener noreferrer">Insurance reference ↗</a> · Checked {day(seed.reference_checked_on)}</p><p>{seed.price_reference_note}</p><a className="f-link" href={seed.price_reference_url} target="_blank" rel="noopener noreferrer">Vehicle price reference ↗</a><p>Rule {seed.rule_version} · Score {seed.driving_score.version}</p></Disclosure>
      </Disclosure>
    </section>
  </div>;
}
