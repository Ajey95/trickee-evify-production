"use client";

import { useEffect, useState, useRef } from "react";
import { Activity, X } from "lucide-react";
import { fetcher } from "@/lib/api";
import { ROLE_ROUTES } from "@/lib/roles";

type Usage = Record<string, { visits: number; seconds: number }>;
type Summary = {
  visits: Array<{ page: string; start: string; current: boolean; seconds: number }>;
  online: boolean; last_login: string | null; last_active: string | null;
  active_seconds: number; dashboards: Usage;
  sessions: Array<{
    login: string; end: string | null; device: string; duration: number;
    state: string; dashboard: string | null; active: number; usage: Usage;
  }>;
};

const pages: Record<string, string> = {
  "vehicle/detail": "Vehicle details", "finance/assets": "Finance / Vehicle",
  "finance/oems": "Finance / Manufacturer", "finance/soc5": "Finance / SOC forecast",
  admin: "Admin Console",
};
const nameFor = (key: string) => pages[key] ?? (key.startsWith("finance/")
  ? "Finance / " + key[8].toUpperCase() + key.slice(9)
  : ROLE_ROUTES.find(route => route.href === "/" + key)?.label ?? key);
const date = (value: string | null) => value ? new Date(value).toLocaleString("en-IN", {
  timeZone: "Asia/Kolkata", day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", second: "2-digit",
}) : "No activity yet";
function duration(seconds: number) {
  if (seconds < 60) return seconds + "s";
  if (seconds < 3600) return Math.floor(seconds / 60) + "m " + seconds % 60 + "s";
  return Math.floor(seconds / 3600) + "h " + Math.floor(seconds / 60) % 60 + "m";
}

function Breakdown({ usage, active = [], tick = 0 }: { usage: Usage; active?: (string | null)[]; tick?: number }) {
  return <ul className="divide-y divide-bg-border">
    {Object.entries(usage).sort(([, a], [, b]) => b.seconds - a.seconds).map(([key, value]) =>
      <li className="flex flex-wrap items-center gap-3 py-2" key={key}>
        <span className="mr-auto">{nameFor(key)}</span>
        <span className="text-text-dim">{value.visits} {value.visits === 1 ? "visit" : "visits"}</span>
        <strong className="min-w-16 text-right tabular-nums">{duration(value.seconds + tick * active.filter(page => page === key).length)}</strong>
      </li>)}
  </ul>;
}

export function UserActivity({ id, email }: { id: string; email: string }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [open, setOpen] = useState(false);
  const { data, error, retry, tick } = useLive<Summary>(open ? "/admin/users/" + encodeURIComponent(id) + "/activity" : "");
  const current = data?.sessions.filter(s => s.dashboard) ?? [];

  return <>
    <button type="button" aria-label={"View activity for " + email}
      className="mt-2 inline-flex items-center gap-1.5 text-xs font-semibold text-accent-teal hover:underline"
      onClick={() => { setOpen(true); dialog.current?.showModal(); }}>
      <Activity size={14} /> View activity
    </button>
    <dialog ref={dialog} aria-label={"User activity for " + email}
      onClose={() => { setOpen(false); }}
      className="m-auto max-h-[85dvh] w-[min(640px,94vw)] overflow-auto rounded-2xl border border-bg-border bg-bg-primary p-0 text-left text-sm whitespace-normal text-text-primary shadow-2xl backdrop:bg-black/60">
      <div className="sticky top-0 flex items-center justify-between gap-2 border-b border-bg-border bg-bg-primary p-5">
        <div className="min-w-0"><h2 className="text-lg font-bold">User activity</h2>
          <p className="break-all text-text-dim">{email}</p></div>
        <button type="button" aria-label="Close activity" className="rounded-lg border border-bg-border p-2"
          onClick={() => dialog.current?.close()}><X size={18} /></button>
      </div>
      <div className="space-y-5 p-5">
        {error ? <p role="alert">{error} <button type="button" className="underline" onClick={retry}>Retry</button></p>
          : !data ? <p role="status">Loading activity…</p>
          : !data.last_login ? <p>No sign-ins recorded since tracking began.</p> : <>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <strong className={data.online ? "text-accent-teal" : "text-text-dim"}>{data.online ? "Online" : "Offline"}</strong>
            <span className="text-xs text-text-dim">IST · Updates every 3 seconds</span>
          </div>
          <dl className="grid gap-2 sm:grid-cols-2">
            {[["Last login", date(data.last_login)], ["Last active", date(data.last_active)],
              ["Latest session (hh:mm:ss)", data.sessions.length ? clock(data.sessions[0].duration + (data.sessions[0].end ? 0 : tick)) : "—"],
              ["Total active time", duration(data.active_seconds + current.length * tick)],
              ["Current page", Array.from(new Set(current.map(s => nameFor(s.dashboard!)))).join(", ") || "—"]]
              .map(([label, value]) => <div className="rounded-xl border border-bg-border p-3" key={label}>
                <dt className="text-xs text-text-dim">{label}</dt><dd className="mt-1 font-semibold">{value}</dd>
              </div>)}
          </dl>
          <section><h3 className="font-bold">Time by page</h3>
            {Object.keys(data.dashboards).length ? <Breakdown usage={data.dashboards} tick={tick} active={current.map(s => s.dashboard)} /> : <p>No visits recorded.</p>}
            <p className="mt-2 text-xs text-text-dim">Active time estimates focused use across devices. Tracking pauses after a minute without interaction. Session length includes idle time.</p>
          </section>
          <section><h3 className="mb-2 font-bold">Recent page visits</h3>
            <ol className="max-h-56 overflow-auto">
              {data.visits?.map((v, i) => <li key={v.start + v.page + i} className="flex items-center justify-between gap-2 border-t border-bg-border py-2">
                <div>{nameFor(v.page)} {v.current && <span className="text-accent-teal">· Now</span>}
                  <p className="text-xs text-text-dim">{date(v.start)}</p></div>
                <strong className="tabular-nums">{duration(v.seconds + (v.current ? tick : 0))}</strong>
              </li>)}
            </ol>
            {!data.visits?.length && <p>No individual visits recorded yet.</p>}
          </section>
          <section><h3 className="mb-2 font-bold">Recent sign-ins</h3>
            {data.sessions.map((s, i) => <details className="border-t border-bg-border py-3" key={s.login + i}>
              <summary className="cursor-pointer">{s.device} · {s.state} · {date(s.login)} · {clock(s.duration + (s.end ? 0 : tick))}</summary>
              <p className="my-2 text-text-dim">Session {clock(s.duration + (s.end ? 0 : tick))} · Active {duration(s.active + (s.dashboard ? tick : 0))}</p>
              <p>{s.end ? "Ended " + date(s.end) : "Still signed in"}</p>
              <Breakdown usage={s.usage} active={[s.dashboard]} tick={tick} />
            </details>)}
          </section>
        </>}
      </div>
    </dialog>
  </>;
}

function clock(seconds: number) {
  return [Math.floor(seconds / 3600), Math.floor(seconds / 60) % 60, seconds % 60]
    .map(n => String(n).padStart(2, "0")).join(":");
}

function useLive<T>(path: string) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    let next: number;
    let received = Date.now();
    async function load() {
      try {
        const result = await fetcher<T>(path, {
          cacheTtlMs: 0, cache: "no-store", signal: controller.signal, timeoutMs: 8000,
        });
        if (controller.signal.aborted) return;
        if (!result.success) {
          setData(undefined);
          setError(result.error || "Activity unavailable. Reconnecting...");
          next = window.setTimeout(load, 3000);
          return;
        }
        received = Date.now();
        setTick(0);
        setData(result.data);
        setError("");
      } catch {
        if (controller.signal.aborted) return;
        setData(undefined);
        setError("Activity unavailable. Reconnecting…");
      }
      next = window.setTimeout(load, 3000);
    }
    void load();
    const timer = window.setInterval(() => setTick(Math.floor((Date.now() - received) / 1000)), 1000);
    return () => {
      controller.abort();
      window.clearTimeout(next);
      window.clearInterval(timer);
      setData(undefined);
      setError("");
    };
  }, [path, revision]);
  return { data, error, tick, retry: () => setRevision(n => n + 1) };
}

type Account = {
  id: string; email: string; last_active: string | null;
  sessions: Omit<Summary["sessions"][number], "active" | "usage">[];
};

const online = (user: Account) => user.sessions.some(s => s.state === "online");

export function LiveActivity() {
  const { data, error, tick, retry } = useLive<Account[]>("/admin/activity");
  const [search, setSearch] = useState("");
  const count = data?.filter(online).length ?? 0;
  const users = data?.filter(u => u.email.toLowerCase().includes(search.trim().toLowerCase()))
    .sort((a, b) => Number(online(b)) - Number(online(a)));
  return <section aria-label="Live user activity" className="rounded-2xl border border-bg-border bg-bg-card p-5 text-sm">
    <div className="flex flex-wrap items-center justify-between gap-4">
      <div>
        <h2 className="flex items-center gap-2 text-lg font-bold"><Activity className="text-accent-teal" size={20} />Live user activity</h2>
        <p className="mt-1 text-xs text-text-dim">
          {data && <strong className="text-accent-teal">{count} online · {data.length} users · </strong>}
          IST · Updates every 3 seconds
        </p>
      </div>
      <input type="search" placeholder="Search by email" aria-label="Search activity by email"
        className="w-full rounded-lg border border-bg-border bg-bg-primary px-3 py-2 sm:w-64"
        value={search} onChange={e => setSearch(e.target.value)} />
    </div>
    {error ? <p role="alert">{error} <button onClick={retry} className="underline">Retry</button></p>
      : !users ? <p role="status">Loading activity…</p>
      : !users.length ? <p className="mt-4">No matching users.</p>
      : <div className="mt-4 max-h-96 overflow-auto">
        <table className="w-full whitespace-nowrap text-left">
          <thead className="sticky top-0 bg-bg-primary text-xs text-text-dim"><tr>
            {["User", "Status", "Last login", "Session (hh:mm:ss)", "Current page", "Details"].map(h =>
              <th className="px-3 py-3" scope="col" key={h}>{h}</th>)}
          </tr></thead>
          <tbody>{users.map(u => {
            const current = u.sessions.filter(s => s.dashboard);
            const session = u.sessions[0];
            return <tr className="border-b border-bg-border" key={u.id}>
              <th scope="row" className="px-3 py-4 font-medium">{u.email}</th>
              <td className="px-3">{online(u) ? <strong className="text-accent-teal">● Online</strong> : <span className="text-text-dim">Offline</span>}</td>
              <td className="px-3">{session ? date(session.login) : "Never"}</td>
              <td className="px-3 tabular-nums">{session ? clock(session.duration + (session.end ? 0 : tick)) : "—"}
                {session && session.state !== "online" && <span className="ml-2 text-xs text-text-dim">{session.end ? "Ended" : "Idle"}</span>}</td>
              <td className="px-3">{Array.from(new Set(current.map(s => nameFor(s.dashboard!)))).join(", ") || "—"}</td>
              <td className="px-3"><UserActivity id={u.id} email={u.email} /></td>
            </tr>;
          })}</tbody>
        </table>
      </div>}
    <p className="mt-3 text-xs text-text-dim">Session time includes idle time. Open user activity for focused time on each page and sign-in history.</p>
  </section>;
}
