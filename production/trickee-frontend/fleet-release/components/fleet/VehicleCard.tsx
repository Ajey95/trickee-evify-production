import React from "react";
import Link from "next/link";
import { Card } from "@/fleet-release/components/ui/Card";
import { Badge } from "@/fleet-release/components/ui/Badge";
import { Battery, MapPin, User, ArrowRight } from "lucide-react";
import { Vehicle } from "@/fleet-release/types";
import { observedSoc } from '@/fleet-release/lib/observed-telemetry';

interface VehicleCardProps {
  vehicle: Vehicle;
}

export const VehicleCard = ({ vehicle }: VehicleCardProps) => {
  const latest = vehicle.latest_telemetry || vehicle.latest;
  const observation = observedSoc(latest);
  const soc = observation?.value ?? null;
  const status = !observation ? 'Unknown' : latest?.charge_plug === true ? 'Recorded charging'
    : latest?.ignition_on === true && typeof latest.speed === 'number' && latest.speed > 3 ? 'Recorded driving'
    : 'Recorded observation';
  const driverName = vehicle.latest_driver?.full_name || "Unassigned";
  const location = typeof latest?.lat === 'number' && Number.isFinite(latest.lat) &&
    typeof latest?.lng === 'number' && Number.isFinite(latest.lng)
    ? `${latest.lat.toFixed(4)}, ${latest.lng.toFixed(4)} (recorded)` : 'GPS unavailable';
  
  const getSocColor = (val: number | null) => {
    if (val === null) return 'text-text-dim';
    if (val > 50) return "text-accent-green";
    if (val > 20) return "text-accent-amber";
    return "text-accent-red";
  };

  return (
    <Link href={`/vehicle/${vehicle.id}`}>
      <Card hover className="group h-full flex flex-col">
        <div className="flex justify-between items-start mb-6">
          <div>
            <h4 className="text-lg font-bold text-text-primary group-hover:text-accent-teal transition-colors">
              {vehicle.vehicle_code}
            </h4>
            <p className="text-xs text-text-dim uppercase tracking-wider mt-1">{vehicle.make} {vehicle.model}</p>
          </div>
          <Badge 
            variant="default"
            className="capitalize"
          >
            {status}
          </Badge>
        </div>

        <div className="flex items-end justify-between mb-6">
          <div className="space-y-1">
            <p className="kpi-label">Recorded SOC</p>
            <div className="flex items-baseline gap-1">
              <span className={`text-3xl font-bold font-mono ${getSocColor(soc)}`}>{soc === null ? 'Unavailable' : `${soc.toFixed(1).replace(/\.0$/, '')}%`}</span>
              <Battery className={`w-4 h-4 ${getSocColor(soc)} opacity-70`} />
            </div>
          </div>
          <div className="text-right">
            <p className="kpi-label">Current reserve</p>
            <p className="text-sm font-bold text-text-dim">Open vehicle to check</p>
          </div>
        </div>

        <div className="mt-auto space-y-3 pt-4 border-t border-bg-border/50">
          {observation && <p className="text-[10px] text-text-dim">Recorded {new Date(observation.recordedAt).toLocaleString()}. No driving permission.</p>}
          <div className="flex items-center gap-2 text-xs text-text-dim">
            <User className="w-3.5 h-3.5" />
            <span>Driver: <span className="text-text-primary">{driverName}</span></span>
          </div>
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-[10px] text-text-dim uppercase tracking-tighter">
              <MapPin className="w-3.5 h-3.5 text-accent-red opacity-50" />
              <span>{location}</span>
            </div>
            <ArrowRight className="w-4 h-4 text-accent-teal opacity-0 group-hover:opacity-100 transition-all translate-x-[-10px] group-hover:translate-x-0" />
          </div>
        </div>
      </Card>
    </Link>
  );
};
