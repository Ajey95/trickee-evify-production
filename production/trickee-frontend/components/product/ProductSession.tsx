"use client";
import React, {
  memo,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { useAuth } from "@/components/AuthProvider";
import { readAccessToken } from "@/lib/auth-storage";
import { resolveBrowserBackendUrl } from "@/lib/backend-url.mjs";
import { isReadOnlyAccount } from "@/lib/account-access.mjs";
import { CommandBook, ProductError, type Client } from "@/product/model";
import { privateClient } from "@/product/session";
import {
  UIContext,
  ClientContext,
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
const identity = (user: User) => JSON.stringify([
  user.id, user.role, user.fleet_id ?? null, user.driver_id ?? null,
  user.access_mode ?? 'full', [...(user.capabilities || [])].sort(), user.is_active !== false,
]);
type Ticket = ReturnType<CommandBook['begin']>;
class RetainedCommands extends CommandBook {
  entries = new Map<string, { ticket: Ticket; signature: string; label: string; busy: boolean }>();
  constructor(private retained: () => boolean, private label: () => string, private changed: () => void) { super(); }
  begin(key: string, scope: string, body: object) {
    const signature = JSON.stringify([scope, body]);
    if (this.retained() && this.entries.size && this.entries.get(key)?.signature !== signature)
      throw new Error('Resolve the same pending change or explicitly discard this retained draft first.');
    const ticket = super.begin(key, scope, body);
    this.entries.set(key, { ticket, signature, label: this.label(), busy: true });
    this.changed();
    return ticket;
  }
  finish(ticket: Ticket, result: 'uncertain' | 'complete') {
    super.finish(ticket, result);
    if (result === 'complete' && this.entries.get(ticket.key)?.ticket === ticket) this.entries.delete(ticket.key);
    else if (this.entries.get(ticket.key)?.ticket === ticket) this.entries.get(ticket.key)!.busy = false;
    this.changed();
  }
  clear() { super.clear(); this.entries.clear(); this.changed(); }
}
function scopePin(path: string, value: unknown) {
  const data = value as Record<string, any> | null;
  if (path.split('?')[0] === '/mobile/finance/economics/context') {
    if (!Array.isArray(data?.assets)) throw new ProductError(403, 'Assignment could not be verified.');
    return JSON.stringify(data.assets.map((asset: Record<string, unknown>) => [asset.id, asset.partner_id, asset.timezone, asset.can_write]).sort((a: unknown[], b: unknown[]) => String(a[0]).localeCompare(String(b[0]))));
  }
  if (path.split('?')[0] === '/mobile/programmes/insurance') return JSON.stringify(data?.beneficiary_id ?? null);
  if (path.split('?')[0].endsWith('/sharing'))
    return JSON.stringify([data?.revision, data?.active, data?.share_id, data?.shared_fields]);
  return null;
}
const RetainedTree = memo(function RetainedTree({ children }: { children: React.ReactNode }) { return <>{children}</>; });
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
  const [epoch, bump] = useState(0), [, bookChanged] = useState(0);
  const [phase, setPhase] = useState<'checking' | 'ready' | 'blocked'>('checking');
  const [retained, setRetained] = useState(false);
  const [treeVersion, resetTree] = useState(0);
  const alive = useRef(true);
  const authorized = useRef(false), requestEpoch = useRef(0), everReady = useRef(false);
  const held = useRef(false), activeLabel = useRef('');
  const pendingAuthorization = useRef(reauthorizing);
  pendingAuthorization.current = reauthorizing;
  const token = readAccessToken() || '';
  const account = user.id, readOnly = isReadOnlyAccount(user);
  const authorizedToken = useRef('');
  const delegate = useRef<Client | null>(null);
  const requests = useRef(new Set<AbortController>());
  type ReadScope = { path: string; signals: Set<AbortSignal>; permitted: boolean; pin: string | null; readAt: number };
  const reads = useRef(new Map<string, ReadScope>());
  const [commands] = useState(() => new RetainedCommands(
    () => held.current, () => activeLabel.current,
    () => { if (alive.current) bookChanged(value => value + 1); },
  ));
  const savedAt = useRef<number | null>(null);
  const current = () => alive.current && authorized.current && !pendingAuthorization.current &&
    Boolean(authorizedToken.current) && authorizedToken.current === readAccessToken() &&
    navigator.onLine !== false && document.visibilityState !== 'hidden';
  const retire = () => {
    authorized.current = false;
    requestEpoch.current++;
    for (const controller of requests.current) controller.abort();
    requests.current.clear();
  };
  const invalidate = () => {
    retire();
    commands.clear();
    reads.current.clear();
    if (alive.current) setPhase('blocked');
  };
  const operations = useRef({ current, retire, invalidate });
  operations.current = { current, retire, invalidate };
  const client = useMemo(() => ({
    scope: JSON.stringify([base, account]), commands,
    current: () => operations.current.current(),
    retainReadDraft: () => held.current && alive.current,
    readEpoch: () => requestEpoch.current,
    exportCsv: (text: string) => { if (operations.current.current()) saveCsv(text); },
    request: async <T,>(path: string, method: 'GET' | 'PUT' | 'POST' = 'GET', body?: object, signal?: AbortSignal, csv = false) => {
      if (!operations.current.current() || !delegate.current) throw new ProductError(401, 'Reauthorize this workspace before sending.');
      if (method === 'GET' && signal && !csv && !reads.current.has(path) && reads.current.size >= 32)
        throw new ProductError(429, 'Close private views and reopen this workspace.');
      const ownEpoch = requestEpoch.current, source = delegate.current;
      const controller = new AbortController();
      requests.current.add(controller);
      const cancel = () => controller.abort();
      if (signal?.aborted) controller.abort();
      else signal?.addEventListener('abort', cancel, { once: true });
      let read: ReadScope | undefined;
      if (method === 'GET' && signal && !csv) {
        read = reads.current.get(path);
        if (!read) {
          read = { path, signals: new Set(), permitted: false, pin: null, readAt: 0 };
          reads.current.set(path, read);
        }
        read.signals.add(signal);
        const registered = read;
        const unsubscribe = () => {
          registered.signals.delete(signal);
          // A version change replaces its signal in the same effect flush.
          queueMicrotask(() => { if (!registered.signals.size && reads.current.get(path) === registered) reads.current.delete(path); });
        };
        signal.addEventListener('abort', unsubscribe, { once: true });
        if (signal.aborted) unsubscribe();
      }
      try {
        const value = await source.request<T>(path, method, body, controller.signal, csv);
        if (ownEpoch !== requestEpoch.current || !operations.current.current()) throw new Error('Retired private read');
        if (read) {
          const pin = scopePin(path, value);
          // A live owner can change their own consent. Reauthorization still
          // compares the old pin before revealing any retained draft.
          const liveOwnerConsent = !held.current && /^\/mobile\/(finance\/planning|programmes)\/sharing(?:\?|$)/.test(path);
          if (read.permitted && read.pin !== pin && !liveOwnerConsent) { operations.current.invalidate(); throw new Error('Retired private read'); }
          const wasPermitted = read.permitted;
          read.permitted = true; read.pin = pin;
          if (!held.current) read.readAt = Date.now();
          // Retained form revisions stay pinned. Automatic GETs still check
          // permission and identity, but cannot silently advance a draft.
          if (held.current && wasPermitted) {
            const cancellation = new Error('Awaiting explicit record refresh'); cancellation.name = 'RetainedReadDeferred'; throw cancellation;
          }
        }
        return value;
      } catch (error) {
        if (ownEpoch !== requestEpoch.current || !operations.current.current()) {
          const cancellation = new Error('Private request generation retired'); cancellation.name = 'AbortError'; throw cancellation;
        }
        if (read && error instanceof ProductError) {
          // A revoked lookup handle retires that projection; it does not
          // revoke the partner account or its ability to open another handle.
          const missingSharedHandle = !held.current && error.status === 404 &&
            /^\/finance\/(planning|programmes)\/[^/?]+\/(forecast|summary)(?:\?|$)/.test(path);
          if (missingSharedHandle) { read.permitted = false; read.pin = null; }
          else if ([401, 403].includes(error.status) || (error.status === 404 && read.permitted))
            operations.current.invalidate();
        }
        throw error;
      } finally {
        requests.current.delete(controller);
        signal?.removeEventListener('abort', cancel);
      }
    },
  // A same-scope credential rotation replaces only the authorized delegate.
  // Read controllers, controlled drafts and the real CommandBook keep identity.
  }), [base, account, commands]);

  useEffect(() => {
    alive.current = true;
    const changed = () => bump((v) => v + 1);
    document.addEventListener("visibilitychange", changed);
    for (const e of ["storage", "offline", "online", "pageshow"])
      window.addEventListener(e, changed);
    return () => {
      alive.current = false;
      operations.current.retire();
      commands.clear();
      reads.current.clear();
      document.removeEventListener("visibilitychange", changed);
      for (const e of ["storage", "offline", "online", "pageshow"])
        window.removeEventListener(e, changed);
    };
  }, [commands]);
  const expectedIdentity = identity(user);
  useLayoutEffect(() => {
    alive.current = true;
    operations.current.retire();
    setPhase('checking');
    if (reauthorizing || !token || navigator.onLine === false || document.visibilityState === 'hidden') return;
    const ownEpoch = requestEpoch.current;
    const active = () => alive.current && ownEpoch === requestEpoch.current && !pendingAuthorization.current &&
      token === readAccessToken() && navigator.onLine !== false && document.visibilityState !== 'hidden';
    const next = privateClient({ base, account, token, active, exportCsv: saveCsv, commands, readOnly });
    void (async () => {
      try {
        const me = await next.request<User>('/auth/me');
        if (!active()) return;
        if (identity(me) !== expectedIdentity || me.is_active === false) throw new ProductError(403, 'Account changed.');
        const permitted = [...reads.current.values()].filter(read => read.permitted && [...read.signals].some(signal => !signal.aborted));
        for (const read of permitted) {
          const value = await next.request<unknown>(read.path);
          if (!active()) return;
          if (scopePin(read.path, value) !== read.pin) throw new ProductError(403, 'Assignment or sharing purpose changed.');
        }
        if (!active()) return;
        delegate.current = next;
        authorizedToken.current = token;
        authorized.current = true;
        if (everReady.current) {
          held.current = true; setRetained(true);
          const dates = permitted.map(read => read.readAt).filter(Boolean);
          savedAt.current = dates.length ? Math.min(...dates) : savedAt.current;
        } else savedAt.current = Date.now();
        everReady.current = true;
        setPhase('ready');
      } catch {
        if (active()) operations.current.invalidate();
      }
    })();
    return () => { if (ownEpoch === requestEpoch.current) operations.current.retire(); };
  // Identity and base are parent keys; callbacks deliberately read live refs.
  }, [token, reauthorizing, epoch, expectedIdentity, base, account, readOnly, commands]);

  const controlsState = useRef({ retained: false });
  controlsState.current.retained = retained;
  const adapted = useMemo<UI>(() => ({
    ...controls,
    Text: props => controlsState.current.retained ? null : <controls.Text {...props} />,
    Status: ({ children: message }) => <controls.Status>{controlsState.current.retained && message === 'Loading…'
      ? 'Awaiting record refresh.' : controlsState.current.retained && message === 'Recorded by server.'
      ? 'Request receipt retained; awaiting record reconciliation.' : message}</controls.Status>,
    Field: props => <fieldset disabled={held.current && commands.entries.size > 0} className="m-0 min-w-0 border-0 p-0"><controls.Field {...props} onChange={value => { if (!held.current || !commands.entries.size) props.onChange(value); }} /></fieldset>,
    Choose: props => <fieldset disabled={held.current && commands.entries.size > 0} className="m-0 min-w-0 border-0 p-0"><controls.Choose {...props} onChange={value => { if (!held.current || !commands.entries.size) props.onChange(value); }} /></fieldset>,
    Check: props => <fieldset disabled={held.current && commands.entries.size > 0} className="m-0 min-w-0 border-0 p-0"><controls.Check {...props} onChange={value => { if (!held.current || !commands.entries.size) props.onChange(value); }} /></fieldset>,
    Button: props => {
      const pinned = held.current && commands.entries.size > 0;
      const matching = [...commands.entries.values()].filter(entry => entry.label === props.label);
      const retryReady = matching.some(entry => !entry.busy) && !matching.some(entry => entry.busy);
      // A command can settle while authorization is withheld, leaving its old
      // form busy flag set. The real ticket/body gate still controls retry.
      return <controls.Button {...props} disabled={pinned ? !retryReady : props.disabled} onPress={() => {
        activeLabel.current = props.label;
        props.onPress();
      }} />;
    },
  }), [commands]);
  const presentedControls = { ...adapted };
  const frozen = useRef({ children, controls: presentedControls });
  if (phase === 'ready' && current()) frozen.current = { children, controls: presentedControls };
  if (phase === 'blocked') return <p role="alert">Account, assignment or permission changed. Reopen the workspace.</p>;
  return (
    <>
    {phase !== 'ready' && <p role="status">Reauthorizing private workspace. Draft retained; facts and controls withheld.</p>}
    {retained && phase === 'ready' && <aside role="status" className="mb-4 rounded-lg border border-accent-amber/40 p-4 text-sm">
      Retained draft from {savedAt.current ? new Date(savedAt.current).toLocaleString() : 'the earlier view'}. Awaiting record refresh/reconciliation. Read-only facts and handles are withheld.
      {commands.entries.size > 0 && <p>Retry the same pending change using its existing button, or explicitly discard this draft. Its details stay unchanged until you resolve it.</p>}
      {commands.entries.size > 0 && <p>An earlier command may already be recorded. Discarding its draft does not cancel it; review server records before another declaration.</p>}
      <button type="button" disabled={[...commands.entries.values()].some(entry => entry.busy)} className={classes + ' mt-3'} onClick={() => {
        commands.clear(); reads.current.clear(); held.current = false; setRetained(false);
        resetTree(value => value + 1);
      }}>Discard retained draft and refresh records</button>
    </aside>}
    {everReady.current && <div hidden={phase !== 'ready'} inert={phase !== 'ready'} aria-label={retained ? 'Retained private draft awaiting record reconciliation' : 'Private workspace'}>
    <UIContext.Provider value={frozen.current.controls}>
      <ClientContext.Provider value={client}>
        <RetainedTree key={treeVersion}>{frozen.current.children}</RetainedTree>
      </ClientContext.Provider>
    </UIContext.Provider>
    </div>}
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
  const { status, user, reauthorizing } = useAuth();
  const base = resolveBrowserBackendUrl(process.env.NODE_ENV, process.env.NEXT_PUBLIC_BACKEND_URL);
  if (status === "loading") return <p role="status">Checking account…</p>;
  if (status !== "authenticated" || !user || !roles.includes(user.role))
    return <p role="alert">This account cannot access this workspace.</p>;
  return (
    <Session
      key={JSON.stringify([base, identity(user)])}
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
