"use client";
import { useState } from "react";
import { FinanceEarningsView } from "@/components/finance/FinanceEarningsView";
import { inputClass } from "@/components/finance/FinanceWorkspace";

export function FinanceAdminEarnings({
  partnerId,
  timezone,
}: {
  partnerId: string;
  timezone: string;
}) {
  const [open, setOpen] = useState(false),
    [days, setDays] = useState(30),
    [end, setEnd] = useState(() => new Date().toISOString());
  return (
    <details
      className="border-t border-bg-border pt-5"
      onToggle={(e) => {
        setOpen(e.currentTarget.open);
        if (e.currentTarget.open) setEnd(new Date().toISOString());
      }}
    >
      <summary className="cursor-pointer font-medium">
        Review daily earnings, expenses and trip amounts
      </summary>
      {open && (
        <div className="mt-5 space-y-5">
          <label className="block max-w-xs text-xs text-text-dim">
            Review period
            <select
              className={inputClass + " mt-1"}
              value={days}
              onChange={(e) => setDays(Number(e.target.value))}
            >
              {[7, 30, 90].map((d) => (
                <option key={d} value={d}>
                  Last {d} days
                </option>
              ))}
            </select>
          </label>
          <FinanceEarningsView
            partnerId={partnerId}
            timezone={timezone}
            start={new Date(
              new Date(end).getTime() - days * 86400000
            ).toISOString()}
            end={end}
          />
        </div>
      )}
    </details>
  );
}
