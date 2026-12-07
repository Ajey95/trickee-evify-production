"use client";

import { useEffect, useState } from "react";
import { ChargingField, chargingButton } from "@/components/finance/ChargingField";
import { inputClass } from "@/components/finance/FinanceWorkspace";
import { useFinanceSubmission } from "@/hooks/useFinanceSubmission";
import { chargingReason, chargingTariffCommand, httpsLink, type ChargingTariffDraft } from "@/lib/finance-charging";
import { economicsApi, financeDay, moneyText } from "@/lib/finance-economics";
import type { ChargingTariff } from "@/types/finance-charging";

function startingValues(today: string, tariff?: ChargingTariff): ChargingTariffDraft {
  return {
    name: tariff?.name ?? "",
    region: tariff?.region ?? "",
    currency: tariff?.currency ?? "INR",
    latitude: tariff?.latitude?.toString() ?? "",
    longitude: tariff?.longitude?.toString() ?? "",
    radius_m: String(tariff?.radius_m ?? 100),
    station_reference: tariff?.station_place_id ?? "",
    unit_price_per_kwh: tariff?.unit_price_per_kwh.toString() ?? "",
    session_fee: String(tariff?.session_fee ?? 0),
    efficiency_percent: tariff ? (tariff.charging_efficiency * 100).toFixed(4).replace(/\.?0+$/, "") : "100",
    valid_from: tariff?.valid_from ?? today,
    valid_to: tariff?.valid_to ?? "",
    source_url: tariff?.source_url ?? "",
    source_checked_on: "",
  };
}

export function FinanceChargingTariffs({ partnerId, timezone }: { partnerId: string; timezone: string }) {
  const [open, setOpen] = useState(false);
  const [tariffs, setTariffs] = useState<ChargingTariff[] | null>(null);
  const [loadError, setLoadError] = useState("");
  const [reload, setReload] = useState(0);
  const [notice, setNotice] = useState("");
  const today = financeDay(new Date().toISOString(), timezone);
  const [draft, setDraft] = useState(() => startingValues(today));
  const [scope, setScope] = useState<"area" | "station">("area");
  const [reviewed, setReviewed] = useState(false);
  const [replace, setReplace] = useState<ChargingTariff | null>(null);
  const [retiring, setRetiring] = useState<ChargingTariff | null>(null);
  const [retireNote, setRetireNote] = useState("");
  const [showForm, setShowForm] = useState(false);
  const { busy, error, submit } = useFinanceSubmission();

  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    economicsApi.chargingTariffs(partnerId, controller.signal)
      .then((rows) => {
        if (!controller.signal.aborted) {
          setTariffs(rows.filter((row) => row.partner_id === partnerId));
          setLoadError("");
        }
      })
      .catch((failure) => {
        if (!controller.signal.aborted) setLoadError(failure.message);
      });
    return () => controller.abort();
  }, [open, partnerId, reload]);

  function startPublication(tariff?: ChargingTariff) {
    setDraft(startingValues(today, tariff));
    setScope(tariff?.station_place_id ? "station" : "area");
    setReplace(tariff ?? null);
    setReviewed(false);
    setRetiring(null);
    setNotice("");
    setShowForm(true);
  }

  const update = (name: keyof ChargingTariffDraft, value: string) => {
    setDraft((current) => ({ ...current, [name]: value }));
    setReviewed(false);
  };
  const field = (name: keyof ChargingTariffDraft, label: string, props: Omit<React.ComponentProps<typeof ChargingField>, "label"> = {}) => (
    <ChargingField {...props} label={label} value={draft[name]} onChange={(event) => update(name, event.target.value)} />
  );

  return (
    <details className="space-y-4 border-t border-bg-border pt-5" onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary className="cursor-pointer font-medium">Charging tariffs</summary>
      <div className="space-y-4">
        <p className="max-w-2xl text-sm text-text-dim">
          Use reviewed operator prices for a specific station or area. A replacement or retirement changes future matching. Existing receipts keep their pricing history.
        </p>
        {loadError && <p role="alert" className="text-sm text-accent-amber">{loadError}</p>}
        {error && <p role="alert" className="text-sm text-accent-amber">{error}</p>}
        {notice && <p role="status" className="text-sm text-accent-teal">{notice}</p>}
        <div className="flex flex-wrap gap-2">
          <button type="button" className={chargingButton} disabled={busy} onClick={() => startPublication()}>
            New charging tariff
          </button>
          {loadError && <button type="button" className={chargingButton} onClick={() => setReload((value) => value + 1)}>Reload tariffs</button>}
        </div>
        {showForm && (
          <form className="space-y-4 rounded-xl border border-bg-border p-4" onSubmit={(event) => {
            event.preventDefault();
            void submit(
              "publish-charging-tariff",
              () => chargingTariffCommand(
                partnerId,
                scope === "station"
                  ? { ...draft, latitude: "", longitude: "", radius_m: "100" }
                  : { ...draft, station_reference: "" },
                reviewed,
                today,
                replace?.id,
              ),
              economicsApi.publishChargingTariff,
              (published) => {
                setTariffs((previous) => [
                  published,
                  ...(previous ?? []).filter((item) => item.id !== published.id).map((item) =>
                    item.id === published.supersedes_tariff_id ? { ...item, is_active: false } : item),
                ]);
                setReload((value) => value + 1);
                setNotice(replace ? "Replacement tariff published." : "Charging tariff published.");
                setShowForm(false);
              },
            );
          }}>
            <h4 className="font-medium">{replace ? `Replace ${replace.name}` : "Publish a reviewed charging tariff"}</h4>
            <fieldset disabled={busy} className="space-y-4">
              <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                {field("name", "Tariff name", { required: true, maxLength: 120 })}
                {field("region", "City or locality", { required: true, maxLength: 120 })}
                <label className="block text-xs text-text-dim">
                  Tariff coverage
                  <select className={inputClass + " mt-1"} value={scope} onChange={(event) => {
                    setScope(event.target.value === "station" ? "station" : "area");
                    setReviewed(false);
                  }}>
                    <option value="area">Area around coordinates (geofence)</option>
                    <option value="station">Specific charging station</option>
                  </select>
                </label>
                {scope === "station" ? (
                  <div className="sm:col-span-2">
                    {field("station_reference", "Google Maps station link or Place ID", { required: true, maxLength: 1000 })}
                    <p className="mt-1 text-xs text-text-dim">Use a link containing the station’s Place ID or paste the Place ID from the reviewed station reference.</p>
                  </div>
                ) : (
                  <>
                    {field("latitude", "Geofence latitude", { type: "number", required: true, step: "any", min: -90, max: 90 })}
                    {field("longitude", "Geofence longitude", { type: "number", required: true, step: "any", min: -180, max: 180 })}
                    {field("radius_m", "Geofence radius (metres)", { type: "number", required: true, step: 1, min: 1, max: 25000 })}
                  </>
                )}
                {field("currency", "Currency code", { required: true, maxLength: 3 })}
                {field("unit_price_per_kwh", "Price per kWh", { type: "number", required: true, step: "0.0001", min: 0, max: 1000000 })}
                {field("session_fee", "Fixed session fee", { type: "number", step: "0.01", min: 0 })}
                {field("efficiency_percent", "Charging efficiency (%)", { type: "number", required: true, step: "0.0001", min: 10, max: 100 })}
                {field("valid_from", "Valid from", { required: true, type: "date" })}
                {field("valid_to", "Valid through", { required: true, type: "date", min: draft.valid_from })}
                {field("source_url", "Operator tariff source (HTTPS)", { required: true, type: "url", maxLength: 1000 })}
                {field("source_checked_on", "Source reviewed on", { required: true, type: "date", max: today })}
              </div>
              <p className="text-xs text-text-dim">100% efficiency assumes no charging losses. Efficiency applies when estimating purchased kWh from battery gain.</p>
              <label className="flex items-start gap-2 text-sm">
                <input type="checkbox" required checked={reviewed} onChange={(event) => setReviewed(event.target.checked)} />
                I reviewed the linked operator source for this coverage, price and validity period.
              </label>
              <div className="flex flex-wrap gap-2">
                <button className={chargingButton} disabled={!reviewed}>{replace ? "Publish replacement" : "Publish charging tariff"}</button>
                <button type="button" className={chargingButton} onClick={() => setShowForm(false)}>Cancel</button>
              </div>
            </fieldset>
          </form>
        )}
        {retiring && (
          <form className="space-y-3 rounded-xl border border-bg-border p-4" onSubmit={(event) => {
            event.preventDefault();
            void submit(
              `retire-charging-tariff:${retiring.id}`,
              () => ({ partner_id: partnerId, note: chargingReason(retireNote) ?? "" }),
              (body, signal) => economicsApi.retireChargingTariff(retiring.id, body, signal),
              (retired) => {
                setTariffs((previous) => previous?.map((item) => item.id === retired.id ? retired : item) ?? [retired]);
                setReload((value) => value + 1);
                setNotice("Charging tariff retired.");
                setRetiring(null);
              },
            );
          }}>
            <h4 className="font-medium">Retire {retiring.name}</h4>
            <ChargingField label="Retirement reason" required minLength={3} maxLength={255} disabled={busy}
              value={retireNote} onChange={(event) => setRetireNote(event.target.value)} />
            <div className="flex flex-wrap gap-2">
              <button className={chargingButton} disabled={busy}>Confirm retirement</button>
              <button type="button" className={chargingButton} disabled={busy} onClick={() => setRetiring(null)}>Cancel</button>
            </div>
          </form>
        )}
        {tariffs === null && open && !loadError && <p className="text-sm text-text-dim">Loading charging tariffs…</p>}
        {tariffs?.length === 0 && <p className="text-sm text-text-dim">No charging tariffs published for this company.</p>}
        <ul className="grid gap-3 sm:grid-cols-2">
          {tariffs?.map((tariff) => {
            const source = httpsLink(tariff.source_url);
            const stationMap = tariff.station_place_id
              ? new URLSearchParams({ api: "1", query: tariff.name, query_place_id: tariff.station_place_id })
              : null;
            const activeLabel = !tariff.is_active ? "Retired" : tariff.valid_to < today ? "Expired" : tariff.valid_from > today ? "Scheduled" : "Published";
            return (
              <li key={tariff.id} className="space-y-2 rounded-xl border border-bg-border p-4 text-sm">
                <div className="flex flex-wrap justify-between gap-2">
                  <p className="font-medium">{tariff.name}</p>
                  <span className="text-xs text-text-dim">{activeLabel}</span>
                </div>
                <p className="text-xs text-text-dim">
                  {tariff.region} · {tariff.station_place_id ? "Specific station" : `${tariff.radius_m} m geofence at ${tariff.latitude}, ${tariff.longitude}`}
                </p>
                <p>{moneyText(tariff.unit_price_per_kwh, tariff.currency, 4)}/kWh · {moneyText(tariff.session_fee, tariff.currency)} fixed fee · {Number((tariff.charging_efficiency * 100).toFixed(4))}% efficiency</p>
                <p className="text-xs text-text-dim">Valid {tariff.valid_from} to {tariff.valid_to}</p>
                {source && <a className="text-xs text-accent-teal underline-offset-2 hover:underline" href={source} target="_blank" rel="noopener noreferrer">Operator source · reviewed {tariff.source_checked_on}</a>}
                {stationMap && (
                  <a className="block text-xs text-accent-teal underline-offset-2 hover:underline" href={`https://www.google.com/maps/search/?${stationMap}`} target="_blank" rel="noopener noreferrer">Verify station in Maps</a>
                )}
                {tariff.is_active && (
                  <div className="flex flex-wrap gap-2 pt-1">
                    <button type="button" className={chargingButton} disabled={busy} onClick={() => startPublication(tariff)}>Replace tariff</button>
                    <button type="button" className={chargingButton} disabled={busy} onClick={() => {
                      setRetiring(tariff);
                      setRetireNote("");
                      setShowForm(false);
                      setNotice("");
                    }}>Retire tariff</button>
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      </div>
    </details>
  );
}
