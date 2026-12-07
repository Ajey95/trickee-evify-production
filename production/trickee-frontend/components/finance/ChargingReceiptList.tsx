"use client";

import { useState } from "react";
import { AdminChargingCorrection } from "@/components/admin/AdminChargingCorrection";
import {
  canCorrectCharging, chargingEnergySource, chargingInvestigation, chargingLocationLabel, chargingStatusLabels, httpsLink,
} from "@/lib/finance-charging";
import { moneyText } from "@/lib/finance-economics";
import type { ChargingCost } from "@/types/finance-charging";
import type { DailyEconomics } from "@/types/finance-economics";
import { chargingButton } from "./ChargingField";
import { panelClass } from "./FinanceWorkspace";

function ChargingReceipt({ receipt, driver }: { receipt: ChargingCost; driver?: string }) {
  const location = receipt.location;
  const links = chargingInvestigation(location);
  const source = httpsLink(receipt.source_url);
  const sourceLabel = {
    manual: "Manual payment record",
    reviewed_tariff: "Reviewed operator tariff",
    google_search: "Google source investigation",
    pending: "Estimate pending",
    unavailable: "No eligible price source",
  }[receipt.source];
  const metrics = [
    ["Purchased energy", receipt.energy_kwh == null ? "Unavailable" : `${receipt.energy_kwh} kWh`],
    ["Energy source", chargingEnergySource(receipt.energy_source)],
    ["Tariff per kWh", moneyText(receipt.unit_price_per_kwh, receipt.currency, 4)],
    ["Fixed session fee", moneyText(receipt.session_fee, receipt.currency)],
    ["Charging efficiency", receipt.charging_efficiency == null ? "Unavailable" : `${Number((receipt.charging_efficiency * 100).toFixed(4))}%`],
    ["Amount source", sourceLabel],
    ["Original automatic estimate", moneyText(receipt.estimated_amount, receipt.estimated_currency ?? receipt.currency)],
  ];
  return (
    <>
      <div className="grid gap-2 sm:grid-cols-[minmax(0,1fr)_auto]">
        <div>
          <p className="break-words font-medium">{chargingLocationLabel(location)}</p>
          <p className="mt-1 break-words text-xs text-text-dim">
            {[receipt.local_date, driver, location.station_name ? location.area : null].filter(Boolean).join(" · ")}
          </p>
        </div>
        <div className="sm:text-right">
          <p className="font-semibold">{receipt.status === "excluded" ? "Excluded" : moneyText(receipt.amount, receipt.currency)}</p>
          <p className="text-xs text-text-dim">{chargingStatusLabels[receipt.status]}</p>
        </div>
      </div>
      <details className="mt-3 border-t border-bg-border pt-3">
        <summary className="cursor-pointer text-sm">Cost and source details</summary>
        <dl className="mt-3 grid grid-cols-2 gap-3 text-sm lg:grid-cols-4">
          {metrics.map(([label, value]) => (
            <div key={label} className="min-w-0">
              <dt className="text-xs text-text-dim">{label}</dt>
              <dd className="mt-1 break-words">{value}</dd>
            </div>
          ))}
        </dl>
        {location.latitude != null && location.longitude != null && location.station_name && (
          <p className="mt-3 text-xs text-text-dim">Financial coordinates {location.latitude}, {location.longitude}</p>
        )}
        <div className="mt-3 flex flex-wrap gap-x-4 gap-y-2 text-sm text-accent-teal">
          {source && (
            <a className="underline-offset-2 hover:underline" href={source} target="_blank" rel="noopener noreferrer">
              {receipt.status === "manual" ? "Current pricing evidence" : "Pricing evidence"}{receipt.source_checked_on ? ` · reviewed ${receipt.source_checked_on}` : ""}
            </a>
          )}
          {links.maps && <a className="underline-offset-2 hover:underline" href={links.maps} target="_blank" rel="noopener noreferrer">Open location in Maps</a>}
          {links.search && <a className="underline-offset-2 hover:underline" href={links.search} target="_blank" rel="noopener noreferrer">Look up operator rates</a>}
        </div>
        {receipt.source_quote && <p className="mt-2 break-words text-xs text-text-dim">{receipt.source_quote}</p>}
      </details>
      {(receipt.correction_note || receipt.reason || receipt.linked_expense_id) && (
        <div className="mt-3 space-y-1 text-xs text-text-dim">
          {receipt.correction_note && <p className="break-words">Correction reason · {receipt.correction_note}</p>}
          {receipt.reason && receipt.reason !== receipt.correction_note && <p className="break-words">{receipt.reason}</p>}
          {receipt.linked_expense_id && <p>Linked to a recorded charging payment.</p>}
        </div>
      )}
    </>
  );
}

export function ChargingReceiptList({
  sessions,
  rows,
  role,
  partnerId,
  onSaved,
  onReviewPayment,
}: {
  sessions: ChargingCost[];
  rows: DailyEconomics[];
  role: string | undefined;
  partnerId: string;
  onSaved: () => void;
  onReviewPayment: (row: DailyEconomics, entryId: string) => void;
}) {
  const [editing, setEditing] = useState<string | null>(null);
  const [notice, setNotice] = useState("");
  const days = new Map(rows.map((row) => [JSON.stringify([row.asset_id, row.date, row.owner_key, row.currency]), row]));

  return (
    <section className={panelClass + " space-y-4"}>
      <h3 className="font-semibold">Charging sessions and cost sources</h3>
      {notice && <p className="text-sm text-accent-teal" role="status">{notice}</p>}
      {sessions.length === 0 && <p className="text-sm text-text-dim">No charging receipts for this asset, period and currency.</p>}
      {sessions.map((receipt) => {
        const row = days.get(JSON.stringify([receipt.asset_id, receipt.local_date, receipt.owner_key, receipt.currency]));
        const entry = receipt.linked_expense_id;
        const paymentAction = entry && row?.expenses.some((expense) => expense.entry_id === entry)
          ? () => onReviewPayment(row, entry) : undefined;
        return (
          <article key={receipt.session_id} className="rounded-xl border border-bg-border p-4 text-sm">
            <ChargingReceipt receipt={receipt} driver={row?.driver_reference} />
            {canCorrectCharging(role, receipt) && (
              editing === receipt.session_id ? (
                <AdminChargingCorrection
                  key={`${receipt.session_id}:${receipt.revision}`}
                  partnerId={partnerId} role={role} receipt={receipt}
                  onSaved={() => {
                    setEditing(null);
                    setNotice("Charging receipt updated.");
                    onSaved();
                  }}
                  onReviewPayment={paymentAction}
                  onReload={onSaved}
                  onClose={() => setEditing(null)}
                />
              ) : (
                <button className={chargingButton + " mt-3"} type="button" onClick={() => {
                  setEditing(receipt.session_id);
                  setNotice("");
                }}>Review charging cost</button>
              )
            )}
          </article>
        );
      })}
    </section>
  );
}
