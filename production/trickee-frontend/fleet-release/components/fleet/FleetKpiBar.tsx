import React from "react";
import { Card } from "@/fleet-release/components/ui/Card";
import { Zap, Battery, AlertTriangle, Power } from "lucide-react";
import { Vehicle } from "@/fleet-release/types";
import type { FleetDataset } from '@/fleet-release/types/fleet-dataset';
import { observedSoc, reportedTimestamp } from '@/fleet-release/lib/observed-telemetry';

interface FleetKpiBarProps {
  vehicles?: Vehicle[];
  dataset?: FleetDataset | null;
}

export const FleetKpiBar = ({ vehicles = [], dataset }: FleetKpiBarProps) => {
  if (dataset) {
    const soc = dataset.vehicles.flatMap(v => v.presentation?.estimated_soc == null ? [] : [v.presentation.estimated_soc]);
    return <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">{[
      ['Dataset vehicles', dataset.vehicles.length],
      ['Demo closing SOC', soc.length ? `${(soc.reduce((a,b)=>a+b,0)/soc.length).toFixed(1)}%` : 'Select a work period'],
      ['Demo low battery estimates', soc.filter(s=>s<25).length],
      ['Demo charging stops (last workday)', dataset.vehicles.reduce((n,v)=>n+(v.presentation?.charging_stops||0),0)],
    ].map(([label,value])=><Card key={label} className="p-4"><p className="text-2xl font-bold">{value}</p><p className="text-xs text-text-dim">{label}</p></Card>)}<p className="col-span-full text-xs text-text-dim">Battery estimates use closing battery inventory in the finance demo work ledger. Historical and illustrative; no live telemetry or driving permission.</p></div>;
  }
  const telemetry = vehicles.flatMap(vehicle => {
    const reading = vehicle.latest_telemetry || vehicle.latest;
    return reading ? [reading] : [];
  });
  const observations = telemetry.flatMap(reading => {
    const observation = observedSoc(reading);
    return observation ? [observation] : [];
  });
  const dated = telemetry.flatMap(reading => {
    const recorded = reportedTimestamp(reading.recorded_at);
    return recorded === null ? [] : [{ reading, recorded }];
  });
  const avgSoc = observations.length
    ? observations.reduce((sum, reading) => sum + reading.value, 0) / observations.length : null;
  const lowSoc = observations.length ? observations.filter(reading => reading.value < 25).length : null;
  const knownCharging = dated.filter(({ reading }) => typeof reading.charge_plug === 'boolean');
  const charging = knownCharging.length ? knownCharging.filter(({ reading }) => reading.charge_plug === true).length : null;
  const stats = [
    { label: "Total Vehicles", value: String(vehicles.length).padStart(2, "0"), icon: Zap, color: "text-accent-teal" },
    { label: "Recorded fleet SOC", value: avgSoc === null ? 'Unavailable' : `${avgSoc.toFixed(1)}%`, icon: Battery, color: "text-accent-teal" },
    { label: "Recorded low SOC", value: lowSoc === null ? 'Unavailable' : String(lowSoc).padStart(2, "0"), icon: AlertTriangle, color: "text-accent-amber" },
    { label: "Recorded charging", value: charging === null ? 'Unavailable' : String(charging).padStart(2, "0"), icon: Power, color: "text-accent-magenta" },
  ];

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
      {stats.map((stat) => (
        <Card key={stat.label} className="flex items-center gap-4 py-4 px-6 border-bg-border/40">
          <div className={`p-3 rounded-xl bg-bg-primary border border-bg-border`}>
            <stat.icon className={`w-6 h-6 ${stat.color}`} />
          </div>
          <div>
            <p className="kpi-label">{stat.label}</p>
            <p className="kpi-value text-2xl">{stat.value}</p>
          </div>
        </Card>
      ))}
      <p className="col-span-full -mt-3 text-xs text-text-dim">
        {dated.length ? `Oldest row recorded ${new Date(Math.min(...dated.map(row => row.recorded))).toLocaleString()}. ` : 'No dated observations. '}
        Dated observations; no driving permission.
      </p>
    </div>
  );
};
