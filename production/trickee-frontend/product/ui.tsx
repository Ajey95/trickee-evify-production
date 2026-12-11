import React, {
  createContext,
  useContext,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import {
  CommandBook,
  ProductError,
  statusOf,
  type Client,
  type Data,
  type Value,
  type Method,
} from "./model";

type Children = { children: React.ReactNode };
export type BarsProps = {title:string;unit:string;points:{label:string;value:number|null}[]};
export type UI = {
  Bars?: React.ComponentType<BarsProps>;
  Section: React.ComponentType<Children & { title?: string }>;
  Text: React.ComponentType<Children>;
  Status: React.ComponentType<Children>;
  Field: React.ComponentType<{
    label: string;
    value: string;
    onChange: (v: string) => void;
    kind?: "date" | "decimal" | "integer" | "text";
    secret?: boolean;
  }>;
  Choose: React.ComponentType<{
    label: string;
    value: string;
    options: string[];
    onChange: (v: string) => void;
  }>;
  Check: React.ComponentType<{
    label: string;
    value: boolean;
    onChange: (v: boolean) => void;
  }>;
  Button: React.ComponentType<{
    label: string;
    onPress: () => void;
    disabled?: boolean;
  }>;
};
export const UIContext = createContext<UI | null>(null);
export const ClientContext = createContext<Client | null>(null);
export function useUI() {
  const v = useContext(UIContext);
  if (!v) throw Error("Missing product controls");
  return v;
}
export function useClient() {
  const v = useContext(ClientContext);
  if (!v) throw Error("Missing product session");
  return v;
}
export type Read<T> = {
  loading: boolean;
  data: T | null;
  error: string;
  status: number;
  missing: boolean;
};
export function useRead<T>(
  path: string | null,
  version = 0,
  allowEmpty = false
): Read<T> {
  const client = useClient();
  const lifecycle = client as typeof client & { retainReadDraft?: () => boolean; readEpoch?: () => number };
  const [state, set] = useState<{
    client: Client;
    key: string;
    path: string | null;
    result: Read<T>;
  } | null>(null);
  const key = JSON.stringify([path, version]);
  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    const generation = lifecycle.readEpoch?.();
    const publish = (result: Read<T>) => {
      if (!controller.signal.aborted && client.current() && generation === lifecycle.readEpoch?.())
        set({ client, key, path, result });
    };
    client
      .request<T>(path, "GET", undefined, controller.signal)
      .then((data) =>
        publish({
          loading: false,
          data,
          error: "",
          status: 200,
          missing: false,
        })
      )
      .catch((e) => {
        if (controller.signal.aborted || generation !== lifecycle.readEpoch?.() ||
            (e?.name === 'RetainedReadDeferred' && lifecycle.retainReadDraft?.())) return;
        const status = statusOf(e),
          missing = allowEmpty && status === 404;
        publish({
          loading: false,
          data: null,
          error: missing ? "" : e.message,
          status,
          missing,
        });
      });
    return () => controller.abort();
  }, [path, key, client, lifecycle, allowEmpty]);
  return state?.client === client && ((state.key === key && client.current()) ||
    (state.path === path && lifecycle.retainReadDraft?.()))
    ? state.result
    : { loading: !!path, data: null, error: "", status: 0, missing: false };
}
export function useCommands(scope: string) {
  const client = useClient();
  const book = client.commands;
  const [busy, setBusy] = useState(false),
    [message, setMessage] = useState("");
  const [conflict, setConflict] = useState(false);
  const live = useRef(false),
    lock = useRef(false);
  useLayoutEffect(() => {
    live.current = true;
    return () => {
      live.current = false;
    };
  }, [book]);
  const current = () => live.current && client.current();
  async function send<T>(
    path: string,
    method: Method,
    body: object,
    options: { id?: boolean; before?: () => Promise<void> } = {}
  ) {
    if (!current() || lock.current || conflict) return;
    lock.current = true;
    setBusy(true);
    setMessage("");
    let ticket: ReturnType<CommandBook["begin"]>;
    try {
      ticket = book.begin(
        JSON.stringify([client.scope, scope, path]),
        client.scope,
        { method, path, body }
      );
    } catch (e) {
      lock.current = false;
      setBusy(false);
      setMessage((e as Error).message);
      return;
    }
    try {
      await options.before?.();
      if (!current()) {
        // Nothing was sent; release the ticket before a later authorized retry.
        book.finish(ticket, "complete");
        return;
      }
      const result = await client.request<T>(
        path,
        method,
        options.id === false ? body : { ...body, action_id: ticket.id }
      );
      book.finish(ticket, "complete");
      if (current()) {
        setMessage("Recorded by server.");
        return result;
      }
    } catch (e) {
      const status = statusOf(e);
      book.finish(
        ticket,
        status === 0 || status >= 500 ? "uncertain" : "complete"
      );
      if (current()) {
        setConflict(status === 409);
        setMessage(
          (status === 409
            ? "Conflict. Refresh and review the current record. "
            : status === 0 || status >= 500
            ? "Acknowledgement unavailable. Retry identical details to check this command. "
            : "") + (e instanceof Error ? e.message : "Request failed")
        );
      }
    } finally {
      lock.current = false;
      if (current()) setBusy(false);
    }
  }
  return {
    send,
    busy,
    message,
    conflict,
    notify: setMessage,
    clearConflict: () => {
      setConflict(false);
      setMessage("");
    },
  };
}
export function Notice({ read }: { read: Read<unknown> }) {
  const { Status } = useUI();
  return read.loading ? (
    <Status>Loading…</Status>
  ) : read.error ? (
    <Status>
      {read.status || "Offline"} · {read.error}
    </Status>
  ) : read.missing ? (
    <Status>No record yet.</Status>
  ) : null;
}
const labels: Record<string, string> = {
  avoided_kg_co2: "Signed avoided emissions (kgCO₂)",
  grid_kg_co2: "Grid emissions (kgCO₂)",
  fuel_kg_co2: "Comparator emissions (kgCO₂)",
  required_km: "Required distance (km)",
  reported_paid: "Driver-declared cumulative payment",
  bank_settlement: "Bank settlement",
  colour: "EMI coverage",
  source_through: "Evidence recorded through",
  pending_trips: "Trips pending recalculation",
  state: "Status",
  service_action: "Service action",
  unit: "Unit",
  current_state: "Current evidence state",
  first_shortage: "First shortage date",
  remaining_gap: "Remaining funding gap",
  eligible_pairs: "Eligible observation pairs",
};
export function title(k: string) {
  return Object.prototype.hasOwnProperty.call(labels, k)
    ? labels[k]
    : k.replace(/_/g, " ").replace(/^./, (s) => s.toUpperCase());
}
export function Facts({ data }: { data: Data }) {
  const { Section, Text } = useUI();
  function fact(k: string, v: Value): React.ReactNode {
    if (Array.isArray(v))
      return (
        <Section key={k} title={title(k)}>
          {v.length ? (
            v.map((a, i) =>
              typeof a === "object" && a !== null && !Array.isArray(a) ? (
                <Facts key={i} data={a} />
              ) : (
                <Text key={i}>{a === null ? "Unknown" : String(a)}</Text>
              )
            )
          ) : (
            <Text>None recorded</Text>
          )}
        </Section>
      );
    if (v !== null && typeof v === "object")
      return (
        <Section key={k} title={title(k)}>
          <Facts data={v} />
        </Section>
      );
    return (
      <Text key={k}>
        {title(k)} ·{" "}
        {v == null
          ? "Unknown"
          : typeof v === "boolean"
          ? v
            ? "Yes"
            : "No"
          : String(v)}
      </Text>
    );
  }
  return <>{Object.entries(data).map(([k, v]) => fact(k, v))}</>;
}
export async function readEmpty<T>(client: Client, path: string) {
  try {
    return await client.request<T>(path);
  } catch (e) {
    if (e instanceof ProductError && e.status === 404) return null;
    throw e;
  }
}
