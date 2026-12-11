"use client";
import { useSearchParams } from "next/navigation";

export function useFinanceView(parameter: string, choices: Record<string, string>, fallback: string) {
  const params = useSearchParams();
  const selected = params.get(parameter) || "";
  const value = Object.hasOwn(choices, selected) ? choices[selected] : fallback;
  const select = (label: string) => {
    const key = Object.keys(choices).find((key) => choices[key] === label);
    if (!key) return;
    const url = new URL(window.location.href);
    url.searchParams.set(parameter, key);
    // Next copies its router state; passing that state back would bypass URL-store updates.
    window.history.replaceState(null, "", url);
  };
  return [value, select] as const;
}
