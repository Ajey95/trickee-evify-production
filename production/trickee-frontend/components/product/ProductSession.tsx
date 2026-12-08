"use client";
import React, {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { useAuth } from "@/components/AuthProvider";
import { readAccessToken } from "@/lib/auth-storage";
import { resolveBrowserBackendUrl } from "@/lib/backend-url.mjs";
import { isReadOnlyAccount } from "@/lib/account-access.mjs";
import { CommandBook } from "@/product/model";
import { privateClient } from "@/product/session";
import {
  UIContext,
  ClientContext,
  useRead,
  Notice,
  type UI,
} from "@/product/ui";
import { DriverProduct, type Destination } from "@/product/Driver";
import type { User } from "@/types";

const classes =
  "rounded-lg border border-bg-border bg-bg-primary px-3 py-2 text-sm text-text-primary focus-visible:outline-accent-teal";
const controls: UI = {
  Section: ({ title, children }) => (
    <section className="min-w-0 space-y-3 rounded-xl border border-bg-border bg-bg-card p-4">
      {title && (
        <h2 className="text-lg font-semibold text-text-primary">{title}</h2>
      )}
      {children}
    </section>
  ),
  Text: ({ children }) => (
    <p className="break-words text-sm text-text-dim [overflow-wrap:anywhere]">
      {children}
    </p>
  ),
  Status: ({ children }) =>
    children ? (
      <p
        role="status"
        aria-live="polite"
        className="whitespace-pre-line text-sm text-accent-amber"
      >
        {children}
      </p>
    ) : null,
  Field: ({ label, value, onChange, kind, secret }) => (
    <label className="block max-w-xl space-y-1 text-sm text-text-dim">
      <span>{label}</span>
      <input
        className={classes + " block w-full"}
        type={secret ? "password" : kind === "date" ? "date" : "text"}
        autoComplete="off"
        inputMode={
          kind === "integer"
            ? "numeric"
            : kind === "decimal"
            ? "decimal"
            : undefined
        }
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
    </label>
  ),
  Choose: ({ label, value, options, onChange }) => (
    <label className="block max-w-xl space-y-1 text-sm text-text-dim">
      <span>{label}</span>
      <select
        aria-label={label}
        className={classes + " block w-full"}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      >
        {options.map((o) => (
          <option key={o} value={o}>
            {o.replaceAll("_", " ")}
          </option>
        ))}
      </select>
    </label>
  ),
  Check: ({ label, value, onChange }) => (
    <label className="flex items-center gap-2 text-sm text-text-primary">
      <input
        type="checkbox"
        checked={value}
        onChange={(e) => onChange(e.target.checked)}
      />
      {label}
    </label>
  ),
  Button: ({ label, onPress, disabled }) => (
    <button
      type="button"
      className={
        classes +
        " me-2 font-medium hover:border-accent-teal disabled:opacity-50"
      }
      disabled={disabled}
      onClick={onPress}
    >
      {label}
    </button>
  ),
};
function saveCsv(text: string) {
  const url = URL.createObjectURL(
    new Blob([text], { type: "text/csv;charset=utf-8" })
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = "programme-carbon.csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function ValidateAccount({
  user,
  children,
}: {
  user: User;
  children: React.ReactNode;
}) {
  const read = useRead<User>("/auth/me");
  if (
    read.data &&
    (read.data.id !== user.id ||
      read.data.role !== user.role ||
      read.data.driver_id !== user.driver_id)
  )
    return (
      <p role="alert">Account or assignment changed. Reopen the workspace.</p>
    );
  return read.data ? <>{children}</> : <Notice read={read} />;
}
function Session({
  user,
  children,
}: {
  user: User;
  children: React.ReactNode;
}) {
  const [epoch, bump] = useState(0),
    [commands] = useState(() => new CommandBook());
  const alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    const changed = () => bump((v) => v + 1);
    document.addEventListener("visibilitychange", changed);
    for (const e of ["storage", "offline", "online", "pageshow"])
      window.addEventListener(e, changed);
    return () => {
      alive.current = false;
      commands.clear();
      document.removeEventListener("visibilitychange", changed);
      for (const e of ["storage", "offline", "online", "pageshow"])
        window.removeEventListener(e, changed);
    };
  }, [commands]);
  const token = readAccessToken() || "",
    base = resolveBrowserBackendUrl(
      process.env.NODE_ENV,
      process.env.NEXT_PUBLIC_BACKEND_URL
    );
  const active = useCallback(
    () =>
      alive.current &&
      navigator.onLine &&
      document.visibilityState !== "hidden" &&
      Boolean(token) &&
      readAccessToken() === token,
    [token]
  );
  const client = useMemo(
    () =>
      privateClient({
        base,
        account: user.id,
        token,
        active,
        exportCsv: saveCsv,
        commands,
        readOnly: isReadOnlyAccount(user),
      }),
    [user, token, base, active, commands]
  );
  if (!token)
    return (
      <p role="alert">
        Your session has expired. Sign in to reopen private records.
      </p>
    );
  if (!active())
    return (
      <p role="status">
        Reconnect and return to this page to load private records.
      </p>
    );
  return (
    <UIContext.Provider value={controls}>
      <ClientContext.Provider value={client}>
        <ValidateAccount key={epoch} user={user}>
          {children}
        </ValidateAccount>
      </ClientContext.Provider>
    </UIContext.Provider>
  );
}
export function ProductSession({
  roles,
  children,
}: {
  roles: string[];
  children: React.ReactNode;
}) {
  const { status, user } = useAuth();
  if (status === "loading") return <p role="status">Checking account…</p>;
  if (status !== "authenticated" || !user || !roles.includes(user.role))
    return <p role="alert">This account cannot access this workspace.</p>;
  return (
    <Session
      key={JSON.stringify([user.id, user.role, user.driver_id])}
      user={user}
    >
      {children}
    </Session>
  );
}
export function DriverPage({ destination }: { destination: Destination }) {
  return (
    <ProductSession roles={["driver"]}>
      <DriverProduct destination={destination} />
    </ProductSession>
  );
}
