"use client";

import {
  CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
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
          <div className="h-60 w-full" role="img" aria-label={`Daily charging cash paid, known purchase estimates and total charging purchases in ${currency}. Unavailable totals are shown as gaps.`}>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chargingChartPoints(chart)} margin={{ top: 10, left: 0, right: 12, bottom: 4 }}>
                <CartesianGrid stroke="#23303a" vertical={false} />
                <XAxis dataKey="date" tickFormatter={(day: string) => day.slice(5)} minTickGap={19} tick={{ fill: "#94a3b8", fontSize: 10 }} />
                <YAxis width={48} tick={{ fill: "#94a3b8", fontSize: 10 }} />
                <Tooltip
                  contentStyle={{ background: "#101820", borderColor: "#23303a", borderRadius: 8 }}
                  formatter={(value: number) => moneyText(value, currency)}
                />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Line type="linear" name="Cash paid" dataKey="charging_cash_paid" stroke="#7fa8ed" dot={{ r: 2 }} />
                <Line type="linear" name="Known estimates" dataKey="charging_estimated_cost" stroke="#edbd67" dot={{ r: 2 }} connectNulls={false} />
                <Line type="linear" name="Purchase total" dataKey="charging_cost_total" stroke="#56d4b1" strokeWidth={2} dot={{ r: 3 }} connectNulls={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
          <p className="text-xs text-text-dim">Gaps indicate unavailable totals. Daily values are listed in the breakdown below.</p>
        </>
      ) : (
        <EmptyChart message="No charging purchase data for this period." />
      )}
    </section>
  );
}
