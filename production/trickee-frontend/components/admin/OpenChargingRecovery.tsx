"use client";

import { useRef, useState } from "react";
import { fetcher } from "@/lib/api";

export type OpenChargingStart = {
  id: string; user_id: string; driver_id: string; vehicle_id: string | null;
  started_at: string; charger_name: string | null; lat: number | null; lng: number | null;
};

export function OpenChargingRecovery({
  session, driver, owner, vehicle, readOnly, onCancelled,
}: {
  session: OpenChargingStart; driver: string; owner: string; vehicle: string;
  readOnly: boolean; onCancelled: () => void;
}) {
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const submitting = useRef(false);
  const last = useRef<{ reason: string; action_id: string } | null>(null);
  const text = reason.trim();
  const valid = text.length >= 3 && /[\p{L}\p{N}]/u.test(text);
  async function cancel() {
    if (readOnly || submitting.current || !valid) return;
    submitting.current = true;
    setBusy(true);
    setError("");
    try {
      if (last.current?.reason !== text) last.current = { reason: text, action_id: crypto.randomUUID() };
      const result = await fetcher(`/admin/charging/${encodeURIComponent(session.id)}/cancel`, {
        method: "POST", body: JSON.stringify(last.current),
      });
      if (result.success) onCancelled();
      else setError(result.error || "Unable to cancel this charging start.");
    } finally {
      submitting.current = false;
      setBusy(false);
    }
  }
  const started = /(?:Z|[+-]\d\d:\d\d)$/i.test(session.started_at) ? session.started_at : session.started_at + "Z";
  return <details className="rounded-lg border border-bg-border p-3">
    <summary className="cursor-pointer text-sm font-medium">{vehicle} · {driver} · {new Date(started).toLocaleString()}</summary>
    <p className="mt-2 break-words text-sm">Original account: {owner}</p>
    <p className="break-words text-sm">Station: {session.charger_name || (session.lat != null && session.lng != null ? `${session.lat}, ${session.lng}` : "Location unavailable")}</p>
    {!readOnly && <form className="mt-3 space-y-2" onSubmit={event => { event.preventDefault(); void cancel(); }}>
      <p className="text-sm text-text-dim">Cancel an abandoned start to release the driver and vehicle. Cancellation records your reason and creates no purchase.</p>
      <label className="block text-sm">Reason for cancellation
        <input required maxLength={255} value={reason} onChange={event => setReason(event.target.value)} disabled={busy}
          className="mt-1 block w-full rounded-md border border-bg-border bg-bg-primary p-2" />
      </label>
      <button disabled={!valid || busy} className="rounded-md border border-bg-border px-3 py-2 text-sm disabled:opacity-50">
        {busy ? "Cancelling…" : "Cancel abandoned start"}
      </button>
    </form>}
    {error && <p role="alert" className="mt-2 text-sm text-accent-red">{error}</p>}
  </details>;
}
