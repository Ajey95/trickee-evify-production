// Platform-neutral private workspace lifecycle. Callers withhold the retained tree
// while checking and suppress read-only facts until explicit reconciliation.
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { CommandBook, ProductError, type Client } from "./model";
import { privateClient } from "./session";
export type WorkspaceUser = {
  id: string;
  role: string;
  fleet_id?: string | null;
  driver_id?: string | null;
  access_mode?: string;
  capabilities?: string[];
  is_active?: boolean;
};
export const workspaceIdentity = (user: WorkspaceUser) =>
  JSON.stringify([
    user.id,
    user.role,
    user.fleet_id ?? null,
    user.driver_id ?? null,
    user.access_mode ?? "full",
    [...(user.capabilities || [])].sort(),
    user.is_active !== false,
  ]);
type Ticket = ReturnType<CommandBook["begin"]>;
class RetainedCommands extends CommandBook {
  entries = new Map<
    string,
    { ticket: Ticket; signature: string; label: string; busy: boolean }
  >();
  constructor(
    private retained: () => boolean,
    private label: () => string,
    private changed: () => void
  ) {
    super();
  }
  begin(key: string, scope: string, body: object) {
    const signature = JSON.stringify([scope, body]);
    if (
      this.retained() &&
      this.entries.size &&
      this.entries.get(key)?.signature !== signature
    )
      throw new Error(
        "Resolve the same pending change or explicitly discard this retained draft first."
      );
    const ticket = super.begin(key, scope, body);
    this.entries.set(key, {
      ticket,
      signature,
      label: this.label(),
      busy: true,
    });
    this.changed();
    return ticket;
  }
  finish(ticket: Ticket, result: "uncertain" | "complete") {
    super.finish(ticket, result);
    if (
      result === "complete" &&
      this.entries.get(ticket.key)?.ticket === ticket
    )
      this.entries.delete(ticket.key);
    else if (this.entries.get(ticket.key)?.ticket === ticket)
      this.entries.get(ticket.key)!.busy = false;
    this.changed();
  }
  clear() {
    super.clear();
    this.entries.clear();
    this.changed();
  }
}
function scopePin(path: string, value: unknown) {
  const data = value as Record<string, unknown> | null;
  if (path.split("?")[0] === "/mobile/finance/economics/context") {
    const assets = data?.assets;
    if (!Array.isArray(assets))
      throw new ProductError(403, "Assignment could not be verified.");
    return JSON.stringify(
      assets
        .map((asset: Record<string, unknown>) => [
          asset.id,
          asset.partner_id,
          asset.timezone,
          asset.can_write,
        ])
        .sort((a: unknown[], b: unknown[]) =>
          String(a[0]).localeCompare(String(b[0]))
        )
    );
  }
  if (path.split("?")[0] === "/mobile/programmes/insurance")
    return JSON.stringify(data?.beneficiary_id ?? null);
  if (path.split("?")[0].endsWith("/sharing"))
    return JSON.stringify([
      data?.revision,
      data?.active,
      data?.share_id,
      data?.shared_fields,
    ]);
  return null;
}
export function usePrivateWorkspace({
  user,
  base,
  token,
  reauthorizing,
  available,
  credentialCurrent,
  exportCsv,
  readOnly = false,
  generation,
}: {
  user: WorkspaceUser;
  base: string;
  token: string;
  reauthorizing: boolean;
  available: boolean;
  credentialCurrent: () => boolean;
  exportCsv: Client["exportCsv"];
  readOnly?: boolean;
  generation?: unknown;
}) {
  const [, bookChanged] = useState(0);
  const [phase, setPhase] = useState<"checking" | "ready" | "blocked">(
    "checking"
  );
  const [retained, setRetained] = useState(false);
  const [treeVersion, resetTree] = useState(0);
  const alive = useRef(true);
  const authorized = useRef(false),
    requestEpoch = useRef(0),
    everReady = useRef(false);
  const held = useRef(false),
    activeLabel = useRef("");
  const pendingAuthorization = useRef(reauthorizing);
  pendingAuthorization.current = reauthorizing;
  const account = user.id;
  const environment = useRef({
    token,
    available,
    credentialCurrent,
    exportCsv,
  });
  environment.current = { token, available, credentialCurrent, exportCsv };
  const authorizedToken = useRef("");
  const delegate = useRef<Client | null>(null);
  const requests = useRef(new Set<AbortController>());
  type ReadScope = {
    path: string;
    signals: Set<AbortSignal>;
    permitted: boolean;
    pin: string | null;
    readAt: number;
  };
  const reads = useRef(new Map<string, ReadScope>());
  const [commands] = useState(
    () =>
      new RetainedCommands(
        () => held.current,
        () => activeLabel.current,
        () => {
          if (alive.current) bookChanged((value) => value + 1);
        }
      )
  );
  const savedAt = useRef<number | null>(null);
  const current = () =>
    alive.current &&
    authorized.current &&
    !pendingAuthorization.current &&
    Boolean(authorizedToken.current) &&
    authorizedToken.current === environment.current.token &&
    environment.current.available &&
    environment.current.credentialCurrent();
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
    if (alive.current) setPhase("blocked");
  };
  const operations = useRef({ current, retire, invalidate });
  operations.current = { current, retire, invalidate };
  const client = useMemo(
    () => ({
      scope: JSON.stringify([base, account]),
      commands,
      current: () => operations.current.current(),
      retainReadDraft: () => held.current && alive.current,
      readEpoch: () => requestEpoch.current,
      exportCsv: (text: string, filename?:string, current?:()=>boolean, refresh?:()=>Promise<string>) => {
        if (operations.current.current())
          return environment.current.exportCsv(text, filename, current, refresh);
      },
      request: async <T>(
        path: string,
        method: "GET" | "PUT" | "POST" = "GET",
        body?: object,
        signal?: AbortSignal,
        csv = false
      ) => {
        if (!operations.current.current() || !delegate.current)
          throw new ProductError(
            401,
            "Reauthorize this workspace before sending."
          );
        if (
          method === "GET" &&
          signal &&
          !csv &&
          !reads.current.has(path) &&
          reads.current.size >= 32
        )
          throw new ProductError(
            429,
            "Close private views and reopen this workspace."
          );
        const ownEpoch = requestEpoch.current,
          source = delegate.current;
        const controller = new AbortController();
        requests.current.add(controller);
        const cancel = () => controller.abort();
        if (signal?.aborted) controller.abort();
        else signal?.addEventListener("abort", cancel, { once: true });
        let read: ReadScope | undefined;
        if (method === "GET" && signal && !csv) {
          read = reads.current.get(path);
          if (!read) {
            read = {
              path,
              signals: new Set(),
              permitted: false,
              pin: null,
              readAt: 0,
            };
            reads.current.set(path, read);
          }
          read.signals.add(signal);
          const registered = read;
          const unsubscribe = () => {
            registered.signals.delete(signal);
            // A version change replaces its signal in the same effect flush.
            queueMicrotask(() => {
              if (
                !registered.signals.size &&
                reads.current.get(path) === registered
              )
                reads.current.delete(path);
            });
          };
          signal.addEventListener("abort", unsubscribe, { once: true });
          if (signal.aborted) unsubscribe();
        }
        try {
          const value = await source.request<T>(
            path,
            method,
            body,
            controller.signal,
            csv
          );
          if (
            ownEpoch !== requestEpoch.current ||
            !operations.current.current()
          )
            throw new Error("Retired private read");
          if (read) {
            const pin = scopePin(path, value);
            // A live owner can change their own consent. Reauthorization still
            // compares the old pin before revealing any retained draft.
            const liveOwnerConsent =
              !held.current &&
              /^\/mobile\/(finance\/planning|programmes)\/sharing(?:\?|$)/.test(
                path
              );
            if (read.permitted && read.pin !== pin && !liveOwnerConsent) {
              operations.current.invalidate();
              throw new Error("Retired private read");
            }
            const wasPermitted = read.permitted;
            read.permitted = true;
            read.pin = pin;
            if (!held.current) read.readAt = Date.now();
            // Retained form revisions stay pinned. Automatic GETs still check
            // permission and identity, but cannot silently advance a draft.
            if (held.current && wasPermitted) {
              const cancellation = new Error(
                "Awaiting explicit record refresh"
              );
              cancellation.name = "RetainedReadDeferred";
              throw cancellation;
            }
          }
          return value;
        } catch (error) {
          if (
            ownEpoch !== requestEpoch.current ||
            !operations.current.current()
          ) {
            const cancellation = new Error(
              "Private request generation retired"
            );
            cancellation.name = "AbortError";
            throw cancellation;
          }
          if (read && error instanceof ProductError) {
            // A revoked lookup handle retires that projection; it does not
            // revoke the partner account or its ability to open another handle.
            const missingSharedHandle =
              !held.current &&
              error.status === 404 &&
              /^\/finance\/(planning|programmes)\/[^/?]+\/(forecast|summary)(?:\?|$)/.test(
                path
              );
            if (missingSharedHandle) {
              read.permitted = false;
              read.pin = null;
            } else if (
              [401, 403].includes(error.status) ||
              (error.status === 404 && read.permitted)
            )
              operations.current.invalidate();
          }
          throw error;
        } finally {
          requests.current.delete(controller);
          signal?.removeEventListener("abort", cancel);
        }
      },
      // A same-scope credential rotation replaces only the authorized delegate.
      // Read controllers, controlled drafts and the real CommandBook keep identity.
    }),
    [base, account, commands]
  );

  useEffect(() => {
    alive.current = true;
    const readScopes = reads.current;
    return () => {
      alive.current = false;
      operations.current.retire();
      commands.clear();
      readScopes.clear();
    };
  }, [commands]);
  const expectedIdentity = workspaceIdentity(user);
  useLayoutEffect(() => {
    alive.current = true;
    operations.current.retire();
    setPhase("checking");
    if (!available || reauthorizing || !token) return;
    const ownEpoch = requestEpoch.current;
    const active = () =>
      alive.current &&
      ownEpoch === requestEpoch.current &&
      !pendingAuthorization.current &&
      token === environment.current.token &&
      environment.current.available &&
      environment.current.credentialCurrent();
    const next = privateClient({
      base,
      account,
      token,
      active,
      exportCsv: (text, filename) => environment.current.exportCsv(text, filename),
      commands,
      readOnly,
    });
    void (async () => {
      try {
        const me = await next.request<WorkspaceUser>("/auth/me");
        if (!active()) return;
        if (
          workspaceIdentity(me) !== expectedIdentity ||
          me.is_active === false
        )
          throw new ProductError(403, "Account changed.");
        const permitted = [...reads.current.values()].filter(
          (read) =>
            read.permitted &&
            [...read.signals].some((signal) => !signal.aborted)
        );
        for (const read of permitted) {
          const value = await next.request<unknown>(read.path);
          if (!active()) return;
          if (scopePin(read.path, value) !== read.pin)
            throw new ProductError(
              403,
              "Assignment or sharing purpose changed."
            );
        }
        if (!active()) return;
        delegate.current = next;
        authorizedToken.current = token;
        authorized.current = true;
        if (everReady.current) {
          held.current = true;
          setRetained(true);
          const dates = permitted.map((read) => read.readAt).filter(Boolean);
          savedAt.current = dates.length ? Math.min(...dates) : savedAt.current;
        } else savedAt.current = Date.now();
        everReady.current = true;
        setPhase("ready");
      } catch {
        if (active()) operations.current.invalidate();
      }
    })();
    return () => {
      // Retire only this generation; a newer layout effect may already own it.
      // eslint-disable-next-line react-hooks/exhaustive-deps
      if (ownEpoch === requestEpoch.current) operations.current.retire();
    };
    // Identity and base are parent keys; callbacks deliberately read live refs.
  }, [
    token,
    reauthorizing,
    available,
    generation,
    expectedIdentity,
    base,
    account,
    readOnly,
    commands,
  ]);

  return {
    client,
    phase,
    retained,
    treeVersion,
    commands,
    alive,
    held,
    activeLabel,
    savedAt,
    everReady,
    current,
    discard: () => {
      if ([...commands.entries.values()].some((entry) => entry.busy)) return;
      commands.clear();
      reads.current.clear();
      held.current = false;
      setRetained(false);
      resetTree((value) => value + 1);
    },
  };
}
