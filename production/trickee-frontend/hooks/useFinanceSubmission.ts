"use client";

import { useLayoutEffect, useRef, useState } from "react";
import { createChargingSubmission } from "@/lib/finance-charging";

export function useFinanceSubmission() {
  const submission = useRef<ReturnType<typeof createChargingSubmission> | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useLayoutEffect(() => {
    const view = createChargingSubmission();
    submission.current = view;
    return () => {
      view.close();
      submission.current = null;
    };
  }, []);

  async function submit<Body extends object, Result>(
    path: string,
    build: () => Body,
    send: (body: Body & { action_id: string }, signal: AbortSignal) => Promise<Result>,
    onSaved: (result: Result) => void,
  ) {
    let attempt;
    try {
      attempt = submission.current?.start(path, build(), send);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Review the values and try again.");
      return;
    }
    if (!attempt) return;
    setBusy(true);
    setError("");
    try {
      const result = await attempt.result;
      if (attempt.isCurrent()) onSaved(result);
    } catch (failure) {
      if (attempt.isCurrent()) {
        setError(failure instanceof Error ? failure.message : "The update could not be saved. Try again.");
      }
    } finally {
      if (attempt.isCurrent()) setBusy(false);
    }
  }

  return { busy, error, submit };
}
