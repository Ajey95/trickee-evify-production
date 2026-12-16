"use client";

import { useEffect, useState, useRef } from "react";
import { Activity, X } from "lucide-react";
import { fetcher } from "@/lib/api";
import { ROLE_ROUTES } from "@/lib/roles";

type Usage = Record<string, { visits: number; seconds: number }>;
type Summary = {
  online: boolean; last_login: string | null; last_active: string | null;
  active_seconds: number; dashboards: Usage;
  sessions: Array<{
    login: string; end: string | null; device: string; duration: number;
    state: string; dashboard: string | null; active: number; usage: Usage;
  }>;
};

const nameFor = (key: string) => ROLE_ROUTES.find(route => route.href === "/" + key)?.label ?? key;
const date = (value: string | null) => value ? new Date(value).toLocaleString("en-IN", {
  timeZone: "Asia/Kolkata", day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit",
}) : "No activity yet";
function duration(seconds: number) {
  if (seconds < 60) return seconds + "s";
  if (seconds < 3600) return Math.floor(seconds / 60) + "m " + seconds % 60 + "s";
  return Math.floor(seconds / 3600) + "h " + Math.floor(seconds / 60) % 60 + "m";
}

function Breakdown({ usage }: { usage: Usage }) {
  return <ul className="divide-y divide-bg-border">
    {Object.entries(usage).sort(([, a], [, b]) => b.seconds - a.seconds).map(([key, value]) =>
      <li className="flex flex-wrap items-center gap-3 py-2" key={key}>
        <span className="mr-auto">{nameFor(key)}</span>
        <span className="text-text-dim">{value.visits} {value.visits === 1 ? "visit" : "visits"}</span>
        <strong className="min-w-16 text-right tabular-nums">{duration(value.seconds)}</strong>
      </li>)}
  </ul>;
}

export function UserActivity({ id, email }: { id: string; email: string }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [open, setOpen] = useState(false);
  const [data, setData] = useState<Summary>();
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    async function load() {
      const result = await fetcher<Summary>("/admin/users/" + encodeURIComponent(id) + "/activity",
        { cacheTtlMs: 0, cache: "no-store", signal: controller.signal });
      if (controller.signal.aborted) return;
      setData(result.success ? result.data : undefined);
      setError(result.success ? "" : result.error || "Activity unavailable");
    }
    void load();
    const timer = window.setInterval(load, 30000);
    return () => { controller.abort(); window.clearInterval(timer); };
  }, [open, id, revision]);

  return <>
    <button type="button" aria-label={"View activity for " + email}
      className="mt-2 inline-flex items-center gap-1.5 text-xs font-semibold text-accent-teal hover:underline"
      onClick={() => { setOpen(true); dialog.current?.showModal(); }}>
      <Activity size={14} /> View activity
    </button>
    <dialog ref={dialog} aria-label={"User activity for " + email}
      onClose={() => { setOpen(false); setData(undefined); setError(""); }}
      className="m-auto max-h-[85dvh] w-[min(640px,94vw)] overflow-auto rounded-2xl border border-bg-border bg-bg-primary p-0 text-left text-sm whitespace-normal text-text-primary shadow-2xl backdrop:bg-black/60">
      <div className="sticky top-0 flex items-center justify-between gap-2 border-b border-bg-border bg-bg-primary p-5">
        <div className="min-w-0"><h2 className="text-lg font-bold">User activity</h2>
          <p className="break-all text-text-dim">{email}</p></div>
        <button type="button" aria-label="Close activity" className="rounded-lg border border-bg-border p-2"
          onClick={() => dialog.current?.close()}><X size={18} /></button>
      </div>
      <div className="space-y-5 p-5">
        {error ? <p role="alert">{error} <button type="button" className="underline" onClick={() => setRevision(n => n + 1)}>Retry</button></p>
          : !data ? <p role="status">Loading activity…</p>
          : !data.last_login ? <p>No sign-ins recorded since tracking began.</p> : <>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <strong className={data.online ? "text-accent-teal" : "text-text-dim"}>{data.online ? "Online" : "Offline"}</strong>
            <span className="text-xs text-text-dim">IST · Updates every 30 seconds</span>
          </div>
          <dl className="grid gap-2 sm:grid-cols-2">
            {[["Last login", date(data.last_login)], ["Last active", date(data.last_active)],
              ["Total active time", duration(data.active_seconds)],
              ["Current dashboard", data.sessions.filter(s => s.dashboard).map(s => nameFor(s.dashboard!)).join(", ") || "—"]]
              .map(([label, value]) => <div className="rounded-xl border border-bg-border p-3" key={label}>
                <dt className="text-xs text-text-dim">{label}</dt><dd className="mt-1 font-semibold">{value}</dd>
              </div>)}
          </dl>
          <section><h3 className="font-bold">Dashboard visits</h3>
            {Object.keys(data.dashboards).length ? <Breakdown usage={data.dashboards} /> : <p>No visits recorded.</p>}
            <p className="mt-2 text-xs text-text-dim">Active time estimates focused use across devices. Tracking pauses after a minute without interaction. Session length includes idle time.</p>
          </section>
          <section><h3 className="mb-2 font-bold">Recent sign-ins</h3>
            {data.sessions.map((s, i) => <details className="border-t border-bg-border py-3" key={s.login + i}>
              <summary className="cursor-pointer">{s.device} · {s.state} · {date(s.login)} · {duration(s.duration)}</summary>
              <p className="my-2 text-text-dim">Session {duration(s.duration)} · Active {duration(s.active)}</p>
              <p>{s.end ? "Ended " + date(s.end) : "Still signed in"}</p>
              <Breakdown usage={s.usage} />
            </details>)}
          </section>
        </>}
      </div>
    </dialog>
  </>;
}
