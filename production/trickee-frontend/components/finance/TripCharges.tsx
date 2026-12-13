import { Fragment, useEffect, useId, useState } from "react";
import { ChevronDown, Zap } from "lucide-react";
import { EnergyExplanation } from "@/components/charging/CostExplanation";
import type { DayDetail } from "./DailyEarnings";
import { amount } from "./dealer";
import { TripMap } from "./TripMap";

const columns = ["Work km", "Charged", "Fees", "Payout", "Energy used", "Other costs", "Earnings before EMI"];

const statusNotes: Record<string, string> = {
  montra: "Montra reports vehicle status and ignition separately. Idle does not establish ignition off. Stop alone cannot confirm order waiting.",
  jsa: "JSA reports machine status, key signal and vehicle mode separately. A selected mode alone cannot establish motion.",
  mahindra: "Mahindra reports state and gear separately. A dash means the state is unspecified.",
  piaggio: "Piaggio reports key state. The charging flag was false throughout the supplied export, so charging intervals remain unconfirmed.",
  euler: "Euler mode codes 0–4 need the manufacturer’s definitions before they can be interpreted.",
  bajaj: "This Bajaj export has no explicit ignition, idle or charging status. Torque and fault flags cannot establish those states.",
};

function timestamp(value?: string) {
  if (!value || !Number.isFinite(Date.parse(value))) return "Needs verification";
  return new Date(value).toLocaleString("en-GB", { timeZone: "Asia/Kolkata", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

function interval(values?: string[] | null) {
  return values?.length === 2 ? values.map(timestamp).join(" – ") : "Needs verification";
}

type Trip = DayDetail["trips"][number];

function revealTrip(panel: HTMLDivElement) {
  const button = document.getElementById(panel.getAttribute("aria-labelledby")!);
  if (!button || panel.inert) return;
  const scroller = panel.closest(".trip-scroll");
  if (!scroller) return;
  const top = button.getBoundingClientRect().top;
  const header = scroller.querySelector("thead")!.getBoundingClientRect();
  if (top < Math.max(80, header.bottom) || top > window.innerHeight - 180 ||
      panel.getBoundingClientRect().bottom > scroller.getBoundingClientRect().bottom + 1) {
    button.scrollIntoView({ block: "start", behavior: "smooth" });
  }
}

function TripCalculation({ trip: t, oem, currency }: { trip: Trip; oem: string; currency: string }) {
  return (
    <div className="trip-calc">
      <div className="trip-calc-head">
        <strong><Zap aria-hidden size={16} /> Energy breakdown</strong>
        <span>{t.reference}</span>
      </div>
      <EnergyExplanation energy={t.energy} compact />
      <p>Battery {Number(t.starting_battery_kwh).toFixed(3)} → {Number(t.ending_battery_kwh).toFixed(3)} kWh
        {" · "}{Number(t.energy.net_battery_kwh).toFixed(3)} kWh × {amount(t.unit_cost_per_battery_kwh, currency)}/kWh = {amount(t.energy_cost, currency)}</p>
      <details className="f-disclosure">
        <summary>Trip sources &amp; timing</summary>
        <div className="f-disclosure-body">
          <p>{t.source}</p>
          <p>{t.distance_basis}</p>
          {(!t.maps_url || t.started_at) && <>
            <p>Estimated ledger timing (IST) · {t.started_at ? timestamp(t.started_at) : t.time} – {timestamp(t.ended_at)}</p>
            <p>Inferred departure (IST) · {interval(t.departure_window)}</p>
            <p>Inferred arrival (IST) · {interval(t.arrival_window)}</p>
          </>}
          {statusNotes[oem] && <p>{statusNotes[oem]}</p>}
          <p>Status rows alone cannot establish session counts, elapsed time or a physical plug connection.</p>
        </div>
      </details>
    </div>
  );
}

export function TripCharges({ data, oem }: { data: DayDetail; oem: string }) {
  const [active, setActive] = useState<string | null>(null);
  const id = useId();
  useEffect(() => {
    if (window.location.hash === "#trip-charges") {
      document.getElementById("trip-charges")?.scrollIntoView({ block: "start" });
    }
  }, []);
  const money = (value: string) => amount(value, data.currency);
  return (
    <section className="trip-charges" id="trip-charges">
      <h3>Trip-by-trip charges</h3>
      <div className="f-table-scroll trip-scroll" tabIndex={0} aria-label="Trip charges" role="region">
        <table className="f-table trip-table">
          <caption className="sr-only">Trip charges and allocated work costs in {data.currency}</caption>
          <thead><tr><th scope="col">Trip / time</th>
            {columns.map(column => <th key={column} scope="col">{column}</th>)}
          </tr></thead>
          <tbody>
            {data.trips.map((t, i) => {
              const open = active === t.reference;
              const panel = `${id}-details-${i}`;
              const values = [t.km, money(t.gross), money(t.fees), money(t.payout), money(t.energy_cost), money(t.other_cost), money(t.operating_net)];
              return (
                <Fragment key={t.reference}>
                  <tr className="trip-summary" data-open={open}>
                    <td>
                      <button type="button" className="trip-toggle" aria-expanded={open}
                        aria-controls={panel} id={panel + "-button"}
                        onClick={event => {
                          setActive(open ? null : t.reference);
                          if (!open && window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
                            event.currentTarget.scrollIntoView({ block: "nearest" });
                          }
                        }}>
                        <ChevronDown aria-hidden size={16} />
                        <span><strong>Trip {i + 1} · {t.time}</strong>
                          <small>{t.route}</small>
                          <span className="sr-only">Trip calculation and sources</span>
                        </span>
                      </button>
                    </td>
                    {values.map((value, col) => (
                      <td key={columns[col]} data-column={columns[col]}>{value}</td>
                    ))}
                  </tr>
                  <tr className="trip-detail-row" aria-hidden={!open}>
                    <td colSpan={8}>
                      <div id={panel} className="trip-fold" data-open={open} inert={!open}
                        onTransitionEnd={event => {
                          if (event.target === event.currentTarget && event.propertyName === "grid-template-rows" && open)
                            revealTrip(event.currentTarget);
                        }}
                        role="region" aria-labelledby={panel + "-button"}>
                        <div>
                          <div className="trip-body">
                            <TripCalculation trip={t} oem={oem?.toLowerCase()} currency={data.currency} />
                            {open ? <TripMap trip={t} number={i+1} /> : <div className="trip-map-placeholder" />}
                            <p className="trip-evidence">{t.source} · {t.payment_status}</p>
                          </div>
                        </div>
                      </div>
                    </td>
                  </tr>
                </Fragment>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
