import React from "react";
import { Card } from "@/fleet-release/components/ui/Card";
import { Badge } from "@/fleet-release/components/ui/Badge";
import { Map, TriangleAlert } from "lucide-react";
import { Route as RouteType } from "@/fleet-release/types";
import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

interface RouteCompareCardsProps {
  routes: RouteType[];
  planning?:boolean;
  selectedRouteId?:string;
  onSelect?:(id:string)=>void;
}

export const RouteCompareCards = ({ routes,planning=false,selectedRouteId,onSelect }: RouteCompareCardsProps) => {
  const format = (value: number | null | undefined, digits: number) =>
    typeof value === 'number' && Number.isFinite(value) ? value.toFixed(digits) : 'Unavailable';
  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
      {routes.map((route) => {
        const feasible = route.is_feasible === true;
        return (
          <Card
            key={route.route_id}
            className={cn(
              "relative group overflow-hidden border-bg-border/60",
              route.rank === 1 && feasible && "border-accent-teal/50 bg-accent-teal/[0.02]",
              route.is_feasible === false && "border-accent-red/30 bg-accent-red/[0.02]"
            )}
          >
            {route.rank === 1 && feasible && (
              <div className="absolute top-0 right-0">
                <div className="bg-accent-teal text-bg-primary text-[10px] font-bold px-3 py-1 rounded-bl-lg uppercase tracking-widest">
                  Recommended
                </div>
              </div>
            )}
            {!feasible && (
              <div className="absolute top-0 right-0">
                <div className={cn("text-[10px] font-bold px-3 py-1 rounded-bl-lg uppercase tracking-widest", route.is_feasible === false ? 'bg-accent-red text-white' : 'bg-bg-border text-text-dim')}>
                  {route.is_feasible === false ? 'Review required' : 'Informational'}
                </div>
              </div>
            )}

            <div className="flex items-center gap-3 mb-6">
              <div
                className={cn(
                  "p-2 rounded-lg border",
                  route.rank === 1 && feasible
                    ? "bg-accent-teal/20 border-accent-teal/30 text-accent-teal"
                    : "bg-bg-primary border-bg-border text-text-dim"
                )}
              >
                {route.is_feasible === false ? <TriangleAlert className="w-5 h-5 text-accent-red" /> : <Map className="w-5 h-5" />}
              </div>
              <div>
                <h4 className="font-bold text-text-primary">{route.route_name}</h4>
                <p className="text-[11px] text-text-dim">{format(route.distance_km,2)} km | Rank #{route.rank}</p>
                {!feasible && (
                  <Badge variant={route.is_feasible === false ? 'error' : 'outline'} className="mt-2">
                    {route.feasibility_reason || "Current route eligibility is unavailable"}
                  </Badge>
                )}
              </div>
            </div>

            {onSelect&&<button type="button" aria-pressed={selectedRouteId===route.route_id} className="mb-4 rounded border border-bg-border px-3 py-2 text-sm" onClick={()=>onSelect(route.route_id)}>Show {route.route_name} on map</button>}
            <div className="space-y-4">
              <div className="flex justify-between items-end">
                <div>
                  <p className="kpi-label">{planning?'Estimated work duration':'Road ETA estimate'}</p>
                  <div className="flex items-baseline gap-1">
                    <span className="text-xl font-bold font-mono text-text-primary">
                      {format(route.personalized_eta_min, 1)}
                    </span>
                    <span className="text-xs text-text-dim">min</span>
                  </div>
                </div>
                <div className="text-right">
                  <p className="kpi-label">Energy Usage</p>
                  <div className="flex items-baseline gap-1 justify-end">
                    <span className={cn("text-xl font-bold font-mono", route.is_ev_optimal ? "text-accent-green" : "text-text-primary")}>
                      {format(route.ev_kwh_used, 2)}
                    </span>
                    <span className="text-xs text-text-dim">kWh</span>
                  </div>
                </div>
              </div>

              {typeof route.composite_score === 'number' && Number.isFinite(route.composite_score) && <div className="h-1.5 bg-bg-border rounded-full overflow-hidden">
                <div
                  className={cn(
                    "h-full transition-all duration-1000",
                    route.rank === 1 && feasible ? "bg-accent-teal" : !feasible ? "bg-accent-red" : "bg-bg-border"
                  )}
                  style={{ width: `${Math.min(100, Math.max(5, (1 / Math.max(route.composite_score, 0.1)) * 50))}%` }}
                />
              </div>}

              <div className="grid grid-cols-2 gap-4 pt-4 border-t border-bg-border/40">
                <div>
                  <p className="kpi-label">Estimated end SOC</p>
                  <p className={cn("text-sm font-bold font-mono", typeof route.soc_end_pct === 'number' && route.soc_end_pct < 10 ? "text-accent-red" : "text-text-primary")}>
                    {format(route.soc_end_pct, 1)}{typeof route.soc_end_pct === 'number' ? '%' : ''}
                  </p>
                  {typeof route.soc_required_pct === "number" && (
                    <p className="text-[10px] text-text-dim mt-1">Needs {route.soc_required_pct.toFixed(1)}%</p>
                  )}
                  {route.destination_charge_plan?.needed && (
                    <p className="text-[10px] text-accent-amber mt-1">
                      Charge {route.destination_charge_plan.charge_minutes??'Unavailable'} min
                    </p>
                  )}
                </div>
                <div className="text-right">
                  <p className="kpi-label">Stop-Go Index</p>
                  <p className="text-sm font-bold font-mono text-text-primary">{typeof route.stop_and_go_index === 'number' ? format(route.stop_and_go_index * 100, 0) : 'Unavailable'}</p>
                </div>
              </div>
            </div>
          </Card>
        );
      })}
    </div>
  );
};
