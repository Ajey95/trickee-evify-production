"use client";

import { DataChart } from "./dealer";
import { chargingChartPoints } from "@/lib/finance-charging";
import { moneyText } from "@/lib/finance-economics";
import type { EconomicsRollup } from "@/types/finance-economics";
import { EmptyChart, panelClass } from "./FinanceWorkspace";

export function ChargingPurchases({
  chart,
  totals,
  currency,
}: {
  chart: (EconomicsRollup & { date: string })[];
  totals?: EconomicsRollup;
  currency: string;
}) {
  const missing = totals?.missing_charging_cost_count;
  const metrics = [
    { label: "Charging cash paid", value: totals?.charging_cash_paid },
    { label: "Known purchase estimates", value: totals?.charging_estimated_cost },
    { label: "Total charging purchases", value: totals?.charging_cost_total },
    { label: "Estimated cash left", value: totals?.estimated_cash_after_costs },
  ];
  return (
    <section className={panelClass + " min-w-0 space-y-4"}>
      <div>
        <h3 className="font-semibold">Charging purchases</h3>
        <p className="mt-2 text-sm text-text-dim">
          Operating take-home uses work-energy consumption. Estimated cash left uses charging purchases instead.
          A linked payment replaces its session estimate once. Unlinked payments count separately.
        </p>
      </div>
      <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {metrics.map(({ label, value }) => (
          <div key={label} className="min-w-0 rounded-lg border border-bg-border p-3">
            <dt className="text-xs text-text-dim">{label}</dt>
            <dd className="mt-2 break-words text-lg font-semibold">{moneyText(value, currency)}</dd>
          </div>
        ))}
      </dl>
      {!!missing && (
        <p className="text-sm text-accent-amber">
          {missing} {missing === 1 ? "completed charge has" : "completed charges have"} an unknown cost. The purchase total and estimated cash balance are incomplete.
        </p>
      )}
      {chart.length ? (
        <>
          <DataChart title="Daily charging purchases" totalColumns={["charging_cash_paid", "charging_estimated_cost", "charging_cost_total"]} unit={currency} data={chargingChartPoints(chart).map(row => ({label:row.date,charging_cash_paid:row.charging_cash_paid,charging_estimated_cost:row.charging_estimated_cost,charging_cost_total:row.charging_cost_total}))} keys={[{key:"charging_cash_paid",name:"Cash paid"},{key:"charging_estimated_cost",name:"Known estimates"},{key:"charging_cost_total",name:"Purchase total"}]} />
          <p className="text-xs text-text-dim">Gaps indicate unavailable totals. Daily values are listed in the breakdown below.</p>
        </>
      ) : (
        <EmptyChart message="No charging purchase data for this period." />
      )}
    </section>
  );
}
