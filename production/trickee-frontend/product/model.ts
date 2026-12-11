// Decimal inputs remain text until they reach the server. Unknown is always null.
export type Fields = Record<string, string>;
export type Data = { [key: string]: Value };
export type Value = string | number | boolean | null | Data | Value[];
export type Method = "GET" | "PUT" | "POST";
export type Request = <T>(
  path: string,
  method?: Method,
  body?: object,
  signal?: AbortSignal,
  csv?: boolean
) => Promise<T>;
export type Asset = {
  history?: {start_date:string;end_date:string;dataset_version:string}|null;
  id: string;
  label: string;
  partner_id: string;
  timezone: string;
  can_write: boolean;
};
export type Client = {
  request: Request;
  current: () => boolean;
  exportCsv: (csv: string, filename?:string, current?:()=>boolean, refresh?:()=>Promise<string>) => void | boolean | Promise<void|boolean>;
  scope: string;
  commands: CommandBook;
};
export const P = "/mobile/finance/planning",
  G = "/mobile/programmes";
export function query(
  path: string,
  params: Record<string, string | number | boolean>
) {
  return (
    path +
    "?" +
    Object.entries(params)
      .map(
        ([k, v]) => encodeURIComponent(k) + "=" + encodeURIComponent(String(v))
      )
      .join("&")
  );
}
export function keySegment(value: string) {
  if (!/^[a-zA-Z0-9_-]{1,80}$/.test(value))
    throw new Error("Enter a valid record identifier.");
  return encodeURIComponent(value);
}
export class ProductError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}
export const statusOf = (e: unknown) =>
  e instanceof ProductError ? e.status : 0;
export function httpError(
  status: number,
  payload: { detail?: unknown; error?: unknown; message?: unknown }
) {
  const detail = payload.detail ?? payload.error ?? payload.message;
  const message = Array.isArray(detail)
    ? detail
        .map((item) =>
          [item.loc?.filter((s: unknown) => s !== "body").join("."), item.msg]
            .filter(Boolean)
            .join(" — ")
        )
        .join("\n")
    : typeof detail === "string"
    ? detail
    : "Unable to load this record";
  return new ProductError(status, message);
}
type Ticket = { key: string; signature: string; id: string };
export function actionId() {
  return (
    "ui-" +
    Date.now().toString(36) +
    "-" +
    Math.random().toString(36).slice(2) +
    "-" +
    Math.random().toString(36).slice(2)
  );
}
export class CommandBook {
  private pending = new Map<string, { ticket: Ticket; busy: boolean }>();
  private nextId: () => string;
  constructor(nextId = actionId) {
    this.nextId = nextId;
  }
  begin(key: string, scope: string, body: object) {
    const previous = this.pending.get(key);
    if (previous?.busy)
      throw new Error("This command is awaiting acknowledgement.");
    const signature = JSON.stringify([scope, body]);
    const ticket =
      previous?.ticket.signature === signature
        ? previous.ticket
        : { key, signature, id: this.nextId() };
    this.pending.set(key, { ticket, busy: true });
    return ticket;
  }
  finish(ticket: Ticket, result: "uncertain" | "complete") {
    if (this.pending.get(ticket.key)?.ticket !== ticket) return;
    if (result === "uncertain")
      this.pending.set(ticket.key, { ticket, busy: false });
    else this.pending.delete(ticket.key);
  }
  clear() {
    this.pending.clear();
  }
}
export function localDay(zone: string, at = new Date()) {
  const parts = new Intl.DateTimeFormat("en-CA", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    timeZone: zone,
  }).formatToParts(at);
  return ["year", "month", "day"]
    .map((k) => parts.find((p) => p.type === k)?.value)
    .join("-");
}
export function coverageDays(month: string, today: string) {
  const first = new Date(month + "T12:00:00Z");
  first.setUTCMonth(first.getUTCMonth() + 1);
  const end = Math.min(+first, +new Date(today + "T12:00:00Z"));
  return Array.from({ length: 28 }, (_, i) =>
    new Date(end - (i + 1) * 86400000).toISOString().slice(0, 10)
  );
}
export const nullable = (v: string) => v.trim() || null;
export type GoalDraft = {
  effective: string;
  close: string;
  cash: string;
  buffer: string;
  downside: string;
  lag: string;
  cost: string;
  through: string;
  provenance: string;
  obligations: Fields[];
  receipts: Fields[];
  dates: Fields[];
};
export function newGoal(month: string): GoalDraft {
  return {
    effective: month,
    close: month,
    cash: "",
    buffer: "",
    downside: "",
    lag: "",
    cost: "",
    through: "",
    provenance: "driver_declared",
    obligations: [],
    receipts: [],
    dates: [],
  };
}
export function integer(v: string) {
  if (!/^\d+$/.test(v) || !Number.isSafeInteger(Number(v)))
    throw new Error("Enter a nonnegative whole number.");
  return Number(v);
}
export function goalBody(d: GoalDraft) {
  if (!d.through && d.receipts.length)
    throw new Error("Enter the receipt schedule closing date.");
  return {
    effective_from: d.effective,
    provenance: d.provenance,
    snapshot: {
      close: d.close,
      cash: d.cash,
      earmarks: Object.fromEntries(
        d.obligations
          .filter((o) => o.earmark !== "")
          .map((o) => [o.id, o.earmark])
      ),
      paid_at_close: Object.fromEntries(
        d.obligations.map((o) => [o.id, nullable(o.baseline)])
      ),
    },
    assumptions: {
      buffer: d.buffer,
      downside_payout_factor: d.downside,
      settlement_lag_days: d.lag === "" ? null : integer(d.lag),
      purchase_cost_per_km: nullable(d.cost),
    },
    obligations: d.obligations.map((o) => ({
      id: o.id,
      kind: o.kind,
      due: o.due,
      amount: o.amount,
      paid: nullable(o.paid),
      observed_on: nullable(o.observed_on),
      payment_reference: nullable(o.payment_reference),
      payment_funding: o.payment_funding,
      scheduled_plan_id: nullable(o.scheduled_plan_id),
    })),
    work_dates: d.dates.map((v) => ({
      day: v.day,
      expected_km: v.expected_km,
      maximum_km: nullable(v.maximum_km),
    })),
    settlements: d.through
      ? {
          through: d.through,
          receivables: d.receipts.map((v) => ({
            id: v.id,
            amount: v.amount,
            expected_on: nullable(v.expected_on),
          })),
        }
      : null,
  };
}
export type Goal = ReturnType<typeof goalBody>;
export function editGoal(g: Goal): GoalDraft {
  const str = (v: unknown) => (v == null ? "" : String(v));
  const own = (record: Record<string, unknown>, key: string) =>
    Object.prototype.hasOwnProperty.call(record, key) ? record[key] : undefined;
  return {
    effective: g.effective_from,
    provenance: g.provenance,
    close: g.snapshot.close,
    cash: g.snapshot.cash,
    buffer: g.assumptions.buffer,
    downside: g.assumptions.downside_payout_factor,
    lag: str(g.assumptions.settlement_lag_days),
    cost: str(g.assumptions.purchase_cost_per_km),
    through: g.settlements?.through || "",
    obligations: g.obligations.map((o) => ({
      ...o,
      paid: str(o.paid),
      observed_on: str(o.observed_on),
      payment_reference: str(o.payment_reference),
      scheduled_plan_id: str(o.scheduled_plan_id),
      earmark: str(own(g.snapshot.earmarks, o.id)),
      baseline: str(own(g.snapshot.paid_at_close, o.id)),
    })),
    dates: g.work_dates.map((x) => ({ ...x, maximum_km: str(x.maximum_km) })),
    receipts: (g.settlements?.receivables || []).map((x) => ({
      ...x,
      expected_on: str(x.expected_on),
    })),
  };
}
export const budgetFields = [
  "month",
  "currency",
  "policy_version",
  "as_of",
  "state",
  "capacity",
  "required_km",
  "emi_colours",
  "shared_fields",
];
export const programmeFields = [
  "safety",
  "maintenance",
  "carbon",
  "pending_trips",
  "source_through",
];
export type Head<T> = {
  revision: number;
  recorded_at: string;
  command_hash: string;
} & T;
export type Consent = Head<{
  active: boolean;
  granted: boolean;
  scope: string;
  share_id: string | null;
  shared_fields: string[];
}>;
export type History = { entries: Data[]; next_offset: number | null };
export type Workday = {
  classification: string;
  all_work_km: string | null;
  all_distance_complete: boolean;
  deadhead_km: string | null;
  full_energy_cost: string | null;
  energy_reference: string | null;
  earnings_complete: boolean;
  expenses_complete: boolean;
  cash_receipts: string | null;
  additional_cash_out: string | null;
  other_expenses_reviewed: boolean;
  excluded_obligation_expenses: Record<string, string>;
  evidence_reference: string;
  provenance: string;
};
export function newDay(): Workday {
  return {
    classification: "incomplete",
    all_work_km: null,
    all_distance_complete: false,
    deadhead_km: null,
    full_energy_cost: null,
    energy_reference: null,
    earnings_complete: false,
    expenses_complete: false,
    cash_receipts: null,
    additional_cash_out: null,
    other_expenses_reviewed: false,
    excluded_obligation_expenses: {},
    evidence_reference: "",
    provenance: "driver_declared",
  };
}
export function sharedProjection(data: Data, fields: string[]) {
  return Object.fromEntries(
    fields
      .filter((key) => Object.prototype.hasOwnProperty.call(data, key))
      .map((key) => [key, data[key]])
  );
}

type Review = {
  partner_id: string;
  asset_id: string;
  month: string;
  case_id: string;
  expected_revision: number;
  evidence_reference: string;
};
const reviewPrefix = "trickee-case-v1:";
export function parseReview(
  value: string,
  partner: string,
  month: string
): Review {
  if (value.length > 1600 || !value.startsWith(reviewPrefix))
    throw Error("Enter the review reference copied by the driver.");
  let r: Review;
  try {
    r = JSON.parse(value.slice(reviewPrefix.length));
  } catch {
    throw Error("Incomplete review reference.");
  }
  if (
    !r ||
    typeof r !== "object" ||
    Object.keys(r).sort().join(",") !==
      "asset_id,case_id,evidence_reference,expected_revision,month,partner_id" ||
    r.partner_id !== partner ||
    r.month !== month ||
    typeof r.case_id !== "string" ||
    typeof r.asset_id !== "string" ||
    typeof r.evidence_reference !== "string" ||
    !r.evidence_reference.trim() ||
    r.evidence_reference.length > 160 ||
    !Number.isSafeInteger(r.expected_revision) ||
    r.expected_revision < 1
  )
    throw Error(
      "Review reference does not match this company, month or submitted case."
    );
  keySegment(r.asset_id);
  keySegment(r.case_id);
  return r;
}
export function reviewPacket(
  sc: { partner: string; asset: string; month: string },
  c: Data
) {
  if (c.current_state !== "submitted" || c.month !== sc.month)
    throw Error("Refresh a submitted case before sharing a review reference.");
  const value =
    reviewPrefix +
    JSON.stringify({
      partner_id: sc.partner,
      asset_id: sc.asset,
      month: c.month,
      case_id: c.case_id,
      expected_revision: c.revision,
      evidence_reference: c.evidence_reference,
    });
  parseReview(value, sc.partner, sc.month);
  return value;
}

export function availableCash(cash: string, earmarks: string[]): string | null {
  // The API caps each amount at 999999999999.99. Integer cents fit exactly in a JS number.
  const cents = (s: string) => {
    if (!/^\d{1,12}(?:\.\d{1,2})?$/.test(s)) return null;
    const [whole, fraction = ""] = s.split(".");
    return Number(whole) * 100 + Number(fraction.padEnd(2, "0"));
  };
  let available = cents(cash);
  if (available === null) return null;
  for (const earmark of earmarks) {
    if (earmark === "") continue;
    const amount = cents(earmark);
    if (amount === null || amount > available) return null;
    available -= amount;
  }
  return (
    Math.floor(available / 100) + "." + String(available % 100).padStart(2, "0")
  );
}
