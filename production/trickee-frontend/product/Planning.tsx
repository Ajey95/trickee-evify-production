import React, { useState } from "react";
import {
  P,
  query,
  newGoal,
  editGoal,
  goalBody,
  availableCash,
  coverageDays,
  nullable,
  newDay,
  actionId,
  type Goal,
  type GoalDraft,
  type Fields,
  type Head,
  type Asset,
  type Workday,
  type Data,
} from "./model";
import {
  useUI,
  useRead,
  useClient,
  useCommands,
  Notice,
  Facts,
  readEmpty,
} from "./ui";
import { Sharing } from "./Sharing";

export type Period = {
  asset: Asset;
  month: string;
  currency: string;
  today: string;
  version: number;
};
const obligationFields: Fields = {
  id: "Installment ID",
  kind: "Obligation type",
  due: "Due date",
  amount: "Face amount",
  baseline: "Paid at cash close",
  paid: "Cumulative payment reported",
  observed_on: "Payment observed on",
  payment_reference: "Payment reference",
  payment_funding: "Payment funding",
  scheduled_plan_id: "Optional linked EMI plan ID",
  earmark: "Cash earmarked at close",
};
const options: Record<string, string[]> = {
  kind: ["essentials", "emi", "fixed", "annual_insurance", "savings"],
  payment_funding: ["unknown", "tracked_cash"],
};
function Rows({
  name,
  rows,
  labels,
  update,
}: {
  name: string;
  rows: Fields[];
  labels: Fields;
  update: (v: Fields[]) => void;
}) {
  const { Section, Field, Button, Choose } = useUI();
  return (
    <Section title={name}>
      {rows.map((row, i) => (
        <Section key={i} title={name + " " + (i + 1)}>
          {Object.entries(labels).map(([k, label]) => {
            const props = {
              key: k,
              label,
              value: row[k],
              onChange: (v: string) =>
                update(rows.map((r, n) => (n === i ? { ...r, [k]: v } : r))),
            };
            return options[k] ? (
              <Choose
                key={k}
                label={label}
                value={props.value}
                onChange={props.onChange}
                options={options[k]}
              />
            ) : (
              <Field
                key={k}
                label={label}
                value={props.value}
                onChange={props.onChange}
                kind={
                  ["due", "observed_on", "expected_on", "day"].includes(k)
                    ? "date"
                    : [
                        "paid",
                        "amount",
                        "earmark",
                        "baseline",
                        "expected_km",
                        "maximum_km",
                      ].includes(k)
                    ? "decimal"
                    : "text"
                }
              />
            );
          })}
          <Button
            label={"Remove " + name + " " + (i + 1)}
            onPress={() => update(rows.filter((_, n) => n !== i))}
          />
        </Section>
      ))}
      <Button
        label={"Add " + name}
        onPress={() =>
          update([
            ...rows,
            Object.fromEntries(
              Object.keys(labels).map((k) => [
                k,
                options[k]?.[0] ?? (k === "id" ? actionId() : ""),
              ])
            ),
          ])
        }
      />
    </Section>
  );
}
function GoalEditor({
  period,
  head,
  refresh,
}: {
  period: Period;
  head: Head<{ goal: Goal }> | null;
  refresh: () => void;
}) {
  const { Section, Field, Choose, Status, Button, Text } = useUI();
  const [draft, set] = useState<GoalDraft>(() =>
    head ? editGoal(head.goal) : newGoal(period.month)
  );
  const update = <K extends keyof GoalDraft>(k: K, v: GoalDraft[K]) =>
    set((d) => ({ ...d, [k]: v }));
  const cmd = useCommands(
    JSON.stringify([
      period.asset.id,
      period.month,
      period.currency,
      head?.revision ?? 0,
    ])
  );
  const save = async () => {
    try {
      const result = await cmd.send(P + "/goal", "PUT", {
        ...goalBody(draft),
        month: period.month,
        currency: period.currency,
        asset_id: period.asset.id,
        expected_revision: head?.revision ?? 0,
      });
      if (result) refresh();
    } catch (e) {
      cmd.notify((e as Error).message);
    }
  };
  return (
    <Section title="Edit latest recorded goal">
      <Text>
        Revision {head?.revision ?? 0}. Cash includes earmarks. Leave unknown
        payments and quantities blank. Enter zero only when confirmed.
      </Text>
      <Choose
        label="Goal source"
        value={draft.provenance}
        options={["driver_declared", "demo"]}
        onChange={(v) => update("provenance", v)}
      />
      {(
        [
          ["effective", "Effective from", "date"],
          ["close", "Closing cash date", "date"],
          ["cash", "Total closing cash", "decimal"],
          ["buffer", "Cash buffer", "decimal"],
          ["downside", "Downside receipt factor (0 to 1)", "decimal"],
          ["lag", "Settlement lag in days", "integer"],
          ["cost", "Cash purchase cost per km", "decimal"],
          ["through", "Outstanding receipt schedule through", "date"],
        ] as const
      ).map(([k, label, kind]) => (
        <Field
          key={k}
          label={label}
          kind={kind}
          value={draft[k]}
          onChange={(v) => update(k, v)}
        />
      ))}
      <Text>
        Available outside earmarks ·{" "}
        {availableCash(
          draft.cash,
          draft.obligations.map((o) => o.earmark)
        ) ?? "Unknown"}{" "}
        {period.currency}
      </Text>
      <Rows
        name="Obligation"
        rows={draft.obligations}
        labels={obligationFields}
        update={(v) => update("obligations", v)}
      />
      <Rows
        name="Outstanding receipt"
        rows={draft.receipts}
        labels={{
          id: "Receipt ID",
          amount: "Outstanding amount",
          expected_on: "Expected payment date",
        }}
        update={(v) => update("receipts", v)}
      />
      <Rows
        name="Planned work date"
        rows={draft.dates}
        labels={{
          day: "Work date",
          expected_km: "Expected work km",
          maximum_km: "Maximum work km",
        }}
        update={(v) => update("dates", v)}
      />
      <Button
        label="Save goal"
        disabled={cmd.busy || cmd.conflict}
        onPress={save}
      />
      <Status>{cmd.message}</Status>
      {cmd.conflict && <Button label="Reload latest goal" onPress={refresh} />}
    </Section>
  );
}
const qtyFields = {
  all_work_km: "All work distance (km), including unpaid and off-trip",
  deadhead_km: "Deadhead distance within total (km)",
  full_energy_cost: "Whole-shift energy cost",
  cash_receipts: "Cash received including earlier collections",
  additional_cash_out:
    "Additional cash out excluding separately recorded expenses, charges and obligation payments",
};
const checkFields = {
  all_distance_complete: "All work distance is complete",
  earnings_complete: "Earnings are complete",
  expenses_complete: "Expenses are complete",
  other_expenses_reviewed: "Other expenses reviewed",
};
function DayEditor({
  day,
  period,
  head,
  refresh,
}: {
  day: string;
  period: Period;
  head: Head<{ workday: Workday }> | null;
  refresh: () => void;
}) {
  const { Section, Choose, Field, Check, Button, Status } = useUI();
  const [d, set] = useState<Workday>(() =>
    head ? { ...newDay(), ...head.workday } : newDay()
  );
  const [links, setLinks] = useState<Fields[]>(() =>
    Object.entries(d.excluded_obligation_expenses).map(
      ([expense, obligation]) => ({ expense, obligation })
    )
  );
  const update = <K extends keyof Workday>(k: K, v: Workday[K]) =>
    set((s) => ({ ...s, [k]: v }));
  const cmd = useCommands(day);
  const save = async () => {
    if (
      links.some((l) => !l.expense || !l.obligation) ||
      new Set(links.map((l) => l.expense)).size !== links.length
    ) {
      cmd.notify(
        "Enter a unique expense ID and its obligation ID for each link."
      );
      return;
    }
    const r = await cmd.send(P + "/workday", "PUT", {
      ...d,
      asset_id: period.asset.id,
      day,
      currency: period.currency,
      expected_revision: head?.revision ?? 0,
      excluded_obligation_expenses: Object.fromEntries(
        links.map((l) => [l.expense, l.obligation])
      ),
    });
    if (r) refresh();
  };
  return (
    <Section title={"Workday " + day + " · revision " + (head?.revision ?? 0)}>
      <Choose
        label="Classification"
        value={d.classification}
        options={["worked", "no_work", "incomplete"]}
        onChange={(v) => update("classification", v)}
      />
      <Choose
        label="Workday source"
        value={d.provenance}
        options={["driver_declared", "demo"]}
        onChange={(v) => update("provenance", v)}
      />
      {Object.entries(qtyFields).map(([k, label]) => (
        <Field
          key={k}
          label={label}
          kind="decimal"
          value={d[k as keyof typeof qtyFields] ?? ""}
          onChange={(v) => update(k as keyof typeof qtyFields, nullable(v))}
        />
      ))}
      {Object.entries(checkFields).map(([k, label]) => (
        <Check
          key={k}
          label={label}
          value={d[k as keyof typeof checkFields]}
          onChange={(v) => update(k as keyof typeof checkFields, v)}
        />
      ))}
      <Field
        label="Full-day energy evidence reference"
        value={d.energy_reference ?? ""}
        onChange={(v) => update("energy_reference", nullable(v))}
      />
      <Field
        label="Workday evidence reference"
        value={d.evidence_reference}
        onChange={(v) => update("evidence_reference", v)}
      />
      <Rows
        name="Linked expense"
        rows={links}
        labels={{ expense: "Expense entry ID", obligation: "Obligation ID" }}
        update={setLinks}
      />
      <Button
        label="Save workday"
        disabled={cmd.busy || cmd.conflict}
        onPress={save}
      />
      <Status>{cmd.message}</Status>
      {cmd.conflict && <Button label="Reload workday" onPress={refresh} />}
    </Section>
  );
}
function dayPath(p: Period, day: string) {
  return query(P + "/workday", {
    asset_id: p.asset.id,
    day,
    currency: p.currency,
  });
}
function Workdays({
  period,
  issues,
  updated,
}: {
  period: Period;
  issues: Data;
  updated: () => void;
}) {
  const { Text, Section, Button, Field, Check, Status } = useUI();
  const days = coverageDays(period.month, period.today);
  const [day, setDay] = useState(days[0]),
    [version, bump] = useState(0),
    [selected, setSelected] = useState<string[]>([]),
    [proof, setProof] = useState(""),
    [earnings, attestEarnings] = useState(false),
    [expenses, attestExpenses] = useState(false),
    [results, report] = useState<Fields>({});
  const [busy, working] = useState(false);
  const read = useRead<Head<{ workday: Workday }>>(
    dayPath(period, day),
    version,
    true
  );
  const client = useClient(),
    batch = useCommands("no-work");
  // A shortcut only creates missing dates. Existing declarations require the full editor.
  async function apply() {
    if (busy || !proof.trim()) return;
    working(true);
    for (const date of selected) {
      if (!client.current()) break;
      try {
        const old = await readEmpty<Head<{ workday: Workday }>>(
          client,
          dayPath(period, date)
        );
        if (!client.current()) break;
        if (old) {
          report((r) => ({
            ...r,
            [date]: "Recorded revision " + old.revision + " — review in editor",
          }));
          continue;
        }
        const body = {
          ...newDay(),
          asset_id: period.asset.id,
          currency: period.currency,
          day: date,
          expected_revision: 0,
          classification: "no_work",
          all_work_km: "0",
          all_distance_complete: true,
          earnings_complete: earnings,
          expenses_complete: expenses,
          evidence_reference: proof,
        };
        const saved = await batch.send<Head<object>>(
          P + "/workday",
          "PUT",
          body
        );
        if (!client.current()) break;
        report((r) => ({
          ...r,
          [date]: saved
            ? "Recorded revision " + saved.revision
            : "Unconfirmed — review or retry",
        }));
        if (!saved) break;
      } catch (e) {
        if (client.current())
          report((r) => ({ ...r, [date]: (e as Error).message }));
        break;
      }
    }
    if (client.current()) {
      working(false);
      bump((v) => v + 1);
      updated();
    }
  }
  return (
    <Section title="Previous 28 completed local dates">
      <Text>
        Select a date to review its workday. Tick only dates you confirm had no
        work.
      </Text>
      {days.map((date) => (
        <Section key={date}>
          <Button label={"Edit " + date} onPress={() => setDay(date)} />
          <Text>
            {Array.isArray(issues[date])
              ? (issues[date] as string[]).join(", ")
              : "Review evidence"}
          </Text>
          <Check
            label={"Confirm no work " + date}
            value={selected.includes(date)}
            onChange={(v) =>
              setSelected((d) =>
                v ? [...d, date] : d.filter((x) => x !== date)
              )
            }
          />
          {results[date] && <Status>{results[date]}</Status>}
        </Section>
      ))}
      <Check
        label="Earnings are complete for every selected date"
        value={earnings}
        onChange={attestEarnings}
      />
      <Check
        label="Expenses are complete for every selected date"
        value={expenses}
        onChange={attestExpenses}
      />
      <Field
        label="Evidence reference for selected no-work days"
        value={proof}
        onChange={setProof}
      />
      <Button
        label={"Record " + selected.length + " selected no-work dates"}
        disabled={busy || !selected.length || !proof.trim() || batch.conflict}
        onPress={apply}
      />
      <Status>{batch.message}</Status>
      {batch.conflict && (
        <Button
          label="Review conflicting day"
          onPress={() => {
            batch.clearConflict();
            bump((v) => v + 1);
          }}
        />
      )}
      <Notice read={read} />
      {(read.data || read.missing) && (
        <DayEditor
          key={day + version}
          day={day}
          period={period}
          head={read.data}
          refresh={() => {
            bump((v) => v + 1);
            updated();
          }}
        />
      )}
    </Section>
  );
}
export function Planning({ period }: { period: Period }) {
  const { Section, Text, Button } = useUI(),
    [tab, tabTo] = useState("Forecast"),
    [version, refresh] = useState(0);
  const params = {
    asset_id: period.asset.id,
    month: period.month,
    currency: period.currency,
  };
  const head = useRead<Head<{ goal: Goal }>>(
    query(P + "/goal", { ...params, latest_recorded: true }),
    version,
    true
  );
  const effective = useRead<Head<{ goal: Goal }>>(
    query(P + "/goal", params),
    version,
    true
  );
  const forecast = useRead<Data>(query(P + "/forecast", params), version, true);
  const issues = (forecast.data?.calibration as Data | undefined)
    ?.issues_by_date as Data | undefined;
  return (
    <Section title="Work plan">
      <Text>
        Private financial estimate. Driving decisions and safety holds remain
        with the operational supervisor.
      </Text>
      {["Forecast", "Goal", "Workdays", "Sharing"].map((x) => (
        <Button key={x} label={x} onPress={() => tabTo(x)} />
      ))}
      {tab === "Forecast" && (
        <>
          <Notice read={forecast} />
          {forecast.data && (
            <Facts
              data={Object.fromEntries(
                [
                  "state",
                  "capacity",
                  "data_through",
                  "finance_data_through",
                  "provenance",
                  "remaining_gap",
                  "required_km",
                  "unallocated_km",
                  "first_shortage",
                  "reasons",
                  "daily",
                  "weekly",
                  "obligations",
                  "calibration",
                  "achieved_since_close",
                  "snapshot",
                  "assumptions",
                  "settlements",
                ].map((k) => [k, forecast.data![k]])
              )}
            />
          )}
        </>
      )}
      {tab === "Goal" && (
        <>
          <Notice read={effective} />
          <Text>
            Effective goal revision ·{" "}
            {effective.data?.revision ?? "None confirmed"} ·{" "}
            {effective.data?.goal.effective_from ?? "Unknown"}
          </Text>
          <Notice read={head} />
          {head.data && (
            <Text>
              Latest recorded revision · {head.data.revision} ·{" "}
              {head.data.goal.effective_from > period.today
                ? "Future effective"
                : "Effective from"}{" "}
              {head.data.goal.effective_from}
            </Text>
          )}
          {(head.missing || head.data) && (
            <GoalEditor
              key={version}
              head={head.data}
              period={period}
              refresh={() => refresh((v) => v + 1)}
            />
          )}
        </>
      )}
      {tab === "Workdays" && (
        <Workdays
          period={period}
          issues={issues || {}}
          updated={() => refresh((v) => v + 1)}
        />
      )}
      {tab === "Sharing" && (
        <Sharing asset={period.asset.id} programme={false} />
      )}
    </Section>
  );
}
