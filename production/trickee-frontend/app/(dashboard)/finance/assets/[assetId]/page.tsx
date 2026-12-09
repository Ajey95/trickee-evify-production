"use client";
import { Suspense } from "react";
import { useParams, useSearchParams } from "next/navigation";
import { DealerPage } from "@/components/finance/DealerPage";
function AccountPage() {
  const { assetId } = useParams<{ assetId: string }>();
  const search = useSearchParams();
  return <DealerPage key={`${assetId}:${search}`} assetId={assetId} />;
}
export default function AssetPage() {
  return (
    <Suspense fallback={<p role="status">Loading account…</p>}>
      <AccountPage />
    </Suspense>
  );
}
