"use client";
import { useState } from "react";
import { economicsApi } from "@/lib/finance-economics";
import { inputClass, panelClass } from "@/components/finance/FinanceWorkspace";
import type { TripEconomics } from "@/types/finance-economics";

export function AdminTripAmountEditor({
  trip,
  partnerId,
  onSaved,
  onClose,
}: {
  trip: TripEconomics;
  partnerId: string;
  onSaved: () => void;
  onClose: () => void;
}) {
  const [amount, setAmount] = useState(
      trip.effective_payout == null ? "" : String(trip.effective_payout)
    ),
    [basis, setBasis] = useState("payout"),
    [fee, setFee] = useState(""),
    [reference, setReference] = useState(""),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const [actionId] = useState(() => crypto.randomUUID());
  const button =
    "rounded-lg border border-bg-border px-4 py-2.5 text-sm disabled:opacity-40";
  async function save() {
    setBusy(true);
    setError("");
    try {
      await economicsApi.write(
        `/economics/trips/${encodeURIComponent(trip.job_id)}/amount`,
        {
          partner_id: partnerId,
          asset_id: trip.asset_id,
          action_id: actionId,
          expected_revision: trip.revision,
          expected_bill_revision: trip.bill_revision,
          currency: trip.effective_currency,
          amount_basis: basis,
          amount,
          platform_fee: basis === "gross" && fee !== "" ? fee : null,
          source_reference: reference,
        }
      );
      onSaved();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not save correction");
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className={panelClass + " space-y-4"}>
      <div className="flex justify-between gap-4">
        <h3 className="font-semibold">
          Review trip amount · {trip.local_date}
        </h3>
        <button className={button} onClick={onClose}>
          Close
        </button>
      </div>
      <p className="text-xs text-text-dim">
        {trip.ride_reference || "Completed trip"} · {trip.effective_currency}.
        Previous entries and work-energy costs are retained. Enter a reference
        to the document you reviewed.
      </p>
      {error && (
        <p role="alert" className="text-sm text-accent-amber">
          {error}
        </p>
      )}
      <form
        className="grid gap-4 sm:grid-cols-2"
        onSubmit={(e) => {
          e.preventDefault();
          void save();
        }}
      >
        <label className="text-xs text-text-dim">
          Amount means
          <select
            className={inputClass + " mt-1"}
            value={basis}
            onChange={(e) => setBasis(e.target.value)}
          >
            <option value="payout">Driver payout after platform fees</option>
            <option value="gross">Customer fare before platform fees</option>
          </select>
        </label>
        <label className="text-xs text-text-dim">
          Reviewed amount
          <input
            required
            type="number"
            min="0"
            step=".01"
            className={inputClass + " mt-1"}
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
          />
        </label>
        {basis === "gross" && (
          <>
            <label className="text-xs text-text-dim">
              Platform fee, if known
              <input
                type="number"
                min="0"
                step=".01"
                className={inputClass + " mt-1"}
                value={fee}
                onChange={(e) => setFee(e.target.value)}
              />
            </label>
            <span className="text-xs text-text-dim">
              An unknown fee keeps payout unavailable.
            </span>
          </>
        )}
        <label className="text-xs text-text-dim sm:col-span-2">
          Bill or settlement reference
          <input
            required
            maxLength={255}
            className={inputClass + " mt-1"}
            value={reference}
            onChange={(e) => setReference(e.target.value)}
          />
        </label>
        <button
          disabled={busy || !reference.trim() || amount === ""}
          className={button}
        >
          Save documented amount
        </button>
      </form>
    </section>
  );
}
