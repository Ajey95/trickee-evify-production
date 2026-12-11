"use client";
import React, { createContext, useContext, useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { RefreshCw, LogOut, CalendarDays } from "lucide-react";
import { useAuth } from "@/components/AuthProvider";
import { financeApi } from "@/lib/finance-api";
import type { FinancePartner } from "@/types/finance";
import { NotificationBell } from "@/components/layout/NotificationBell";
import { ReplayControls } from "./ReplayControls";
import "./finance-product.css";

export const inputClass = "f-input";
export const panelClass = "f-card";
type Selection = { partnerId: string; start: string; end: string };
type Workspace = Selection & {
  partner: FinancePartner | undefined;
  revision: number;
  query: string;
  asOf?: string;
};
const Context = createContext<Workspace>({
  partnerId: "",
  partner: undefined,
  start: "",
  end: "",
  revision: 0,
  query: "",
});
export const useFinance = () => useContext(Context);
export function FinanceWorkspace({ children }: { children: React.ReactNode }) {
  const { user, reauthorizing, signOut } = useAuth();
  const pathname = usePathname();
  const [partners, setPartners] = useState<FinancePartner[]>([]),
    [selection, select] = useState<Selection>({
      partnerId: "",
      start: "",
      end: "",
    });
  const [error, setError] = useState(""),
    [revision, refresh] = useState(0),
    [clock, setClock] = useState<{ partnerId: string; cutoff?: string } | null>(
      null,
    );
  const { partnerId, start, end } = selection;
  const partner = partners.find((p) => p.id === partnerId);
  const query = new URLSearchParams({
    partner_id: partnerId,
    start,
    end,
  }).toString();
  const choose = (next: Selection) => {
    select(next);
    const url = new URL(window.location.href);
    for (const [key, value] of Object.entries({
      partner_id: next.partnerId,
      start: next.start,
      end: next.end,
    })) {
      if (value) url.searchParams.set(key, value);
      else url.searchParams.delete(key);
    }
    window.history.replaceState(null, "", url);
  };
  useEffect(() => {
    const c = new AbortController();
    setPartners([]);
    select({ partnerId: "", start: "", end: "" });
    financeApi
      .partners(c.signal)
      .then((list) => {
        if (c.signal.aborted) return;
        setPartners(list);
        setError("");
        const params = new URLSearchParams(window.location.search);
        const chosen =
          list.find((p) => p.id === params.get("partner_id") && p.is_active) ||
          list.find((p) => p.id === "dealer-finance-demo" && p.is_active) ||
          list.find((p) => p.is_active && p.history) ||
          list.find((p) => p.is_active);
        select({
          partnerId: chosen?.id || "",
          start: params.get("start") || chosen?.history?.start || "",
          end: params.get("end") || chosen?.history?.end || "",
        });
      })
      .catch((e) => {
        if (!c.signal.aborted) setError(e.message);
      });
    return () => c.abort();
  }, [user?.id, reauthorizing]);
  useEffect(() => {
    const back = () => {
      const params = new URLSearchParams(window.location.search);
      const chosen =
        partners.find(
          (p) => p.id === params.get("partner_id") && p.is_active,
        ) ||
        partners.find((p) => p.id === "dealer-finance-demo") ||
        partners.find((p) => p.is_active && p.history) ||
        partners.find((p) => p.is_active);
      select({
        partnerId: chosen?.id || "",
        start: params.get("start") || chosen?.history?.start || "",
        end: params.get("end") || chosen?.history?.end || "",
      });
    };
    window.addEventListener("popstate", back);
    return () => window.removeEventListener("popstate", back);
  }, [partners]);
  useEffect(() => {
    const updated = () => refresh((n) => n + 1);
    const timer = setInterval(() => {
      if (document.visibilityState === "visible" && navigator.onLine) updated();
    }, 60000);
    window.addEventListener("trickee:finance-refresh", updated);
    return () => {
      clearInterval(timer);
      window.removeEventListener("trickee:finance-refresh", updated);
    };
  }, []);
  const nav = [
    ["/finance", "Portfolio"],
    ["/finance/attention", "Accounts"],
    ["/finance/earnings", "Earnings"],
    ["/finance/costs", "Costs"],
    ["/finance/soc5", "Battery forecast"],
    ["/finance/shared", "Shared plans"],
    ["/finance/recommendations", "Insurance"],
    ["/finance/reports", "Reports"],
  ];
  return (
    <Context.Provider
      value={{
        ...selection,
        partner,
        revision,
        query,
        asOf: clock?.partnerId === partnerId ? clock.cutoff : undefined,
      }}
    >
      <div className="finance-product">
        <header className="f-topbar">
          <Link href="/finance" className="f-logo">
            <i />
            TRICKEE<span>Finance</span>
          </Link>
          <nav aria-label="Finance navigation">
            {nav.map(([path, label]) => (
              <Link
                key={path}
                aria-current={
                  pathname === path ||
                  (path === "/finance" &&
                    (pathname.startsWith("/finance/oems/") ||
                      pathname.startsWith("/finance/assets/")))
                    ? "page"
                    : undefined
                }
                href={`${path}?${query}`}
              >
                {label}
              </Link>
            ))}
          </nav>
          <div className="f-top-actions">
            {partnerId && !reauthorizing && (
              <NotificationBell
                key={`${user?.id}:${partnerId}`}
                partnerId={partnerId}
              />
            )}
            <span className="f-avatar" title={user?.full_name}>
              {user?.full_name
                ?.split(" ")
                .map((s) => s[0])
                .slice(0, 2)
                .join("")}
            </span>
            <button
              className="f-icon"
              aria-label="Sign out"
              onClick={() => void signOut()}
            >
              <LogOut size={17} />
            </button>
          </div>
        </header>
        <main className="f-main">
          <div className="f-scopebar">
            <label className="sr-only" htmlFor="finance-company">
              Finance company
            </label>
            <select
              id="finance-company"
              className="f-company"
              value={partnerId}
              onChange={(e) => {
                const p = partners.find((p) => p.id === e.target.value);
                choose({
                  partnerId: e.target.value,
                  start: p?.history?.start || "",
                  end: p?.history?.end || "",
                });
              }}
            >
              <option value="">Select company</option>
              {partners.map((p) => (
                <option key={p.id} value={p.id} disabled={!p.is_active}>
                  {p.name}
                </option>
              ))}
            </select>
            {partnerId === "dealer-finance-demo" && (
              <span className="f-demo">Demo data</span>
            )}
            <div className="f-scope-right">
              <details className="f-range">
                <summary>
                  <CalendarDays size={15} />
                  Vehicle period
                </summary>
                <div className="f-range-popup">
                  <label>
                    From
                    <input
                      type="date"
                      className="f-input"
                      value={start.slice(0, 10)}
                      onChange={(e) =>
                        choose({ ...selection, start: e.target.value })
                      }
                    />
                  </label>
                  <label>
                    Through
                    <input
                      type="date"
                      className="f-input"
                      value={end.slice(0, 10)}
                      onChange={(e) =>
                        choose({ ...selection, end: e.target.value })
                      }
                    />
                  </label>
                </div>
              </details>
              <button
                className="f-icon"
                aria-label="Refresh finance data"
                onClick={() => refresh((n) => n + 1)}
              >
                <RefreshCw size={16} />
              </button>
            </div>
          </div>
          {pathname === "/finance/reports" &&
            partnerId &&
            user?.role === "trickee_admin" && (
              <details className="f-disclosure">
                <summary>History playback</summary>
                <ReplayControls
                  partnerId={partnerId}
                  controller={user.access_mode !== "read_only"}
                  changed={(state) => {
                    setClock({ partnerId, cutoff: state?.cutoff });
                    refresh((n) => n + 1);
                  }}
                />
              </details>
            )}
          {error ? (
            <div role="alert" className="f-card">
              Your finance workspace could not be loaded.
              <button
                className="f-button"
                onClick={() => window.location.reload()}
              >
                Try again
              </button>
            </div>
          ) : !partnerId || reauthorizing ? (
            <div role="status" className="f-loading">
              {!reauthorizing && partners.length === 0
                ? "No finance companies available for this account."
                : "Loading your finance workspace…"}
            </div>
          ) : (
            <React.Fragment key={`${user?.id}:${partnerId}`}>
              {partnerId === "dealer-finance-demo" && <aside className="f-card f-caption" aria-label="Data sources"><strong>Dataset-anchored demo</strong><span> · Vehicle activity anchors estimated trips and earnings; gaps stay explicit. Published vehicle, EMI and policy references are retained. Customer identities and repayment examples remain synthetic; forecasts do not verify income.</span></aside>}
              {children}
            </React.Fragment>
          )}
        </main>
      </div>
    </Context.Provider>
  );
}
export function EmptyChart({
  message = "No observations for this period",
}: {
  message?: string;
}) {
  return <div className="f-empty">{message}</div>;
}
