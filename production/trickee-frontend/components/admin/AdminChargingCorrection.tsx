"use client";

import { useEffect, useState } from "react";
import { ChargingField, chargingButton } from "@/components/finance/ChargingField";
import { inputClass } from "@/components/finance/FinanceWorkspace";
import { useFinanceSubmission } from "@/hooks/useFinanceSubmission";
import { chargingCorrection, type ChargingCorrectionDraft } from "@/lib/finance-charging";
import { economicsApi, moneyText } from "@/lib/finance-economics";
import type { ChargingCost, ChargingTariff } from "@/types/finance-charging";

export function AdminChargingCorrection({
  partnerId,
  role,
  receipt,
  onSaved,
  onClose,
  onReviewPayment,
  onReload,
}: {
  partnerId: string;
  role: string | undefined;
  receipt: ChargingCost;
  onSaved: () => void;
  onClose: () => void;
  onReviewPayment?: () => void;
  onReload: () => void;
}) {
  const [draft, setDraft] = useState<ChargingCorrectionDraft>(() => ({
    mode: receipt.linked_expense_id ? "manual" : "estimate",
    amount: receipt.status === "manual" ? receipt.amount?.toString() ?? "" : "",
    charged_kwh: "",
    latitude: "",
    longitude: "",
    station_name: "",
    station_reference: "",
    tariff_id: "",
    note: "",
    replace_manual: false,
  }));
  const [tariffs, setTariffs] = useState<ChargingTariff[]>([]);
  const [tariffError, setTariffError] = useState(false);
  const { busy, error, submit } = useFinanceSubmission();
  const update = <Field extends keyof ChargingCorrectionDraft>(name: Field, value: ChargingCorrectionDraft[Field]) =>
    setDraft((current) => ({ ...current, [name]: value }));
  const confirmsReplacement = draft.mode === "estimate" && ["manual", "excluded"].includes(receipt.status);

  useEffect(() => {
    const controller = new AbortController();
    economicsApi.chargingTariffs(partnerId, controller.signal)
      .then((rows) => {
        if (controller.signal.aborted) return;
        setTariffs(rows.filter((item) =>
          item.partner_id === partnerId && item.is_active && item.currency === receipt.currency &&
          item.valid_from <= receipt.local_date && item.valid_to >= receipt.local_date,
        ));
      })
      .catch(() => {
        if (!controller.signal.aborted) setTariffError(true);
      });
    return () => controller.abort();
  }, [partnerId, receipt.currency, receipt.local_date]);

  return (
    <form className="mt-4 space-y-4 rounded-xl border border-bg-border p-4" onSubmit={(event) => {
      event.preventDefault();
      void submit(
        receipt.session_id,
        () => {
          const tariff = tariffs.find((item) => item.id === draft.tariff_id);
          return chargingCorrection(role, partnerId, receipt, {
            ...draft,
            station_reference: draft.station_reference || tariff?.station_place_id || "",
          });
        },
        (command, signal) => economicsApi.correctCharging(receipt.session_id, command, signal),
        onSaved,
      );
    }}>
      <h4 className="font-medium">Review charging cost</h4>
      {error && (
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <p role="alert" className="text-accent-amber">{error}</p>
          <button type="button" className={chargingButton} onClick={onReload}>Reload latest receipt</button>
        </div>
      )}
      <fieldset disabled={busy} className="space-y-4">
        <label className="block text-xs text-text-dim">
          Charging decision
          <select className={inputClass + " mt-1"} value={draft.mode} onChange={(event) =>
            setDraft((current) => ({ ...current, mode: event.target.value as ChargingCorrectionDraft["mode"], replace_manual: false }))}>
            <option value="estimate" disabled={!!receipt.linked_expense_id}>Refresh estimate</option>
            <option value="manual">Record actual payment</option>
            <option value="exclude" disabled={!!receipt.linked_expense_id}>Exclude from purchases</option>
          </select>
        </label>
        {receipt.linked_expense_id && (
          <div className="space-y-2">
            <p className="text-xs text-text-dim">Void the linked payment in the day review before refreshing or excluding the charge.</p>
            {onReviewPayment && <button type="button" className={chargingButton} onClick={onReviewPayment}>Review linked payment</button>}
          </div>
        )}
        {draft.mode === "manual" && (
          <ChargingField label={`Actual amount paid (${receipt.currency})`} type="number" required min="0" step=".01"
            value={draft.amount} onChange={(event) => update("amount", event.target.value)} />
        )}
        {draft.mode !== "exclude" && (
          <details className="rounded-lg bg-bg-primary p-3">
            <summary className="cursor-pointer text-sm">Correct financial location or meter reading</summary>
            <div className="mt-3 grid gap-3 sm:grid-cols-2">
              <ChargingField label="Corrected station name (optional)" maxLength={255} value={draft.station_name}
                placeholder={receipt.location.station_name ?? undefined} onChange={(event) => update("station_name", event.target.value)} />
              <ChargingField label="Google Maps station link or Place ID (optional)" maxLength={1000} value={draft.station_reference}
                onChange={(event) => update("station_reference", event.target.value)} />
              <ChargingField label="Corrected latitude (optional)" type="number" step="any" min={-90} max={90} value={draft.latitude}
                placeholder={receipt.location.latitude?.toString()} onChange={(event) => update("latitude", event.target.value)} />
              <ChargingField label="Corrected longitude (optional)" type="number" step="any" min={-180} max={180} value={draft.longitude}
                placeholder={receipt.location.longitude?.toString()} onChange={(event) => update("longitude", event.target.value)} />
              <ChargingField label="Purchased meter energy (kWh, optional)" type="number" step=".000001" min={0} max={10000}
                value={draft.charged_kwh} onChange={(event) => update("charged_kwh", event.target.value)} />
              {tariffs.length > 0 && (
                <label className="block text-xs text-text-dim">
                  Applicable reviewed tariff (optional)
                  <select className={inputClass + " mt-1"} value={draft.tariff_id} onChange={(event) => update("tariff_id", event.target.value)}>
                    <option value="">Match by recorded location</option>
                    {tariffs.map((tariff) => (
                      <option value={tariff.id} key={tariff.id}>
                        {tariff.name} · {tariff.region} · {moneyText(tariff.unit_price_per_kwh, tariff.currency, 4)}/kWh
                      </option>
                    ))}
                  </select>
                </label>
              )}
            </div>
            {tariffError && <p className="mt-2 text-xs text-accent-amber">Published tariffs could not be listed. You can still record a payment or refresh the estimate.</p>}
            <p className="mt-3 text-xs text-text-dim">Location changes apply to this financial receipt. The operational charging record keeps its original GPS.</p>
          </details>
        )}
        <label className="block text-xs text-text-dim">
          {draft.mode === "estimate" ? "Reason for refresh (optional)" : "Correction reason"}
          <textarea className={inputClass + " mt-1"} rows={2} value={draft.note} required={draft.mode !== "estimate"}
            minLength={3} maxLength={255} onChange={(event) => update("note", event.target.value)} />
        </label>
        {confirmsReplacement && (
          <label className="flex items-start gap-2 text-sm">
            <input type="checkbox" required checked={draft.replace_manual} onChange={(event) => update("replace_manual", event.target.checked)} />
            Replace the prior decision with a new estimate.
          </label>
        )}
        <div className="flex flex-wrap gap-2">
          <button className={chargingButton}>
            {draft.mode === "manual" ? "Save payment correction" : draft.mode === "exclude" ? "Confirm exclusion" : "Refresh charging estimate"}
          </button>
          <button type="button" className={chargingButton} onClick={onClose}>Close review</button>
        </div>
      </fieldset>
    </form>
  );
}
