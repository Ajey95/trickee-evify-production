"use client";
import React, { memo, useEffect, useMemo, useRef, useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import { readAccessToken } from "@/lib/auth-storage";
import { resolveBrowserBackendUrl } from "@/lib/backend-url.mjs";
import { isReadOnlyAccount } from "@/lib/account-access.mjs";
import {
  usePrivateWorkspace,
  workspaceIdentity,
} from "@/product/usePrivateWorkspace";
import { UIContext, ClientContext, type UI } from "@/product/ui";
import { DriverProduct, type Destination } from "@/product/Driver";
import type { User } from "@/types";
import { FinancialBars } from "./FinancialBars";

const classes =
  "rounded-lg border border-bg-border bg-bg-primary px-3 py-2 text-sm text-text-primary focus-visible:outline-accent-teal";
const controls: UI = {
  Bars: FinancialBars,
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
function saveCsv(text: string, filename="trickee-monthly-carbon.csv") {
  const url = URL.createObjectURL(
    new Blob([text], { type: "text/csv;charset=utf-8" })
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
const RetainedTree = memo(function RetainedTree({
  children,
}: {
  children: React.ReactNode;
}) {
  return <>{children}</>;
});
function Session({
  user,
  reauthorizing,
  base,
  children,
}: {
  user: User;
  reauthorizing: boolean;
  base: string;
  children: React.ReactNode;
}) {
  const [epoch, bump] = useState(0);
  useEffect(() => {
    const changed = () => bump((value) => value + 1);
    document.addEventListener("visibilitychange", changed);
    for (const event of ["storage", "offline", "online", "pageshow"])
      window.addEventListener(event, changed);
    return () => {
      document.removeEventListener("visibilitychange", changed);
      for (const event of ["storage", "offline", "online", "pageshow"])
        window.removeEventListener(event, changed);
    };
  }, []);
  const token = readAccessToken() || "";
  const {
    client,
    phase,
    retained,
    treeVersion,
    commands,
    held,
    activeLabel,
    savedAt,
    everReady,
    current,
    discard,
  } = usePrivateWorkspace({
    user,
    base,
    token,
    reauthorizing,
    available:
      navigator.onLine !== false && document.visibilityState !== "hidden",
    credentialCurrent: () => readAccessToken() === token,
    exportCsv: saveCsv,
    readOnly: isReadOnlyAccount(user),
    generation: epoch,
  });
  const controlsState = useRef({ retained: false });
  controlsState.current.retained = retained;
  const adapted = useMemo<UI>(
    () => ({
      ...controls,
      Text: (props) =>
        controlsState.current.retained ? null : <controls.Text {...props} />,
      Status: ({ children: message }) => (
        <controls.Status>
          {controlsState.current.retained && message === "Loading…"
            ? "Awaiting record refresh."
            : controlsState.current.retained &&
              message === "Recorded by server."
            ? "Request receipt retained; awaiting record reconciliation."
            : message}
        </controls.Status>
      ),
      Field: (props) => (
        <fieldset
          disabled={held.current && commands.entries.size > 0}
          className="m-0 min-w-0 border-0 p-0"
        >
          <controls.Field
            {...props}
            onChange={(value) => {
              if (!held.current || !commands.entries.size)
                props.onChange(value);
            }}
          />
        </fieldset>
      ),
      Choose: (props) => (
        <fieldset
          disabled={held.current && commands.entries.size > 0}
          className="m-0 min-w-0 border-0 p-0"
        >
          <controls.Choose
            {...props}
            onChange={(value) => {
              if (!held.current || !commands.entries.size)
                props.onChange(value);
            }}
          />
        </fieldset>
      ),
      Check: (props) => (
        <fieldset
          disabled={held.current && commands.entries.size > 0}
          className="m-0 min-w-0 border-0 p-0"
        >
          <controls.Check
            {...props}
            onChange={(value) => {
              if (!held.current || !commands.entries.size)
                props.onChange(value);
            }}
          />
        </fieldset>
      ),
      Button: (props) => {
        const pinned = held.current && commands.entries.size > 0;
        const matching = [...commands.entries.values()].filter(
          (entry) => entry.label === props.label
        );
        const retryReady =
          matching.some((entry) => !entry.busy) &&
          !matching.some((entry) => entry.busy);
        // A command can settle while authorization is withheld, leaving its old
        // form busy flag set. The real ticket/body gate still controls retry.
        return (
          <controls.Button
            {...props}
            disabled={pinned ? !retryReady : props.disabled}
            onPress={() => {
              activeLabel.current = props.label;
              props.onPress();
            }}
          />
        );
      },
    }),
    [commands, held, activeLabel]
  );
  const presentedControls = { ...adapted };
  const frozen = useRef({ children, controls: presentedControls });
  if (phase === "ready" && current())
    frozen.current = { children, controls: presentedControls };
  if (phase === "blocked")
    return (
      <p role="alert">
        Account, assignment or permission changed. Reopen the workspace.
      </p>
    );
  return (
    <>
      {phase !== "ready" && (
        <p role="status">
          Reauthorizing private workspace. Draft retained; facts and controls
          withheld.
        </p>
      )}
      {retained && phase === "ready" && (
        <aside
          role="status"
          className="mb-4 rounded-lg border border-accent-amber/40 p-4 text-sm"
        >
          Retained draft from{" "}
          {savedAt.current
            ? new Date(savedAt.current).toLocaleString()
            : "the earlier view"}
          . Awaiting record refresh/reconciliation. Read-only facts and handles
          are withheld.
          {commands.entries.size > 0 && (
            <p>
              Retry the same pending change using its existing button, or
              explicitly discard this draft. Its details stay unchanged until
              you resolve it.
            </p>
          )}
          {commands.entries.size > 0 && (
            <p>
              An earlier command may already be recorded. Discarding its draft
              does not cancel it; review server records before another
              declaration.
            </p>
          )}
          <button
            type="button"
            disabled={[...commands.entries.values()].some(
              (entry) => entry.busy
            )}
            className={classes + " mt-3"}
            onClick={() => {
              discard();
            }}
          >
            Discard retained draft and refresh records
          </button>
        </aside>
      )}
      {everReady.current && (
        <div
          hidden={phase !== "ready"}
          inert={phase !== "ready"}
          aria-label={
            retained
              ? "Retained private draft awaiting record reconciliation"
              : "Private workspace"
          }
        >
          <UIContext.Provider value={frozen.current.controls}>
            <ClientContext.Provider value={client}>
              <RetainedTree key={treeVersion}>
                {frozen.current.children}
              </RetainedTree>
            </ClientContext.Provider>
          </UIContext.Provider>
        </div>
      )}
    </>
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
  const reauthorizing = status !== "authenticated";
  const base = resolveBrowserBackendUrl(
    process.env.NODE_ENV,
    process.env.NEXT_PUBLIC_BACKEND_URL
  );
  if (status === "loading") return <p role="status">Checking account…</p>;
  if (status !== "authenticated" || !user || !roles.includes(user.role))
    return <p role="alert">This account cannot access this workspace.</p>;
  return (
    <Session
      key={JSON.stringify([base, workspaceIdentity(user)])}
      user={user}
      base={base}
      reauthorizing={reauthorizing}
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
