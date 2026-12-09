"use client";
import { useEffect, useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import { fetcher } from "@/lib/api";
import { financeRead } from "@/lib/finance-api";
import { inputClass, panelClass, useFinance } from "./FinanceWorkspace";

type Preference = { enabled: boolean; cadence: "daily" | "weekly"; provider_configured: boolean; recipient: string };
export function ReportSettings() {
  const { partnerId } = useFinance();
  const { user } = useAuth();
  const member = user?.role === "finance_partner";
  const [data, setData] = useState<Preference | null>(null), [error, setError] = useState(""), [busy, setBusy] = useState(false);
  useEffect(() => {
    const c = new AbortController();
    financeRead<Preference>(`/finance/reports/subscription?${new URLSearchParams({ partner_id: partnerId })}`, c.signal).then(r => { if (!c.signal.aborted) setData(r); }).catch(e => { if (!c.signal.aborted) setError(e.message); });
    return () => c.abort();
  }, [partnerId]);
  useEffect(() => { setData(null); setError(""); }, [partnerId]);
  return <details className={panelClass}><summary className="cursor-pointer font-medium">Automatic EMI email reports</summary>
    <p className="mt-3 text-sm text-text-dim">Finance members can receive a daily or weekly portfolio digest at their own approved account email. Downloads stay behind sign-in. Private driver goals and rewards are excluded.</p>
    {!member&&<p className="mt-3 text-sm">Administrator view: delivery status only. Each finance member manages their own email preference in this section after signing in. Viewing this panel does not subscribe anyone or send an email.</p>}
    {data&&<p role="status" className="mt-3 text-sm text-text-dim">{data.provider_configured ? "Email provider configured. Delivery also requires the scheduled report worker." : "Email delivery awaits provider and scheduled worker setup."}</p>}
    {data&&member&&<p className="mt-2 text-sm">Approved recipient: {data.recipient}</p>}
    {data && member && <form className="mt-3 flex flex-wrap items-end gap-3" onSubmit={async e => {
      e.preventDefault(); setBusy(true); setError("");
      const result = await fetcher<Preference>("/finance/reports/subscription", { method: "PUT", body: JSON.stringify({ partner_id: partnerId, enabled: data.enabled, cadence: data.cadence }), cacheTtlMs: 0 });
      if (result.success) setData(result.data); else setError(result.error || "Could not save email preference");
      setBusy(false);
    }}>
      <label className="flex min-h-11 items-center gap-2 text-sm"><input type="checkbox" checked={data.enabled} onChange={e => setData({ ...data, enabled: e.target.checked })}/>Email my portfolio digest</label>
      <label className="text-sm">Frequency<select className={inputClass} value={data.cadence} onChange={e => setData({ ...data, cadence: e.target.value as Preference["cadence"] })}><option value="daily">Daily</option><option value="weekly">Weekly</option></select></label>
      <button disabled={busy} className="min-h-11 rounded-lg border border-bg-border px-4 text-sm disabled:opacity-50">{busy ? "Saving…" : "Save email preference"}</button>
    </form>}
    {error && <p role="alert" className="mt-3 text-sm text-accent-amber">{error}</p>}
  </details>;
}
