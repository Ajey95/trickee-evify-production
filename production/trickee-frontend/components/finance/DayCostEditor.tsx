"use client";
import { useRef, useState } from "react";
import { economicsApi, moneyText } from "@/lib/finance-economics";
import type { DailyEconomics, WorkExpense } from "@/types/finance-economics";
import { inputClass, panelClass } from "./FinanceWorkspace";
const button =
  "rounded-lg border border-bg-border px-4 py-2.5 text-sm disabled:opacity-40";
export function DayCostEditor({
  row,
  partnerId,
  onSaved,
  onClose,
}: {
  row: DailyEconomics;
  partnerId: string;
  onSaved: () => void;
  onClose: () => void;
}) {
  const [category, setCategory] = useState<WorkExpense["category"]>("toll"),
    [amount, setAmount] = useState(""),
    [note, setNote] = useState(""),
    [editing, setEditing] = useState<WorkExpense | null>(null);
  const [earnings, setEarnings] = useState(!!row.coverage.earnings_complete),
    [expenses, setExpenses] = useState(!!row.coverage.expenses_complete),
    [energy, setEnergy] = useState(row.coverage.energy_cost_override ?? ""),
    [reference, setReference] = useState(row.coverage.energy_reference || "");
  const [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const [newEntryId, setNewEntryId] = useState(() => crypto.randomUUID());
  const actions = useRef(new Map<string, string>());
  function actionFor(key: string) {
    const existing = actions.current.get(key);
    if (existing) return existing;
    const id = crypto.randomUUID();
    actions.current.set(key, id);
    return id;
  }
  const base = {
    asset_id: row.asset_id,
    partner_id: partnerId,
    owner_key: row.owner_key,
    local_date: row.date,
    currency: row.currency,
  };
  async function run(fn: () => Promise<unknown>) {
    setBusy(true);
    setError("");
    try {
      await fn();
      onSaved();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not save");
    } finally {
      setBusy(false);
    }
  }
  function expenseBody(voided = false) {
    return {
      ...base,
      entry_id: editing?.entry_id || newEntryId,
      action_id: actionFor(
        `expense:${editing?.entry_id || newEntryId}:${
          editing?.revision || 0
        }:${voided}`
      ),
      expected_revision: editing?.revision || 0,
      category,
      amount,
      note,
      is_void: voided,
    };
  }
  return (
    <section className={panelClass + " space-y-5"}>
      <div className="flex justify-between gap-4">
        <div>
          <h2 className="font-semibold">
            Review {row.date} · {row.driver_reference}
          </h2>
          <p className="mt-1 text-xs text-text-dim">
            {row.currency} · corrections retain their history
          </p>
        </div>
        <button className={button} onClick={onClose}>
          Close
        </button>
      </div>
      {error && (
        <p role="alert" className="text-sm text-accent-amber">
          {error}
        </p>
      )}
      <div className="grid gap-5 lg:grid-cols-2">
        <form
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            run(async () => {
              await economicsApi.write("/economics/expenses", expenseBody());
              setNewEntryId(crypto.randomUUID());
              setEditing(null);
              setAmount("");
              setNote("");
            });
          }}
        >
          <h3 className="text-sm font-medium">
            {editing ? "Correct expense" : "Add work expense"}
          </h3>
          <label className="block text-xs text-text-dim">
            Category
            <select
              className={inputClass + " mt-1"}
              value={category}
              onChange={(e) =>
                setCategory(e.target.value as WorkExpense["category"])
              }
            >
              {Object.entries({
                charging: "Charging payment (cash)",
                toll: "Toll",
                parking: "Parking",
                maintenance: "Maintenance",
                other: "Other work expense",
              }).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <label className="block text-xs text-text-dim">
            Amount
            <input
              required
              min="0"
              step=".01"
              type="number"
              className={inputClass + " mt-1"}
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
            />
          </label>
          <label className="block text-xs text-text-dim">
            Receipt or explanation
            <input
              maxLength={255}
              className={inputClass + " mt-1"}
              value={note}
              onChange={(e) => setNote(e.target.value)}
            />
          </label>
          <p className="text-xs text-text-dim">
            Charging payments affect cash left. The energy consumed for work is
            accounted for separately.
          </p>
          <div className="flex gap-3">
            <button disabled={busy || !amount} className={button}>
              Save expense
            </button>
            {editing && (
              <button
                type="button"
                className={button}
                disabled={busy}
                onClick={() =>
                  run(() =>
                    economicsApi.write("/economics/expenses", expenseBody(true))
                  )
                }
              >
                Void expense
              </button>
            )}
          </div>
        </form>
        <form
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            run(() =>
              economicsApi.write("/economics/coverage", {
                ...base,
                action_id: actionFor(`coverage:${row.coverage_revision}`),
                expected_revision: row.coverage_revision,
                earnings_complete: earnings,
                expenses_complete: expenses,
                energy_cost_override: energy === "" ? null : energy,
                energy_reference: reference,
              })
            );
          }}
        >
          <h3 className="text-sm font-medium">
            Day completeness and energy allocation
          </h3>
          <label className="flex gap-2 text-sm">
            <input
              type="checkbox"
              checked={earnings}
              onChange={(e) => setEarnings(e.target.checked)}
            />
            All work trips are classified, including unpaid travel
          </label>
          <label className="flex gap-2 text-sm">
            <input
              type="checkbox"
              checked={expenses}
              onChange={(e) => setExpenses(e.target.checked)}
            />
            All other work expenses are entered, including zero
          </label>
          <label className="block text-xs text-text-dim">
            Total work-energy cost (optional override)
            <input
              min="0"
              step=".01"
              type="number"
              className={inputClass + " mt-1"}
              value={energy}
              onChange={(e) => setEnergy(e.target.value)}
            />
          </label>
          <label className="block text-xs text-text-dim">
            Energy allocation reference
            <input
              required={energy !== ""}
              maxLength={255}
              className={inputClass + " mt-1"}
              value={reference}
              onChange={(e) => setReference(e.target.value)}
            />
          </label>
          <p className="text-xs text-text-dim">
            An override replaces calculated energy cost. It is not added on top.
            EMI and insurance stay separate.
          </p>
          <button className={button} disabled={busy}>
            Save day review
          </button>
        </form>
      </div>
      {row.expenses.length > 0 && (
        <div className="space-y-2 border-t border-bg-border pt-3">
          {row.expenses.map((item) => (
            <button
              key={item.entry_id}
              className="flex w-full justify-between gap-3 rounded-lg bg-bg-primary p-3 text-left text-sm"
              onClick={() => {
                setEditing(item);
                setAmount(String(item.amount));
                setNote(item.note);
                setCategory(item.category);
              }}
            >
              <span>
                {item.category} · {item.note || "No note"}
              </span>
              <span>{moneyText(item.amount, item.currency)} · Edit</span>
            </button>
          ))}
        </div>
      )}
    </section>
  );
}
