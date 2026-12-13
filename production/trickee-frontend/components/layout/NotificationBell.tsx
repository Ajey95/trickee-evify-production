"use client";
import { useEffect, useId, useRef, useState } from "react";
import Link from "next/link";
import { Bell, RefreshCw, X } from "lucide-react";
import { api } from "@/lib/api";
import { financeRead } from "@/lib/finance-api";

type Notice = {
  id: string;
  title?: string;
  message: string;
  detail?: string;
  category?: string;
  href?: string;
};
export function NotificationBell({ partnerId }: { partnerId?: string }) {
  const [showAll, setShowAll] = useState(false);
  const [open, setOpen] = useState(false),
    [items, setItems] = useState<Notice[]>([]);
  const [error, setError] = useState(""),
    [loading, setLoading] = useState(false),
    [revision, refresh] = useState(0);
  const root = useRef<HTMLDivElement>(null),
    button = useRef<HTMLButtonElement>(null),
    id = useId();
  useEffect(() => {
    const c = new AbortController();
    setLoading(true);
    setError("");
    const read = partnerId
      ? financeRead<{ items: Notice[] }>(
          `/finance/attention?${new URLSearchParams({ partner_id: partnerId })}`,
          c.signal,
        ).then((r) => r.items)
      : api.alerts.list().then((r) => {
          if (!r.success) throw new Error(r.error || "Alerts unavailable");
          return r.data
            .filter((a) => !a.is_resolved)
            .map((a) => ({
              id: a.id,
              title: [a.vehicle_code, a.title].filter(Boolean).join(" · "),
              message: a.message,
              detail: a.suggested_action ? `Next: ${a.suggested_action}` : undefined,
              href: "/alerts",
            }));
        });
    read
      .then((r) => {
        if (!c.signal.aborted) setItems(r);
      })
      .catch((e) => {
        if (!c.signal.aborted) {
          setItems([]);
          setError(e.message);
        }
      })
      .finally(() => {
        if (!c.signal.aborted) setLoading(false);
      });
    return () => c.abort();
  }, [partnerId, revision]);
  useEffect(() => {
    const update = () => {
      if (document.visibilityState === "visible" && navigator.onLine)
        refresh((n) => n + 1);
    };
    const timer = setInterval(update, 60_000);
    window.addEventListener("online", update);
    document.addEventListener("visibilitychange", update);
    return () => {
      clearInterval(timer);
      window.removeEventListener("online", update);
      document.removeEventListener("visibilitychange", update);
    };
  }, []);
  useEffect(() => {
    if (!open) return;
    const outside = (event: PointerEvent) => {
      if (event.target instanceof Node && !root.current?.contains(event.target))
        setOpen(false);
    };
    document.addEventListener("pointerdown", outside);
    return () => document.removeEventListener("pointerdown", outside);
  }, [open]);
  const paymentItems = partnerId
    ? items.filter((i) => i.category === "payment")
    : items;
  const reviewItems = partnerId
    ? items.filter((i) => i.category !== "payment")
    : [];
  const visibleItems = showAll ? paymentItems : paymentItems.slice(0, 8);
  const badgeCount = partnerId ? paymentItems.length : items.length;
  return (
    <div
      ref={root}
      className="relative"
      onKeyDown={(e) => {
        if (e.key === "Escape") {
          setOpen(false);
          button.current?.focus();
        }
      }}
    >
      <button
        ref={button}
        type="button"
        aria-label={`Notifications${badgeCount ? `, ${badgeCount} need attention` : ""}`}
        aria-expanded={open}
        aria-controls={id}
        onClick={() => setOpen((v) => !v)}
        className="relative flex h-11 w-11 items-center justify-center rounded-lg border border-bg-border focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent-teal"
      >
        <Bell size={19} />
        {badgeCount > 0 && (
          <span
            aria-hidden="true"
            className="absolute -right-1 -top-1 rounded-full bg-accent-teal px-1.5 text-xs text-bg-primary"
          >
            {badgeCount > 99 ? "99+" : badgeCount}
          </span>
        )}
      </button>
      {open && (
        <section
          id={id}
          aria-label="Notifications"
          className="absolute right-0 top-14 z-50 max-h-[70vh] w-[min(22rem,calc(100vw-2rem))] overflow-y-auto rounded-xl border border-bg-border bg-bg-card p-4 shadow-2xl"
        >
          <div className="mb-3 flex items-center justify-between gap-2">
            <h2 className="font-semibold">Notifications</h2>
            <div className="flex">
              <button
                aria-label="Refresh notifications"
                disabled={loading}
                onClick={() => refresh((n) => n + 1)}
                className="p-3"
              >
                <RefreshCw size={16} />
              </button>
              <button
                aria-label="Close notifications"
                onClick={() => {
                  setOpen(false);
                  button.current?.focus();
                }}
                className="p-3"
              >
                <X size={16} />
              </button>
            </div>
          </div>
          {error ? (
            <p role="alert" className="text-sm text-accent-amber">
              {error}
            </p>
          ) : loading ? (
            <p role="status" className="text-sm">
              Checking notifications…
            </p>
          ) : paymentItems.length ? (
            <ul className="space-y-3">
              {visibleItems.map((item) => (
                <li
                  key={item.id}
                  className="border-b border-bg-border pb-3 text-sm"
                >
                  {item.href ? (
                    <Link
                      href={item.href}
                      onClick={() => setOpen(false)}
                      className="block"
                    >
                      {item.title && (
                        <strong className="mb-1 block">{item.title}</strong>
                      )}
                      <span>{item.message}</span>
                      {item.detail && (
                        <span className="mt-1 block text-xs text-text-dim">
                          {item.detail}
                        </span>
                      )}
                    </Link>
                  ) : (
                    item.message
                  )}
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-text-dim">
              {partnerId
                ? "No new finance alerts."
                : "No recorded notifications. This does not confirm vehicle safety."}
            </p>
          )}
          {paymentItems.length > 8 && (
            <button
              className="mt-3 text-sm underline"
              onClick={() => setShowAll((v) => !v)}
            >
              {showAll
                ? "Show fewer alerts"
                : `Show all ${paymentItems.length} alerts`}
            </button>
          )}
          {reviewItems.length > 0 && (
            <details className="mt-4 border-t border-bg-border pt-3">
              <summary className="cursor-pointer text-xs text-text-dim">
                Historical vehicle data reviews ({reviewItems.length})
              </summary>
              <ul className="mt-3 space-y-3 text-xs">
                {reviewItems.slice(0, 10).map((i) => (
                  <li key={i.id}>
                    {i.href ? (
                      <Link href={i.href} onClick={() => setOpen(false)}>
                        {i.message}
                      </Link>
                    ) : (
                      i.message
                    )}
                  </li>
                ))}
              </ul>
              <p className="mt-2 text-xs text-text-dim">
                Open the vehicle’s Data section for its full review list.
              </p>
            </details>
          )}
        </section>
      )}
    </div>
  );
}
