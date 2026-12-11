"use client";
import { useEffect, useRef, useState } from "react";
import { downloadAuthenticated, fetcher } from "@/lib/api";
import { inputClass, useFinance } from "./FinanceWorkspace";

export function ImportStatement({
  revision,
  saved,
}: {
  revision: string | null;
  saved: () => void;
}) {
  const { partnerId, asOf } = useFinance();
  const [source, setSource] = useState(""),
    [at, setAt] = useState(""),
    [note, setNote] = useState(""),
    [csv, setCsv] = useState(""),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  const [preview, setPreview] = useState<{
    signature: string;
    rows: number;
    accounts: number;
    input_hash: string;
    omitted_unresolved?: number;
  } | null>(null);
  const live = useRef(true),
    locked = useRef(false);
  useEffect(() => {
    live.current = true;
    return () => {
      live.current = false;
    };
  }, []);
  const payload = {
    partner_id: partnerId,
    source_ref: source,
    source_as_of: at + ":00Z",
    revision_note: note,
    expected_revision: revision,
    provenance: ["isolated-programme-demo", "dealer-finance-demo"].includes(
      partnerId,
    )
      ? "declared_scenario"
      : "lender_statement",
    csv_text: csv,
  };
  const signature = JSON.stringify(payload);
  const submit = async (apply: boolean) => {
    if (locked.current || asOf) return;
    locked.current = true;
    setBusy(true);
    setError("");
    try {
      if (apply && preview?.signature !== signature)
        throw new Error("Preview this exact statement before importing.");
      const r = await fetcher<{
        rows: number;
        accounts: number;
        input_hash: string;
        omitted_unresolved?: number;
      }>(`/admin/finance/emi/${apply ? "import" : "preview"}`, {
        method: "POST",
        body: signature,
        cacheTtlMs: 0,
      });
      if (!live.current) return;
      if (!r.success) throw new Error(r.error || "Statement was not accepted");
      if (apply) {
        setPreview(null);
        setCsv("");
        saved();
        window.dispatchEvent(new Event("trickee:finance-refresh"));
      } else setPreview({ ...r.data, signature });
    } catch (e) {
      if (live.current) setError((e as Error).message);
    } finally {
      locked.current = false;
      if (live.current) setBusy(false);
    }
  };
  return (
    <details className="mt-5 border-t border-bg-border pt-4">
      <summary className="cursor-pointer font-medium">
        Import or correct a repayment statement
      </summary>
      <p className="mt-3 text-sm text-text-dim">
        Upload the company repayment statement with its reference and date.
        Earlier statements are retained.
      </p>
      {asOf && (
        <p role="status" className="mt-2 text-sm text-accent-amber">
          Exit historical replay before importing current lender records.
        </p>
      )}
      <fieldset
        disabled={busy || Boolean(asOf)}
        className="mt-3 grid gap-3 sm:grid-cols-2"
      >
        <label className="text-sm">
          Statement / KFS reference
          <input
            className={inputClass + " mt-1"}
            value={source}
            onChange={(e) => setSource(e.target.value)}
            maxLength={240}
          />
        </label>
        <label className="text-sm">
          Statement as of (UTC)
          <input
            type="datetime-local"
            className={inputClass + " mt-1"}
            value={at}
            onChange={(e) => setAt(e.target.value)}
          />
        </label>
        <label className="text-sm sm:col-span-2">
          What was reviewed or corrected?
          <input
            className={inputClass + " mt-1"}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            maxLength={500}
          />
        </label>
        <label className="text-sm sm:col-span-2">
          Repayment CSV
          <input
            type="file"
            accept=".csv,text/csv"
            className="mt-2 block w-full rounded-lg border border-bg-border p-3"
            onChange={async (e) => {
              const file = e.target.files?.[0];
              setPreview(null);
              setError("");
              if (!file) {
                setCsv("");
                return;
              }
              if (file.size > 1_000_000) {
                setError("Choose a CSV smaller than 1 MB.");
                setCsv("");
                return;
              }
              setCsv(await file.text());
            }}
          />
        </label>
        <div className="flex flex-wrap gap-2 sm:col-span-2">
          <button
            type="button"
            className="min-h-11 rounded-lg border border-bg-border px-3 text-sm"
            onClick={() =>
              void downloadAuthenticated(
                `/finance/emi/template.csv?${new URLSearchParams({ partner_id: partnerId })}`,
                "trickee-repayment-template.csv",
                () => live.current,
              ).catch((e) => {
                if (live.current) setError(e.message);
              })
            }
          >
            Download scoped CSV template
          </button>
          {revision && (
            <button
              type="button"
              className="min-h-11 rounded-lg border border-bg-border px-3 text-sm"
              onClick={() =>
                void downloadAuthenticated(
                  `/finance/emi/export.csv?${new URLSearchParams({ partner_id: partnerId, statement: "true" })}`,
                  "trickee-current-repayment-input.csv",
                  () => live.current,
                ).catch((e) => {
                  if (live.current) setError(e.message);
                })
              }
            >
              Download current import CSV
            </button>
          )}
          <button
            type="button"
            disabled={!csv || !source || !note || !at}
            className="min-h-11 rounded-lg border border-bg-border px-3 text-sm disabled:opacity-40"
            onClick={() => void submit(false)}
          >
            Preview statement
          </button>
          <button
            type="button"
            disabled={preview?.signature !== signature}
            className="min-h-11 rounded-lg border border-accent-teal px-3 text-sm disabled:opacity-40"
            onClick={() => void submit(true)}
          >
            Import previewed statement
          </button>
        </div>
      </fieldset>
      {preview?.signature === signature && (
        <p role="status" className="mt-3 text-sm">
          Validated {preview.rows} instalments across {preview.accounts}{" "}
          accounts. {preview.omitted_unresolved || 0} previously unresolved
          instalments would remain unknown if omitted.{" "}
          {payload.provenance === "declared_scenario"
            ? "Isolated demonstration only."
            : "Statement supplied for review."}
        </p>
      )}
      {error && (
        <p role="alert" className="mt-3 text-sm text-accent-amber">
          {error}
        </p>
      )}
    </details>
  );
}
