import { fetcher, downloadAuthenticated } from "@/lib/api";
import type { FinancePartner, FinancePortfolio, FinanceDetail, Assessment } from "@/types/finance";
const query = (params: Record<string, string | number | undefined>) => new URLSearchParams(Object.entries(params).filter(([,v]) => v !== undefined).map(([k,v]) => [k,String(v)])).toString();
export async function financeRead<T>(path: string, signal?: AbortSignal): Promise<T> {
  // Portfolio reads include the full dated activity ledger, like Fleet reads.
  const result = await fetcher<T>(path, { cacheTtlMs: 0, cache: "no-store", timeoutMs: 60_000, signal });
  if (!result.success) throw new Error(result.error || "Finance data unavailable");
  return result.data;
}
export const financeApi = {
  partners: (signal?: AbortSignal) => financeRead<FinancePartner[]>("/finance/partners", signal),
  portfolio: (partner_id: string, start: string, end: string, page: number, signal?: AbortSignal) => financeRead<FinancePortfolio>(`/finance/portfolio?${query({ partner_id, start, end, page })}`, signal),
  detail: (id: string, partner_id: string, start: string, end: string, signal?: AbortSignal) => financeRead<FinanceDetail>(`/finance/assets/${encodeURIComponent(id)}?${query({ partner_id, start, end })}`, signal),
  recommendations: (partner_id: string, start: string, end: string, page: number, signal?: AbortSignal) => financeRead<({id: string; label: string; assessment: Assessment})[]>(`/finance/recommendations?${query({ partner_id, start, end, page })}`, signal),
  export: (partner_id: string, start: string, end: string,current?:()=>boolean) => downloadAuthenticated(`/finance/export.csv?${query({partner_id,start,end})}`, "trickee-finance.csv",current),
  write: async <T = Record<string, unknown>>(path: string, body: unknown, method = "POST", signal?: AbortSignal) => {
    const result = await fetcher<T>(`/admin/finance${path}`, { method, body: JSON.stringify(body), cacheTtlMs: 0, signal });
    if (!result.success) throw new Error(result.error || "Finance update failed");
    return result.data;
  },
};
