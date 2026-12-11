"use client";
import { Suspense } from "react";
import { DealerAccounts } from "@/components/finance/DealerLists";
export default function Page() {
  return (
    <Suspense fallback={<p>Loading accounts…</p>}>
      <DealerAccounts />
    </Suspense>
  );
}
