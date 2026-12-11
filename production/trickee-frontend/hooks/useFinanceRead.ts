"use client";
import { useEffect, useState } from "react";
import { financeRead } from "@/lib/finance-api";

export function useFinanceRead<T>(path: string | null, revision: number, scope = "") {
  const key = path ? `${scope}\n${path}` : null;
  const [result, setResult] = useState<{ key: string | null; data: T | null; error: string }>({ key: null, data: null, error: "" });
  useEffect(() => {
    const controller = new AbortController();
    if (!path) return;
    // Keep same-scope views mounted during refresh; never carry data into another scope.
    setResult((old) => ({ key, data: old.key === key ? old.data : null, error: "" }));
    financeRead<T>(path, controller.signal)
      .then((data) => { if (!controller.signal.aborted) setResult({ key, data, error: "" }); })
      .catch((error) => { if (!controller.signal.aborted) setResult({ key, data: null, error: error.message }); });
    return () => controller.abort();
  }, [path, key, revision]);
  return path && result.key === key ? result : { key, data: null, error: "" };
}
