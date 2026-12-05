"use client";
import { useFinance } from "@/components/finance/FinanceWorkspace";
import { FinanceEarningsView } from "@/components/finance/FinanceEarningsView";
export default function NetEarningsPage() {
  const { partnerId, partner, start, end, revision } = useFinance();
  return (
    <FinanceEarningsView
      partnerId={partnerId}
      timezone={partner?.timezone || "Asia/Kolkata"}
      start={start}
      end={end}
      revision={revision}
    />
  );
}
