"use client";
import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from "recharts";
import { useAuth } from "@/components/AuthProvider";
import { isReadOnlyAccount } from "@/lib/account-access.mjs";
import {
  panelClass,
  inputClass,
  EmptyChart,
} from "@/components/finance/FinanceWorkspace";
import { AdminTripAmountEditor } from "@/components/admin/AdminTripAmountEditor";
import { DayCostEditor } from "@/components/finance/DayCostEditor";
import { ChargingPurchases } from "@/components/finance/ChargingPurchases";
import { ChargingReceiptList } from "@/components/finance/ChargingReceiptList";
import {
  economicsApi,
  financeDay,
  dayBefore,
  moneyText,
} from "@/lib/finance-economics";
import type {
  EconomicsAsset,
  EconomicsData,
  DailyEconomics,
} from "@/types/finance-economics";
const button =
  "rounded-lg border border-bg-border px-4 py-2.5 text-sm disabled:opacity-40";
const tooltip = {
  background: "#101820",
  borderColor: "#23303a",
  borderRadius: 8,
};
export function FinanceEarningsView({
  partnerId,
  timezone,
  start,
  end,
  revision = 0,
}: {
  partnerId: string;
  timezone: string;
  start: string;
  end: string;
  revision?: number;
}) {
  const { user } = useAuth();
  const [assets, setAssets] = useState<EconomicsAsset[]>([]),
    [assetId, setAssetId] = useState(""),
    [data, setData] = useState<EconomicsData | null>(null),
    [error, setError] = useState(""),
    [refresh, setRefresh] = useState(0),
    [loadedRefresh, setLoadedRefresh] = useState(0),
    [currency, setCurrency] = useState("INR"),
    [selected, setSelected] = useState<DailyEconomics | null>(null),
    [selectedExpenseId, setSelectedExpenseId] = useState<string | null>(null),
    [selectedTrip, setSelectedTrip] = useState<
      import("@/types/finance-economics").TripEconomics | null
    >(null);
  const endDay = financeDay(end, timezone);
  const startDay = dayBefore(
    endDay,
    Math.max(
      0,
      Math.round(
        (new Date(end).getTime() - new Date(start).getTime()) / 86400000
      ) - 1
    )
  );
  useEffect(() => {
    const c = new AbortController();
    setAssets([]);
    setSelected(null);
    setSelectedExpenseId(null);
    setSelectedTrip(null);
    economicsApi
      .assets(partnerId, c.signal)
      .then((rows) => {
        if (c.signal.aborted) return;
        setAssets(rows);
        setAssetId((current) =>
          rows.some((a) => a.id === current) ? current : rows[0]?.id || ""
        );
        setError("");
      })
      .catch((e) => {
        if (!c.signal.aborted) setError(e.message);
      });
    return () => c.abort();
  }, [partnerId]);
  useEffect(() => {
    if (!assetId) return;
    const c = new AbortController();
    economicsApi
      .daily(partnerId, assetId, startDay, endDay, c.signal)
      .then((result) => {
        if (c.signal.aborted) return;
        setData(result);
        setLoadedRefresh(refresh);
        setCurrency((current) =>
          result.totals.some((t) => t.currency === current)
            ? current
            : result.totals[0]?.currency || "INR"
        );
        setSelected((current) =>
          current
            ? result.daily.find(
                (d) =>
                  d.owner_key === current.owner_key &&
                  d.date === current.date &&
                  d.currency === current.currency
              ) || null
            : null
        );
        setError("");
      })
      .catch((e) => {
        if (!c.signal.aborted) setError(e.message);
      });
    return () => c.abort();
  }, [partnerId, assetId, startDay, endDay, revision, refresh]);
  const valid =
    data?.partner_id === partnerId &&
    data?.asset_id === assetId &&
    data?.start_date === startDay &&
    data?.end_date === endDay
      ? data
      : null;
  const rows = useMemo(
    () => valid?.daily.filter((r) => r.currency === currency) || [],
    [valid, currency]
  );
  const totals = valid?.totals.find((t) => t.currency === currency);
  const sessions = (valid?.charging_sessions ?? []).filter((receipt) =>
    receipt.asset_id === assetId && receipt.currency === currency &&
    receipt.local_date >= startDay && receipt.local_date <= endDay,
  );
  const viewScope = JSON.stringify([user?.id, partnerId, assetId, startDay, endDay, currency]);
  const refreshEarnings = () => setRefresh((value) => value + 1);
  const admin = user?.role === "trickee_admin" && !isReadOnlyAccount(user);
  const canReviewCosts = admin && loadedRefresh === refresh;
  const chart = valid?.chart_daily.filter((r) => r.currency === currency) || [];
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-semibold">Daily earnings</h2>
          <p className="mt-2 text-sm text-text-dim">
            Reported payouts, local estimates and the cost of each work day.
          </p>
        </div>
        <button
          className={button}
          disabled={!valid}
          onClick={() =>
            economicsApi
              .export(partnerId, assetId, startDay, endDay)
              .catch((e) => setError(e.message))
          }
        >
          Export daily breakdown
        </button>
      </div>
      <div className="flex flex-wrap gap-4">
        <label className="min-w-56 flex-1 text-xs text-text-dim">
          Finance asset
          <select
            className={inputClass + " mt-1"}
            value={assetId}
            onChange={(e) => {
              setSelectedTrip(null);
              setAssetId(e.target.value);
              setSelected(null);
              setSelectedExpenseId(null);
            }}
          >
            <option value="">Select asset</option>
            {assets.map((a) => (
              <option key={a.id} value={a.id}>
                {a.label}
              </option>
            ))}
          </select>
        </label>
        <label className="text-xs text-text-dim">
          Currency
          <select
            className={inputClass + " mt-1"}
            value={currency}
            onChange={(e) => {
              setCurrency(e.target.value);
              setSelected(null);
              setSelectedExpenseId(null);
              setSelectedTrip(null);
            }}
          >
            {(valid?.totals.length ? valid.totals : [{ currency: "INR" }]).map(
              (t) => (
                <option key={t.currency}>{t.currency}</option>
              )
            )}
          </select>
        </label>
        {assetId && (
          <Link
            className="self-end py-3 text-sm text-accent-teal"
            href={`/finance/assets/${assetId}`}
          >
            View driving metrics →
          </Link>
        )}
      </div>
      {error && (
        <div role="alert" className={panelClass + " text-accent-amber"}>
          {error}
          {loadedRefresh !== refresh && (
            <button type="button" className={button + " ml-3"} onClick={refreshEarnings}>
              Reload daily earnings
            </button>
          )}
        </div>
      )}
      {!assetId ? (
        <EmptyChart message="No finance assets are available for this company." />
      ) : !valid ? (
        <div className={panelClass + " animate-pulse"}>
          Loading daily earnings…
        </div>
      ) : (
        <>
          {canReviewCosts && (
            <button
              className={button}
              onClick={() => {
                setSelectedExpenseId(null);
                setSelected(
                  valid.daily.find(
                    (d) =>
                      d.date === endDay &&
                      d.currency === currency &&
                      d.owner_key === "asset"
                  ) || {
                    date: endDay,
                    asset_id: assetId,
                    asset_label:
                      assets.find((a) => a.id === assetId)?.label || assetId,
                    owner_key: "asset",
                    driver_reference: "Asset costs / unassigned",
                    currency,
                    gross: 0,
                    payout: 0,
                    energy_cost: null,
                    other_expenses: 0,
                    charging_cash_paid: 0,
                    charging_stop_count: 0,
                    net: null,
                    cash_after_recorded_costs: null,
                    energy_cost_source: "unavailable",
                    reported_trip_count: 0,
                    estimated_trip_count: 0,
                    documented_trip_count: 0,
                    unpaid_trip_count: 0,
                    unresolved_trip_count: 0,
                    complete: false,
                    reasons: [],
                    efficiency: {
                      state: "insufficient_data",
                      wh_per_km: null,
                      distance_km: null,
                      net_kwh: null,
                      regen_kwh: null,
                      extra_energy_cost: null,
                      reason: "No observed work",
                    },
                    expenses: [],
                    coverage: {},
                    coverage_revision: 0,
                  }
                );
              }}
            >
              Review unassigned asset costs for {endDay}
            </button>
          )}
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {[
              {
                label: "Recorded payouts",
                value: totals?.recorded_payout,
                note: "Known amounts; see coverage below",
              },
              {
                label: "Work-energy cost",
                value: totals?.energy_cost,
                note: "Consumption allocated to work",
              },
              {
                label: "Other expenses",
                value: totals?.other_expenses,
                note: "Tolls, parking and recorded work costs",
              },
              {
                label: "Estimated operating take-home",
                value: totals?.net,
                note: "Before EMI and insurance",
              },

            ].map((card) => (
              <section className={panelClass} key={card.label}>
                <p className="text-xs text-text-dim">{card.label}</p>
                <p className="mt-3 text-xl font-semibold">
                  {moneyText(card.value, currency)}
                </p>
                <p className="mt-2 text-xs text-text-dim">{card.note}</p>
              </section>
            ))}
          </div>
          <div className="flex flex-wrap gap-3 rounded-xl border border-bg-border p-4 text-xs text-text-dim">
            <span>{totals?.documented_trip_count || 0} documented</span>
            <span>{totals?.reported_trip_count || 0} driver reported</span>
            <span>
              {totals?.estimated_trip_count || 0} local-rate estimates
            </span>
            <span>
              {totals?.unresolved_trip_count || 0} trips need classification
            </span>
            <span>{totals?.incomplete_rows || 0} incomplete day records</span>
          </div>
          <div className="grid gap-5 lg:grid-cols-2">
            <section className={panelClass}>
              <h3 className="mb-5 font-semibold">Payouts and net earnings</h3>
              {chart.length ? (
                <ResponsiveContainer width="100%" height={260}>
                  <BarChart data={chart}>
                    <CartesianGrid stroke="#23303a" vertical={false} />
                    <XAxis
                      dataKey="date"
                      tick={{ fill: "#94a3b8", fontSize: 10 }}
                    />
                    <YAxis tick={{ fill: "#94a3b8", fontSize: 10 }} />
                    <Tooltip contentStyle={tooltip} />
                    <Legend />
                    <Bar
                      name="Known payouts"
                      dataKey="recorded_payout"
                      fill="#7fa8ed"
                    />
                    <Bar
                      name="Operating take-home"
                      dataKey="net"
                      fill="#56d4b1"
                    />
                  </BarChart>
                </ResponsiveContainer>
              ) : (
                <EmptyChart message="No trip amounts or day declarations in this period." />
              )}
            </section>
            <section className={panelClass}>
              <h3 className="mb-5 font-semibold">Work expenses</h3>
              {chart.length ? (
                <ResponsiveContainer width="100%" height={260}>
                  <BarChart data={chart}>
                    <XAxis
                      dataKey="date"
                      tick={{ fill: "#94a3b8", fontSize: 10 }}
                    />
                    <YAxis tick={{ fill: "#94a3b8", fontSize: 10 }} />
                    <Tooltip contentStyle={tooltip} />
                    <Legend />
                    <Bar
                      name="Consumed energy"
                      dataKey="energy_cost"
                      fill="#edbd67"
                    />
                    <Bar
                      name="Other work expenses"
                      dataKey="other_expenses"
                      fill="#b08dec"
                    />
                  </BarChart>
                </ResponsiveContainer>
              ) : (
                <EmptyChart />
              )}
            </section>
          </div>
          <ChargingPurchases chart={chart} totals={totals} currency={currency} />
          <ChargingReceiptList
            key={viewScope}
            sessions={sessions}
            rows={rows}
            role={canReviewCosts ? user?.role : undefined}
            partnerId={partnerId}
            onSaved={refreshEarnings}
            onReviewPayment={(row, entryId) => {
              setSelected(row);
              setSelectedExpenseId(entryId);
            }}
          />
          <section className={panelClass}>
            <h3 className="mb-4 font-semibold">Day-by-day breakdown</h3>
            <p className="mb-3 text-xs text-text-dim sm:hidden">
              Swipe the table to see all amounts and coverage.
            </p>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[1080px] text-left text-sm">
                <thead className="border-b border-bg-border text-xs text-text-dim">
                  <tr>
                    {[
                      "Work day / driver",
                      "Payout",
                      "Energy",
                      "Other",
                      "Operating take-home",
                      "Charging purchases",
                      "Estimated cash left",
                      "Coverage",
                      "",
                    ].map((h) => (
                      <th key={h} className="pb-3 pr-4 font-normal">
                        {h}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {rows.map((row) => (
                    <tr
                      key={row.date + row.owner_key + row.currency}
                      className="border-b border-bg-border"
                    >
                      <td className="py-4 pr-4">
                        {row.date}
                        <p className="mt-1 text-xs text-text-dim">
                          {row.driver_reference}
                        </p>
                      </td>
                      <td className="pr-4">
                        {moneyText(row.payout, currency)}
                      </td>
                      <td className="pr-4">
                        {moneyText(row.energy_cost, currency)}
                      </td>
                      <td className="pr-4">
                        {moneyText(row.other_expenses, currency)}
                      </td>
                      <td className="pr-4 font-medium">
                        {moneyText(row.net, currency)}
                      </td>
                      <td className="pr-4">
                        {moneyText(row.charging_cost_total, currency)}
                        {!!row.missing_charging_cost_count && (
                          <p className="mt-1 text-xs text-accent-amber">{row.missing_charging_cost_count} unknown</p>
                        )}
                      </td>
                      <td className="pr-4">{moneyText(row.estimated_cash_after_costs, currency)}</td>
                      <td className="max-w-xs pr-4 text-xs text-text-dim">
                        {row.complete
                          ? "Entered day coverage"
                          : row.reasons.join(" · ")}
                      </td>
                      <td>
                        {canReviewCosts && (
                          <button
                            className={button}
                            onClick={() => {
                              setSelectedExpenseId(null);
                              setSelected(row);
                            }}
                          >
                            Review day
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
          {selected && selected.asset_id === assetId && selected.currency === currency &&
           selected.date >= startDay && selected.date <= endDay && canReviewCosts && (
            <DayCostEditor
              key={JSON.stringify([viewScope, selected.date, selected.owner_key, selected.coverage_revision, selectedExpenseId, refresh])}
              row={selected}
              partnerId={partnerId}
              chargingSessions={sessions}
              selectedExpenseId={selectedExpenseId}
              onSaved={() => {
                setSelectedExpenseId(null);
                refreshEarnings();
              }}
              onClose={() => {
                setSelected(null);
                setSelectedExpenseId(null);
              }}
            />
          )}
          <section className={panelClass}>
            <h3 className="font-semibold">
              Energy efficiency and regeneration
            </h3>
            <p className="my-3 text-xs text-text-dim">
              Comparison against configured comparable-work benchmarks. Charging
              frequency is descriptive; it is not a safety score.
            </p>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[900px] text-left text-sm">
                <thead className="text-xs text-text-dim">
                  <tr>
                    {[
                      "Work day",
                      "Profile",
                      "Energy intensity",
                      "Recovered energy",
                      "Logged charging stops",
                      "Cost above benchmark",
                    ].map((h) => (
                      <th key={h} className="pb-3 pr-4 font-normal">
                        {h}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {rows.map((row) => (
                    <tr
                      key={row.date + row.owner_key}
                      className="border-t border-bg-border"
                    >
                      <td className="py-4 pr-4">
                        {row.date}
                        <p className="text-xs text-text-dim">
                          {row.driver_reference}
                        </p>
                      </td>
                      <td className="pr-4">
                        {row.efficiency.state.replaceAll("_", " ")}
                        <p className="mt-1 max-w-xs text-xs text-text-dim">
                          {row.efficiency.reason}
                        </p>
                      </td>
                      <td className="pr-4">
                        {row.efficiency.wh_per_km ?? "Unavailable"}{" "}
                        {row.efficiency.wh_per_km !== null ? "Wh/km" : ""}
                      </td>
                      <td className="pr-4">
                        {row.efficiency.regen_kwh ?? "Unavailable"}{" "}
                        {row.efficiency.regen_kwh !== null ? "kWh" : ""}
                      </td>
                      <td className="pr-4">{row.charging_stop_count}</td>
                      <td>
                        {moneyText(row.efficiency.extra_energy_cost, currency)}
                        <p className="text-xs text-text-dim">
                          Comparison only; already in energy cost
                        </p>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
          <section className={panelClass}>
            <h3 className="mb-4 font-semibold">Trip amount sources</h3>
            <div className="space-y-3">
              {valid.trips.map((trip) => (
                <div
                  key={trip.job_id}
                  className="flex flex-wrap justify-between gap-3 border-t border-bg-border pt-3 text-sm"
                >
                  <div>
                    <p>
                      {trip.ride_reference === `trip-${trip.session_id}`
                        ? "Completed trip"
                        : trip.ride_reference ||
                          "Trip classification pending"}{" "}
                      · {trip.local_date}
                    </p>
                    <p className="mt-1 text-xs text-text-dim">
                      {trip.effective_income_source.replaceAll("_", " ")} ·{" "}
                      {trip.calculation?.energy_cost_source.replaceAll(
                        "_",
                        " "
                      ) || "Energy cost unavailable"}
                    </p>
                    {trip.calculation?.rate_card && (
                      <a
                        target="_blank"
                        rel="noopener noreferrer"
                        className="mt-1 block text-xs text-accent-teal"
                        href={trip.calculation.rate_card.source_url}
                      >
                        {trip.calculation.rate_card.name} · checked{" "}
                        {trip.calculation.rate_card.source_checked_on}
                      </a>
                    )}
                  </div>
                  <div className="space-y-2 text-right">
                    <p>
                      {moneyText(
                        trip.effective_payout,
                        trip.effective_currency
                      )}
                    </p>
                    {trip.source_reference && (
                      <p className="max-w-xs text-xs text-text-dim">
                        {trip.source_reference}
                      </p>
                    )}
                    {trip.session_id && user?.role === "trickee_admin" && (
                      <button
                        className={button}
                        onClick={() => setSelectedTrip(trip)}
                      >
                        Review trip amount
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </section>
          {selectedTrip && user?.role === "trickee_admin" && (
            <AdminTripAmountEditor
              key={selectedTrip.job_id}
              trip={selectedTrip}
              partnerId={partnerId}
              onSaved={() => {
                setSelectedTrip(null);
                setRefresh((n) => n + 1);
              }}
              onClose={() => setSelectedTrip(null)}
            />
          )}
          <p className="text-xs leading-6 text-text-dim">
            {valid.note} Missing money remains unavailable. Local rates and
            driver declarations are estimates until supported by evidence.
          </p>
        </>
      )}
    </div>
  );
}
