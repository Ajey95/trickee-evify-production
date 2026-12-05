"use client";
import { useEffect, useState } from "react";
import { economicsApi, financeDay, dayBefore } from "@/lib/finance-economics";
import type { EconomicsAsset, RateCard } from "@/types/finance-economics";
import { inputClass } from "@/components/finance/FinanceWorkspace";
const button =
  "rounded-lg border border-bg-border px-4 py-2.5 text-sm disabled:opacity-40";
export function FinanceRateManagement({ partnerId }: { partnerId: string }) {
  const today = financeDay(new Date().toISOString(), "Asia/Kolkata");
  const [fields, setFields] = useState<Record<string, string>>({
    name: "",
    region: "",
    work_type: "ride",
    vehicle_type: "two_wheeler",
    currency: "INR",
    valid_from: today,
    valid_to: dayBefore(today, -90),
    source_url: "",
    source_checked_on: today,
    base_fare: "",
    per_km: "",
    per_minute: "",
    minimum_fare: "",
    fee_percent: "",
    energy_price_per_kwh: "",
    efficiency: "100",
    benchmark_wh_per_km: "",
    benchmark_context: "",
    positive_current: "unknown",
  });
  const [rates, setRates] = useState<RateCard[]>([]),
    [assets, setAssets] = useState<EconomicsAsset[]>([]),
    [asset, setAsset] = useState(""),
    [assigned, setAssigned] = useState<string[]>([]),
    [reviewed, setReviewed] = useState(false),
    [revision, setRevision] = useState(0),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [notice, setNotice] = useState("");
  useEffect(() => {
    if (!partnerId) return;
    const c = new AbortController();
    setRates([]);
    setAssets([]);
    setError("");
    Promise.all([
      economicsApi.rates(partnerId, c.signal),
      economicsApi.assets(partnerId, c.signal),
    ])
      .then(([r, a]) => {
        setRates(r);
        setAssets(a);
        setAsset((current) =>
          a.some((x) => x.id === current) ? current : a[0]?.id || ""
        );
      })
      .catch((e) => {
        if (!c.signal.aborted) setError(e.message);
      });
    return () => c.abort();
  }, [partnerId, revision]);
  useEffect(
    () => setAssigned(assets.find((a) => a.id === asset)?.rate_card_ids || []),
    [asset, assets]
  );
  const update = (key: string, value: string) =>
    setFields((current) => ({ ...current, [key]: value }));
  const field = (
    key: string,
    label: string,
    type = "text",
    required = false
  ) => (
    <label className="block text-xs text-text-dim">
      {label}
      <input
        required={required}
        type={type}
        step={type === "number" ? "any" : undefined}
        min={type === "number" ? "0" : undefined}
        maxLength={key === "source_url" ? 1000 : 255}
        value={fields[key]}
        onChange={(e) => update(key, e.target.value)}
        className={inputClass + " mt-1"}
      />
    </label>
  );
  async function run(fn: () => Promise<unknown>) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await fn();
      setNotice("Rate settings saved.");
      setRevision((n) => n + 1);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not save rate settings");
    } finally {
      setBusy(false);
    }
  }
  async function publish() {
    const values = {
      base_fare: fields.base_fare || "0",
      per_km: fields.per_km || "0",
      per_minute: fields.per_minute || "0",
      minimum_fare: fields.minimum_fare || "0",
      fee_percent: fields.fee_percent || null,
      energy_price_per_kwh: fields.energy_price_per_kwh || null,
      charging_efficiency: String(Number(fields.efficiency) / 100),
      benchmark_wh_per_km: fields.benchmark_wh_per_km || null,
      benchmark_context: fields.benchmark_context,
      positive_current: fields.positive_current,
    };
    await economicsApi.write("/rates", {
      partner_id: partnerId,
      name: fields.name,
      region: fields.region,
      work_type: fields.work_type,
      vehicle_type: fields.vehicle_type,
      currency: fields.currency,
      valid_from: fields.valid_from,
      valid_to: fields.valid_to,
      source_url: fields.source_url,
      source_checked_on: fields.source_checked_on,
      rates: values,
    });
    setReviewed(false);
  }
  return (
    <section className="space-y-4 border-t border-bg-border pt-5">
      <h3 className="font-medium">Local earnings and energy rates</h3>
      <p className="text-xs leading-6 text-text-dim">
        Publish reviewed locality rates, then assign them to the correct
        vehicle. Driver-entered payouts remain separate from fare estimates.
      </p>
      {error && (
        <p role="alert" className="text-sm text-accent-amber">
          {error}
        </p>
      )}
      {notice && (
        <p role="status" className="text-sm text-accent-teal">
          {notice}
        </p>
      )}
      <details className="rounded-xl border border-bg-border p-4">
        <summary className="cursor-pointer text-sm font-medium">
          Publish a new rate version
        </summary>
        <form
          className="mt-5 space-y-5"
          onSubmit={(e) => {
            e.preventDefault();
            run(publish);
          }}
        >
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {field("name", "Rate name", "text", true)}
            {field("region", "City / locality", "text", true)}
            <label className="text-xs text-text-dim">
              Work type
              <select
                className={inputClass + " mt-1"}
                value={fields.work_type}
                onChange={(e) => update("work_type", e.target.value)}
              >
                <option value="ride">Passenger ride</option>
                <option value="delivery">Delivery order</option>
              </select>
            </label>
            <label className="text-xs text-text-dim">
              Vehicle type
              <select
                className={inputClass + " mt-1"}
                value={fields.vehicle_type}
                onChange={(e) => update("vehicle_type", e.target.value)}
              >
                <option value="two_wheeler">Two wheeler</option>
                <option value="three_wheeler">Three wheeler</option>
                <option value="four_wheeler">Four wheeler</option>
              </select>
            </label>
            {field("currency", "Currency", "text", true)}
            {field("valid_from", "Valid from", "date", true)}
            {field("valid_to", "Valid through", "date", true)}
            {field("base_fare", "Base fare / per-order amount", "number")}
            {field("per_km", "Fare per paid kilometre", "number")}
            {field("per_minute", "Fare per paid minute", "number")}
            {field("minimum_fare", "Minimum fare", "number")}
            {field(
              "fee_percent",
              "Platform fee (%) · blank if unknown",
              "number"
            )}
            {field("source_url", "Published source URL", "url", true)}
            {field("source_checked_on", "Source reviewed on", "date", true)}
          </div>
          <details className="rounded-lg bg-bg-primary p-4">
            <summary className="cursor-pointer text-sm">
              Energy pricing and comparable-work benchmark
            </summary>
            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              {field(
                "energy_price_per_kwh",
                "Charging price per kWh",
                "number"
              )}
              {field("efficiency", "Charging efficiency (%)", "number", true)}
              {field(
                "benchmark_wh_per_km",
                "Comparable-work benchmark (Wh/km)",
                "number"
              )}
              {field(
                "benchmark_context",
                "Benchmark scope / supporting reference"
              )}
              <label className="text-xs text-text-dim">
                Confirmed current direction
                <select
                  className={inputClass + " mt-1"}
                  value={fields.positive_current}
                  onChange={(e) => update("positive_current", e.target.value)}
                >
                  <option value="unknown">Not confirmed</option>
                  <option value="discharge">
                    Positive current means discharge
                  </option>
                  <option value="charge">
                    Positive current means charging
                  </option>
                </select>
              </label>
            </div>
            <p className="mt-3 text-xs text-text-dim">
              Confirm current direction using the vehicle feed specification. A
              100% charging setting excludes unmeasured charging losses. Grades
              require observed energy and distance plus a comparable benchmark.
            </p>
          </details>
          <label className="flex items-start gap-2 text-sm">
            <input
              required
              type="checkbox"
              checked={reviewed}
              onChange={(e) => setReviewed(e.target.checked)}
            />
            I reviewed the linked source for this locality, vehicle and work
            type.
          </label>
          <button className={button} disabled={busy || !partnerId || !reviewed}>
            Publish rate version
          </button>
        </form>
      </details>
      <div className="grid gap-5 lg:grid-cols-2">
        <div>
          <label className="text-xs text-text-dim">
            Assign rates to asset
            <select
              className={inputClass + " my-2"}
              value={asset}
              onChange={(e) => setAsset(e.target.value)}
            >
              <option value="">Select asset</option>
              {assets.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.label}
                </option>
              ))}
            </select>
          </label>
          <div className="space-y-3">
            {rates.map((rate) => (
              <label
                key={rate.id}
                className="flex items-start gap-2 rounded-lg border border-bg-border p-3 text-sm"
              >
                <input
                  type="checkbox"
                  checked={assigned.includes(rate.id)}
                  disabled={!rate.is_active && !assigned.includes(rate.id)}
                  onChange={(e) =>
                    setAssigned((ids) =>
                      e.target.checked
                        ? [...ids, rate.id]
                        : ids.filter((id) => id !== rate.id)
                    )
                  }
                />
                <span>
                  {rate.name} · {rate.region}
                  <span className="mt-1 block text-xs text-text-dim">
                    {rate.work_type} · {rate.vehicle_type} · {rate.currency} ·{" "}
                    {rate.valid_from} to {rate.valid_to}
                    {!rate.is_active ? " · disabled" : ""}
                  </span>
                </span>
              </label>
            ))}
          </div>
          <button
            className={button + " mt-3"}
            disabled={busy || !asset}
            onClick={() =>
              run(() =>
                economicsApi.write(`/assets/${asset}/rates`, {
                  partner_id: partnerId,
                  rate_card_ids: assigned,
                })
              )
            }
          >
            Save assigned rates
          </button>
        </div>
        <div className="space-y-3">
          {rates.length === 0 && (
            <p className="text-sm text-text-dim">
              No locality rates published. Manual driver earnings can still be
              recorded.
            </p>
          )}
          {rates.map((rate) => (
            <div className="rounded-lg bg-bg-primary p-4 text-sm" key={rate.id}>
              <p className="font-medium">{rate.name}</p>
              <a
                href={rate.source_url}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-1 block break-all text-xs text-accent-teal"
              >
                Source · checked {rate.source_checked_on}
              </a>
              <p className="mt-2 text-xs text-text-dim">
                Fee:{" "}
                {rate.rates.fee_percent === null
                  ? "unknown"
                  : rate.rates.fee_percent + "%"}{" "}
                · Energy price: {rate.rates.energy_price_per_kwh ?? "unknown"}{" "}
                {rate.currency}/kWh
              </p>
              <button
                disabled={busy}
                className={button + " mt-3"}
                onClick={() =>
                  run(() =>
                    economicsApi.write(
                      `/rates/${rate.id}`,
                      { partner_id: partnerId, is_active: !rate.is_active },
                      "PATCH"
                    )
                  )
                }
              >
                {rate.is_active ? "Disable new use" : "Re-enable rate"}
              </button>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
