"use client";

import type { ComponentProps } from "react";
import { inputClass } from "./FinanceWorkspace";

export const chargingButton =
  "min-h-10 rounded-lg border border-bg-border px-3 py-2 text-sm hover:border-accent-teal disabled:opacity-40";

export function ChargingField({ label, ...props }: ComponentProps<"input"> & { label: string }) {
  return (
    <label className="block text-xs text-text-dim">
      {label}
      <input {...props} className={inputClass + " mt-1"} />
    </label>
  );
}
