"use client";

import { useEffect, useId, useRef, useState } from "react";
import { fetcher } from "@/lib/api";
import { downloadEstimateCsv } from "@/lib/finance-estimate-csv";
import { useFinanceRead } from "@/hooks/useFinanceRead";
import type { EmiOutlook, EmiForecastTerms, RenewalOutlook as RenewalResult, RenewalTerms, WorkCalendar } from "@/types/finance-outlook";
import { useFinance } from "./FinanceWorkspace";
import { amount, count, day, DataChart, Disclosure, Metric, Status, type Account } from "./dealer";

function usePreview<T>() {
  const [preview, setPreview] = useState<T | null>(null);
  const [busy, setBusy] = useState(false), [error, setError] = useState("");
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);
  async function calculate(path: string, terms: unknown) {
    request.current?.abort();const controller = new AbortController();request.current = controller;
    setBusy(true);setError("");
    try {
      const response = await fetcher<T>(path, { method: "POST", body: JSON.stringify(terms), cacheTtlMs: 0, signal: controller.signal });
      if (controller.signal.aborted) return false;
      if (!response.success) throw new Error(response.error || "Check the assumptions and try again.");
      setPreview(response.data);return true;
    } catch (e) { if (!controller.signal.aborted) setError(e instanceof Error ? e.message : "Unable to calculate this outlook.");return false; }
    finally { if (!controller.signal.aborted) setBusy(false); }
  }
  return { preview, busy, error, calculate };
}

function CalendarFields({ value, onChange, min }: { value: WorkCalendar; onChange: (value: WorkCalendar) => void; min: string }) {
  const [off, setOff] = useState("");
  const id = useId();
  return <>
    <fieldset className="f-outlook-week"><legend>Planned working days</legend>{["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((label, index) => <label key={label}><input type="checkbox" checked={value.work_weekdays.includes(index)} onChange={(e) => onChange({ ...value, work_weekdays: e.target.checked ? [...value.work_weekdays, index] : value.work_weekdays.filter((v) => v !== index) })} />{label}</label>)}</fieldset>
    <div className="f-outlook-off"><label htmlFor={id}>Additional day off / service date</label><div className="f-actions"><input id={id} className="f-input" type="date" min={min} value={off} onChange={(e) => setOff(e.target.value)} /><button className="f-button" type="button" disabled={!off || value.days_off.includes(off) || value.days_off.length >= 62} onClick={() => { onChange({ ...value, days_off: [...value.days_off, off].sort() });setOff(""); }}>Add day off</button></div><div className="f-actions">{value.days_off.map((d) => <button key={d} className="f-chip" type="button" aria-label={`Remove day off ${day(d)}`} onClick={() => onChange({ ...value, days_off: value.days_off.filter((v) => v !== d) })}>{day(d)} ×</button>)}</div></div>
  </>;
}

function emiCsv(result: EmiOutlook, account: Account) {
  downloadEstimateCsv([
    ["EMI funding outlook", "Synthetic work & savings example; not payment probability"],
    ["Account", account.account_ref || account.vehicle_ref], ["Calculated as of", result.as_of],
    ["Payment source", result.source_ref || "Not supplied"], ["Payment statement as of", result.source_as_of || "Not supplied"],
    ["Provenance", result.provenance], ["Work data source", result.baseline_source || "Synthetic demo workdays; independent of provider vehicle history"], ["Verified repayment capacity", "No"], ["Model version", result.version], ["Currency", result.currency], ["State", result.state],
    ["Due date", result.due_date || "Not recorded"], ["Target balance", result.target_amount ?? "Unknown"],
    ...Object.entries(result.assumptions).map(([key, value]) => [key, Array.isArray(value) ? value.join("; ") : String(value ?? "Unknown")]),
    ["Earlier unpaid instalments reserved", result.earlier_instalments ?? "Unknown"],
    ["Planned workdays", result.planned_workdays ?? "Unknown"], ["Days settling before due date", result.settling_workdays ?? "Unknown"],
    ["Projected base allocation", result.projected_allocation ?? "Unknown"], ["Funding position low", result.funds_low ?? "Unknown"],
    ["Funding position base", result.funds_base ?? "Unknown"], ["Funding position high", result.funds_high ?? "Unknown"],
    ["Projected gap", result.gap ?? "Unknown"], ["Suggestion", result.suggestion], ["Evidence limitations", result.reasons.join("; ")],
    ["Method", result.method], ["Limits", result.limitations],
    ["Earlier instalment", "Due date", "Reserved balance", "Payment verification"],
    ...(result.prior_payments || []).map((p) => [p.ref, p.due_date, p.reserved_amount, p.verification]),
    ["Work date", "Payout after fees", "Charging purchased", "Other work costs", "Cash contribution", "Estimated trips", "Aligned km", "Dataset km", "Gap estimate km", "Distance basis"],
    ...(result.baseline || []).map((r) => [r.date, r.payout, r.charging, r.other, r.net, r.trips, r.km, r.alignment?.observed_available ? r.alignment.observed_km : "Needs verification", r.alignment?.estimated_km ?? "Unspecified", r.alignment?.estimate_basis ?? "Legacy demo assumption"]),
    ["Projected date", "Low funding position", "Base funding position", "High funding position", "Target", "Cumulative base allocation"],
    ...result.rows.map((r) => [r.date, r.low ?? "Unknown", r.base ?? "Unknown", r.high ?? "Unknown", r.target, r.contribution]),
  ], `trickee-emi-outlook-${account.account_ref || "account"}.csv`);
}

export function EmiFundingOutlook({ account }: { account: Account }) {
  const { partnerId, asOf } = useFinance();
  const seed = account.emi_outlook;
  if (!seed) return null;
  return <section className="f-card f-outlook">
    <div className="f-section-head"><div><h3>Upcoming EMI outlook</h3><small>Due {day(seed.due_date)} · Synthetic work & savings example</small></div><Status value={seed.state} provenance={seed.provenance} /></div>
    <div className="f-metrics">
      <Metric label="EMI target" value={amount(seed.target_amount)} />
      <Metric label="Base funding position" value={amount(seed.funds_base)} note="After earlier obligations" />
      <Metric label="Lower – higher scenario" value={seed.funds_low == null ? "More data needed" : `${amount(seed.funds_low)} – ${amount(seed.funds_high)}`} />
      <Metric label="Projected funding gap" value={amount(seed.gap)} tone={seed.state === "projected_gap" ? "danger" : ""} />
    </div>
    <p className="f-caption">{account.alignment ? "Dataset-anchored work with explicit gap, fare and savings estimates." : "Synthetic earnings and savings; independent of dataset kilometres."} {seed.state === "needs_data" ? seed.reasons[0] : seed.suggestion}</p>
    <Disclosure title="View EMI forecast, calculations & adjust plan"><EmiEditor key={`${partnerId}:${account.asset_id}:${asOf}`} account={account} seed={seed} /></Disclosure>
  </section>;
}

function EmiEditor({ account, seed }: { account: Account; seed: EmiOutlook }) {
  const { partnerId, revision, asOf } = useFinance();
  const path = `/finance/dealer/emi-outlook?${new URLSearchParams({ partner_id: partnerId, asset_id: account.asset_id })}`;
  const { data, error: readError } = useFinanceRead<EmiOutlook>(path, revision, asOf);
  const { preview, busy, error, calculate } = usePreview<EmiOutlook>();
  const [terms, setTerms] = useState<EmiForecastTerms>(seed.assumptions), [dirty, setDirty] = useState(false);
  const id = useId();
  const result = preview || data;
  const change = (value: Partial<EmiForecastTerms>) => { setTerms((old) => ({ ...old, ...value }));setDirty(true); };
  if (readError) return <p className="f-error" role="alert">{readError}</p>;
  return <>
    <form onSubmit={async (e) => { e.preventDefault();if (await calculate(path, terms)) setDirty(false); }}>
      <fieldset className="f-loan-fields" disabled={busy}><legend>EMI plan assumptions · INR</legend>
        <label htmlFor={`${id}-target`}>Upcoming instalment<select id={`${id}-target`} className="f-input" value={terms.target_ref || ""} required onChange={(e) => change({ target_ref: e.target.value })}>{seed.options.map((o) => <option key={o.ref} value={o.ref}>{day(o.due_date)} · {amount(o.scheduled)}</option>)}</select></label>
        {([
          ["reserved_funds", "Funds already set aside · ₹", 10000000, "0.01"],
          ["allocation_pct", "Share of work contribution for EMI · %", 100, "0.01"],
          ["settlement_delay_days", "Payout settlement delay · days", 7, "1"],
          ["other_commitments", "Other commitments before this EMI · ₹", 10000000, "0.01"],
          ["daily_capacity_km", "Declared daily work limit · km", 500, "0.01"],
        ] as const).map(([key, label, max, step]) => <label key={key} htmlFor={`${id}-${key}`}>{label}<input id={`${id}-${key}`} className="f-input" type="number" required min={key === "daily_capacity_km" ? "0.01" : "0"} max={max} step={step} value={terms[key] ?? ""} onChange={(e) => change({ [key]: key === "settlement_delay_days" ? Number(e.target.value) : e.target.value })} /></label>)}
        <CalendarFields value={terms} min={seed.as_of} onChange={change} />
        <div className="f-actions"><button className="f-button primary" type="submit" disabled={!terms.work_weekdays.length}>{busy ? "Calculating…" : "Update EMI forecast"}</button></div>
      </fieldset>
    </form>
    <p className="f-caption">Seeded reserve, allocation, work calendar and other commitments are assumptions. Change them to explore your plan. Changes stay in this preview.</p>
    {error && <p role="alert" className="f-error">{error}</p>}
    {dirty ? <p role="status">Update the forecast to use the changed assumptions.</p> : !result ? <p role="status">Loading forecast detail…</p> : <>
      <div className="f-section-head"><div><Status value={result.state} provenance={result.provenance} /><small> · As of {day(result.as_of)}{preview ? " · Unsaved what-if" : ""}</small></div><button className="f-button" type="button" onClick={() => emiCsv(result, account)}>Download EMI forecast CSV</button></div>
      {!!result.reasons.length && <ul className="f-caption">{result.reasons.map((r) => <li key={r}>{r}</li>)}</ul>}
      <div className="f-metrics"><Metric label="Base funding position" value={amount(result.funds_base)} /><Metric label="Projected gap" value={amount(result.gap)} /><Metric label="Workdays settling in time" value={`${result.settling_workdays ?? "—"} / ${result.planned_workdays ?? "—"}`} /><Metric label="Additional trips within capacity" value={result.extra_trips == null ? "Review plan" : count(result.extra_trips)} note={result.extra_km ? `${result.extra_km} extra km across the plan` : "No work target is guaranteed"} /></div>
      <p>{result.suggestion}</p>
      <DataChart title="EMI funding position to due date" unit="INR · planning scenarios" data={result.rows.map((r) => ({ label: day(r.date), low: r.low == null ? null : Number(r.low), base: r.base == null ? null : Number(r.base), high: r.high == null ? null : Number(r.high), target: Number(r.target) }))} keys={[{ key: "low", name: "Lower" }, { key: "base", name: "Base" }, { key: "high", name: "Higher" }, { key: "target", name: "EMI target" }]} />
      <Disclosure title="Follow the money, step by step">
        <ol className="f-loan-steps">
          <li>{result.observations} {account.alignment ? "aligned workdays (fares and gaps estimated)" : "synthetic demo workdays"}, from {day(result.lookback_start)}; latest {day(result.last_observation)}. Daily average: payout {amount(result.daily_payout)} − charging purchases {amount(result.daily_charging)} − other work costs {amount(result.daily_other)} = <strong>{amount(result.daily_net)}</strong>. Platform fees are already removed from payout.</li>
          <li>The calendar includes {result.planned_workdays ?? 0} planned working days. {result.settling_workdays ?? 0} settle strictly before {day(result.due_date)}, with a {result.assumptions.settlement_delay_days}-day payout delay. Same-day settlement on the due date is excluded.</li>
          <li>For each eligible workday use the weekday cash-contribution percentiles when at least 3 observations exist, otherwise the pooled observations. Lower / base / higher = 25th / 50th / 75th percentile × {result.assumptions.allocation_pct}% allocated to EMI. These are scenarios, not confidence intervals. Total base allocation = <strong>{amount(result.projected_allocation)}</strong>.</li>
          <li>Funding position = reserve {amount(result.assumptions.reserved_funds)} + base allocation {amount(result.projected_allocation)} − earlier instalments {amount(result.earlier_instalments)} − other commitments {amount(result.assumptions.other_commitments)} = <strong>{amount(result.funds_base)}</strong>. A negative value means earlier obligations also need funding.</li>
          <li>Gap = max(0, target {amount(result.target_amount)} − funding position {amount(result.funds_base)}) = <strong>{amount(result.gap)}</strong>. {result.extra_trips != null && `Additional trips use the synthetic median contribution per trip, allocated at ${result.assumptions.allocation_pct}%, rounded up and checked against the ${result.assumptions.daily_capacity_km} km daily limit.`}</li>
        </ol>
        {!!result.prior_payments?.length && <div className="f-table-scroll" tabIndex={0}><table className="f-table"><caption>Earlier instalments reserved before this EMI</caption><thead><tr><th>Instalment</th><th>Due</th><th>Reserved balance</th><th>Verification</th></tr></thead><tbody>{result.prior_payments.map((p) => <tr key={p.ref}><td>{p.ref}</td><td>{day(p.due_date)}</td><td>{amount(p.reserved_amount)}</td><td>{p.verification}</td></tr>)}</tbody></table></div>}
        <p className="f-caption">Statement {result.source_ref || "not supplied"} · As of {day(result.source_as_of)}. {result.limitations}</p>
        <p className="f-caption">This projection uses cash spent on charging. Consumed-energy accounting is shown separately in Daily earnings and is not charged again here. Purchase-time insurance and loan costs are not repeated as running expenses.</p>
      </Disclosure>
    </>}
  </>;
}

function renewalCsv(result: RenewalResult, account: Account) {
  downloadEstimateCsv([
    ["Insurance renewal outlook", "Conditional planning illustration; insurer approval required"], ["Account", account.account_ref || account.vehicle_ref],
    ["As of", result.as_of], ["Assumed renewal", result.renewal_on], ["Provenance", result.provenance], ["Work data source", result.baseline_source || "Synthetic demo workdays; independent of provider vehicle history"], ["Insurer-approved policy", "No"], ["Version", result.version],
    ["Assumptions", JSON.stringify(result.assumptions)], ["Method", result.method], ["Limits", result.limitations],
    ["Insured value now", result.insured_value_now ?? "Unknown"], ["Assumed renewal insured value", result.insured_value_at_renewal ?? "Unknown"],
    ["Scenario", "Projected 30-day score", "Trips", "Moving minutes", "Braking events", "Acceleration events", "OD discount %", "Base OD", "NCB reduction", "Driving reduction", "Final OD", "Third party", "Personal accident", "Add-ons", "Tax", "Annual INR", "Reason"],
    ...result.scenarios.map((s) => [s.label, s.score ?? "Unscored", s.trips, s.moving_minutes, s.braking_events, s.acceleration_events, s.discount_pct, s.calculation.base_own_damage, s.calculation.no_claim_reduction, s.calculation.driving_reduction, s.own_damage, s.calculation.terms.third_party, s.calculation.terms.personal_accident, s.calculation.terms.add_ons, s.tax, s.annual, s.reason]),
    ["Projected date", "Current pattern score", "Smoother score", "More abrupt score"],
    ...result.curve.map((r) => [r.date, r.steady ?? "Unscored", r.improved ?? "Unscored", r.worse ?? "Unscored"]),
  ], `trickee-insurance-outlook-${account.account_ref || "account"}.csv`);
}

export function InsuranceRenewalOutlook({ account }: { account: Account }) {
  const { partnerId, asOf } = useFinance();
  const seed = account.insurance_estimate?.renewal_outlook;
  if (!seed) return null;
  const smoother = seed.scenarios.find((s) => s.key === "improved");
  return <section className="f-card f-outlook">
    <div className="f-section-head"><div><h3>Insurance renewal outlook</h3><small>Assumed renewal {day(seed.renewal_on)} · Synthetic driving example</small></div><strong>{smoother ? `${amount(smoother.annual)} / year` : "More data needed"}</strong></div>
    <p className="f-caption">{smoother ? `With smoother driving: ${smoother.score} / 100 after 30 days · ${amount(seed.improvement_saving)} lower than keeping the current pattern, using the same assumed renewal value.` : seed.reason}</p>
    <Disclosure title="Compare driving scenarios, renewal costs & calculations"><RenewalEditor key={`${partnerId}:${account.asset_id}:${asOf}`} account={account} seed={seed} /></Disclosure>
  </section>;
}

function RenewalEditor({ account, seed }: { account: Account; seed: RenewalResult }) {
  const { partnerId } = useFinance();
  const [terms, setTerms] = useState<RenewalTerms>(seed.assumptions), [dirty, setDirty] = useState(false);
  const { preview, busy, error, calculate } = usePreview<RenewalResult>();
  const result = preview || seed;
  const id = useId();
  const change = (value: Partial<RenewalTerms>) => { setTerms((old) => ({ ...old, ...value }));setDirty(true); };
  return <>
    <form onSubmit={async (e) => { e.preventDefault();if (await calculate(`/finance/dealer/renewal-outlook?${new URLSearchParams({ partner_id: partnerId, asset_id: account.asset_id })}`, terms)) setDirty(false); }}>
      <fieldset className="f-loan-fields" disabled={busy}><legend>Renewal scenario assumptions</legend>
        <label htmlFor={`${id}-value`}>Assumed insured-value reduction · %<input id={`${id}-value`} className="f-input" type="number" min="0" max="50" step="0.01" required value={terms.depreciation_pct} onChange={(e) => change({ depreciation_pct: e.target.value })} /></label>
        <label htmlFor={`${id}-events`}>Change in abrupt events per moving hour · %<input id={`${id}-events`} className="f-input" type="number" min="0" max="80" step="0.01" required value={terms.event_change_pct} onChange={(e) => change({ event_change_pct: e.target.value })} /></label>
        <CalendarFields value={terms} min={seed.as_of} onChange={change} />
        <div className="f-actions"><button className="f-button primary" disabled={!terms.work_weekdays.length} type="submit">{busy ? "Calculating…" : "Update renewal outlook"}</button></div>
      </fieldset>
    </form>
    <p className="f-caption">Based on the account’s declared policy example. Changes in the separate annual-policy calculator are unsaved previews. No insurer premium or programme reward is updated.</p>
    {error && <p role="alert" className="f-error">{error}</p>}
    {dirty ? <p role="status">Update the outlook to use these assumptions.</p> : <>
      <div className="f-section-head"><small>As of {day(result.as_of)}{preview ? " · Unsaved what-if" : ""}</small><button className="f-button" type="button" onClick={() => renewalCsv(result, account)}>Download renewal outlook CSV</button></div>
      {result.state === "needs_data" ? <p role="status">{result.reason}</p> : <>
        <div className="f-metrics">{result.scenarios.map((s) => <Metric key={s.key} label={s.label} value={amount(s.annual)} note={`${s.score ?? "Unscored"} / 100 · ${s.discount_pct}% OD discount · annual`} />)}<Metric label="Smoother vs current pattern" value={amount(result.improvement_saving)} note="Illustrative annual saving" /></div>
        <DataChart title="30-day driving score scenarios" unit="Score / 100 · projected" data={result.curve.map((r) => ({ label: day(r.date), steady: r.steady, improved: r.improved, worse: r.worse }))} keys={[{ key: "steady", name: "Current pattern" }, { key: "improved", name: "Smoother" }, { key: "worse", name: "More abrupt" }]} />
        <DataChart title="Conditional annual renewal premium" unit="INR · same insured value and cover" bar data={result.scenarios.map((s) => ({ label: s.label, value: Number(s.annual) }))} />
        <Disclosure title="How driving translates into this renewal estimate">
          <p>{result.method}</p><p>The 30-day work plan assumes {result.future_workdays} workdays, {result.daily_trips} trips per workday and {result.moving_minutes_per_trip} moving minutes per trip. The event-rate change reaches ±{result.assumptions.event_change_pct}% by day 30. Expected event counts may be fractional; the score uses the assumed rates directly so rounding these counts cannot change a discount tier.</p>
          <p>Insured value {amount(result.insured_value_now)} × (1 − {result.assumptions.depreciation_pct}%) = {amount(result.insured_value_at_renewal)} at the assumed renewal. Rates, no-claim discount and non-driving cover amounts are held constant across the scenarios. No future claim-free discount is invented.</p>
          {result.scenarios.map((s) => <div key={s.key}><h4>{s.label}</h4><p>{s.trips} assumed trips · {s.moving_minutes.toFixed(0)} moving minutes · {s.braking_events} braking events · {s.acceleration_events} acceleration events → score {s.score ?? "unscored"} / 100. {s.reason}</p><p>Base own damage {amount(s.calculation.base_own_damage)} − no-claim reduction {amount(s.calculation.no_claim_reduction)} − {s.discount_pct}% driving reduction {amount(s.calculation.driving_reduction)} = {amount(s.own_damage)}. Add third party {amount(s.calculation.terms.third_party)}, personal accident {amount(s.calculation.terms.personal_accident)} and add-ons {amount(s.calculation.terms.add_ons)}; add assumed {s.calculation.terms.tax_rate}% tax {amount(s.tax)} → <strong>{amount(s.annual)} / year</strong>.</p></div>)}
          <p>{result.reason} {result.limitations}</p>
          <p>The 30-day score is a scenario, not a prediction maintained until {day(result.renewal_on)}. Compare driving effects at the same assumed insured value; today’s premium also differs because insured value and qualifying exposure can change. This illustration does not alter third-party cover or infer an accident probability.</p>
        </Disclosure>
      </>}
    </>}
  </>;
}
