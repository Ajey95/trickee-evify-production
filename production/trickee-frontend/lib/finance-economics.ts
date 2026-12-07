import { financeRead, financeApi } from "./finance-api";
import { downloadAuthenticated } from "./api";
import type {
  EconomicsAsset,
  EconomicsData,
  RateCard,
} from "@/types/finance-economics";
import type { ChargingCost, ChargingCostCommand, ChargingTariff, ChargingTariffCommand } from "@/types/finance-charging";
const query = (params: Record<string, string>) =>
  new URLSearchParams(params).toString();
export const economicsApi = {
  assets: (partner_id: string, signal?: AbortSignal) =>
    financeRead<EconomicsAsset[]>(
      `/finance/economics/assets?${query({ partner_id })}`,
      signal
    ),
  rates: (partner_id: string, signal?: AbortSignal) =>
    financeRead<RateCard[]>(
      `/finance/economics/rates?${query({ partner_id })}`,
      signal
    ),
  daily: (
    partner_id: string,
    asset_id: string,
    start_date: string,
    end_date: string,
    signal?: AbortSignal
  ) =>
    financeRead<EconomicsData>(
      `/finance/economics?${query({
        partner_id,
        asset_id,
        start_date,
        end_date,
      })}`,
      signal
    ),
  export: (
    partner_id: string,
    asset_id: string,
    start_date: string,
    end_date: string
  ) =>
    downloadAuthenticated(
      `/finance/economics/export.csv?${query({
        partner_id,
        asset_id,
        start_date,
        end_date,
      })}`,
      "finance-daily-net.csv"
    ),
  chargingTariffs: (partner_id: string, signal?: AbortSignal) =>
    financeRead<ChargingTariff[]>(
      `/admin/finance/economics/charging-tariffs?${query({ partner_id })}`,
      signal,
    ),
  publishChargingTariff: (command: ChargingTariffCommand, signal?: AbortSignal) =>
    financeApi.write<ChargingTariff>("/economics/charging-tariffs", command, "POST", signal),
  retireChargingTariff: (tariffId: string, command: { partner_id: string; action_id: string; note: string }, signal?: AbortSignal) =>
    financeApi.write<ChargingTariff>(`/economics/charging-tariffs/${encodeURIComponent(tariffId)}/retire`, command, "POST", signal),
  correctCharging: (sessionId: string, command: ChargingCostCommand, signal?: AbortSignal) =>
    financeApi.write<ChargingCost>(`/economics/charging/${encodeURIComponent(sessionId)}`, command, "POST", signal),
  write: financeApi.write,
};
export function financeDay(at: string, zone: string) {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: zone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(new Date(at));
  return ["year", "month", "day"]
    .map((key) => parts.find((p) => p.type === key)?.value)
    .join("-");
}
export function dayBefore(day: string, count: number) {
  const date = new Date(day + "T12:00:00Z");
  date.setUTCDate(date.getUTCDate() - count);
  return date.toISOString().slice(0, 10);
}
export const moneyText = (value: number | null | undefined, currency = "INR", maximumFractionDigits = 2) =>
  value == null
    ? "Unavailable"
    : new Intl.NumberFormat("en-IN", {
        style: "currency",
        currency,
        maximumFractionDigits,
      }).format(value);
