import React from "react";
import type { FleetDatasetVehicle } from "@/fleet-release/types/fleet-dataset";

export function reportedSoh(vehicle?: FleetDatasetVehicle) {
  const signal = vehicle?.source_signals?.signals?.soh;
  if (signal?.status !== "provider_recorded" || signal.unit !== "%" ||
      typeof signal.value !== "number" || !Number.isFinite(signal.value) ||
      signal.value < 0 || signal.value > 100) return null;
  return signal;
}

export function sohLabel(vehicle?: FleetDatasetVehicle) {
  const signal = reportedSoh(vehicle);
  return signal ? signal.value!.toLocaleString("en-IN", { maximumFractionDigits: 2 }) + "%" : "Unavailable";
}

export function FleetBatteryHealth({ vehicles }: { vehicles: FleetDatasetVehicle[] }) {
  return <section aria-label="Battery state of health" className="rounded-xl border border-bg-border bg-bg-card p-5">
    <h2 className="text-xl font-bold">Battery state of health (SOH)</h2>
    <p className="mt-1 text-sm text-text-dim">Latest qualified provider reading for each vehicle in the selected period.</p>
    <div className="mt-4 max-h-96 overflow-auto" tabIndex={0} aria-label="Vehicle battery health table">
      <table className="w-full text-left text-sm">
        <thead className="sticky top-0 bg-bg-card"><tr>
          {["Vehicle", "Manufacturer", "Battery SOH", "Reading time (IST)"].map(label =>
            <th key={label} scope="col" className="p-2">{label}</th>)}
        </tr></thead>
        <tbody>{vehicles.map(vehicle => {
          const time = reportedSoh(vehicle)?.observed_at;
          return <tr key={vehicle.vehicle_id} className="border-t border-bg-border">
            <th scope="row" className="p-2">{vehicle.source_vehicle}</th><td className="p-2">{vehicle.oem}</td>
            <td className="p-2 font-semibold tabular-nums">{sohLabel(vehicle)}</td>
            <td className="p-2">{time && Number.isFinite(Date.parse(time)) ? new Date(time).toLocaleString("en-IN", {timeZone:"Asia/Kolkata"}) : "Unavailable"}</td>
          </tr>;
        })}</tbody>
      </table>
      {!vehicles.length && <p className="p-2">No vehicles in this selection.</p>}
    </div>
  </section>;
}
