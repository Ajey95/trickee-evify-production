"use client";
import { useEffect, useRef, useState } from "react";
import { useFinanceSubmission } from "@/hooks/useFinanceSubmission";
import { availableChargingSessions, chargingLocationLabel, chargingStatusLabels, expenseAuditNote, expenseChargingLink } from "@/lib/finance-charging";
import type { ChargingCost } from "@/types/finance-charging";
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
  chargingSessions,
  selectedExpenseId,
}: {
  row: DailyEconomics;
  partnerId: string;
  onSaved: () => void;
  onClose: () => void;
  chargingSessions: ChargingCost[];
  selectedExpenseId: string | null;
}) {
  const initialExpense = row.expenses.find((item) => item.entry_id === selectedExpenseId);
  const [category, setCategory] = useState<WorkExpense["category"]>(initialExpense?.category ?? "toll"),
    [amount, setAmount] = useState(initialExpense ? String(initialExpense.amount) : ""),
    [note, setNote] = useState(initialExpense?.charging_session_id ? "" : initialExpense?.note ?? ""),
    [editing, setEditing] = useState<WorkExpense | null>(initialExpense ?? null),
    [sessionId, setSessionId] = useState(initialExpense?.charging_session_id ?? "");
  const [earnings, setEarnings] = useState(!!row.coverage.earnings_complete),
    [expenses, setExpenses] = useState(!!row.coverage.expenses_complete),
    [energy, setEnergy] = useState(row.coverage.energy_cost_override ?? ""),
    [reference, setReference] = useState(row.coverage.energy_reference || "");
  const [newEntryId, setNewEntryId] = useState(() => crypto.randomUUID());
  const { busy, error, submit } = useFinanceSubmission();
  const reviewHeading = useRef<HTMLHeadingElement>(null);
  const activeLink = editing?.charging_session_id;
  const linkedPayment = !!(activeLink || (category === "charging" && sessionId));
  const linkedReceipt = chargingSessions.find((item) => item.session_id === activeLink);
  const availableSessions = availableChargingSessions(chargingSessions, row, editing);

  useEffect(() => {
    if (selectedExpenseId) reviewHeading.current?.focus();
  }, [selectedExpenseId]);

  const base = {
    asset_id: row.asset_id,
    partner_id: partnerId,
    owner_key: row.owner_key,
    local_date: row.date,
    currency: row.currency,
  };

  function selectExpense(item: WorkExpense | null) {
    setEditing(item);
    setAmount(item ? String(item.amount) : "");
    setNote(item?.charging_session_id ? "" : item?.note ?? "");
    setCategory(item?.category ?? "toll");
    setSessionId(item?.charging_session_id ?? "");
  }

  function saveExpense(voided = false) {
    void submit(
      "/economics/expenses",
      () => {
        const submittedCategory = voided && editing ? editing.category : category;
        const session = expenseChargingLink(chargingSessions, row, editing, submittedCategory, sessionId, voided);
        return {
          ...base,
          entry_id: editing?.entry_id ?? newEntryId,
          expected_revision: editing?.revision ?? 0,
          category: submittedCategory,
          amount: voided && editing ? String(editing.amount) : amount,
          note: expenseAuditNote(session, voided && editing && !session ? editing.note : note),
          is_void: voided,
          ...(session ? { charging_session_id: session } : {}),
        };
      },
      (body, signal) => economicsApi.write("/economics/expenses", body, "POST", signal),
      () => {
        setNewEntryId(crypto.randomUUID());
        selectExpense(null);
        onSaved();
      },
    );
  }
  return (
    <section className={panelClass + " space-y-5"}>
      <div className="flex justify-between gap-4">
        <div>
          <h2 ref={reviewHeading} tabIndex={-1} className="font-semibold">
            Review {row.date} · {row.driver_reference}
          </h2>
          <p className="mt-1 text-xs text-text-dim">
            {row.currency} · corrections retain their history
          </p>
        </div>
        <button className={button} onClick={onClose} disabled={busy}>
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
            saveExpense();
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
              disabled={busy || !!activeLink}
              onChange={(event) => {
                setCategory(event.target.value as WorkExpense["category"]);
                setSessionId("");
              }}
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
            {linkedPayment ? "Reason for recording, correcting or voiding this payment" : "Receipt or explanation"}
            <input
              required={linkedPayment}
              minLength={linkedPayment ? 3 : undefined}
              maxLength={255}
              className={inputClass + " mt-1"}
              value={note}
              onChange={(e) => setNote(e.target.value)}
            />
          </label>
          {category === "charging" && (
            <div className="space-y-2">
              {activeLink ? (
                <div className="rounded-lg border border-bg-border p-3 text-xs text-text-dim">
                  <p className="font-medium text-text-primary">Linked charging session</p>
                  <p className="mt-1">{linkedReceipt ? chargingLocationLabel(linkedReceipt.location) : "Existing session link"}</p>
                  <p className="mt-1">Void this payment before linking a replacement to a different session.</p>
                </div>
              ) : (
                <label className="block text-xs text-text-dim">
                  Charging session (optional)
                  <select className={inputClass + " mt-1"} value={sessionId} disabled={busy}
                    onChange={(event) => setSessionId(event.target.value)}>
                    <option value="">Standalone payment</option>
                    {availableSessions.map((session, index) => (
                      <option key={session.session_id} value={session.session_id}>
                        Charge {index + 1} · {chargingLocationLabel(session.location)} · {chargingStatusLabels[session.status]}
                        {session.amount != null ? ` · ${moneyText(session.amount, session.currency)}` : ""}
                      </option>
                    ))}
                  </select>
                </label>
              )}
              <p className="text-xs text-text-dim">Link a payment to replace the matching estimate. A standalone payment is counted separately.</p>
            </div>
          )}
          <div className="flex flex-wrap gap-3">
            <button disabled={busy || !amount} className={button}>
              Save expense
            </button>
            {editing && (
              <button
                type="button"
                className={button}
                disabled={busy}
                onClick={() => saveExpense(true)}
              >
                Void expense
              </button>
            )}
            {editing && <button type="button" className={button} disabled={busy} onClick={() => selectExpense(null)}>Cancel expense edit</button>}
          </div>
        </form>
        <form
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            void submit(
              "/economics/coverage",
              () => ({
                ...base,
                expected_revision: row.coverage_revision,
                earnings_complete: earnings,
                expenses_complete: expenses,
                energy_cost_override: energy === "" ? null : energy,
                energy_reference: reference,
              }),
              (body, signal) => economicsApi.write("/economics/coverage", body, "POST", signal),
              onSaved,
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
              type="button"
              disabled={busy}
              onClick={() => selectExpense(item)}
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
