"use client";

import React, { useEffect, useMemo, useState } from "react";
import { History, Route as RouteIcon } from "lucide-react";
import { TripHistoryTable } from "@/fleet-release/components/driver/TripHistoryTable";
import { RoleGuard } from "@/fleet-release/components/layout/RoleGuard";
import { Card, CardContent } from "@/fleet-release/components/ui/Card";
import { api } from "@/lib/api";
import { useAuth } from "@/fleet-release/components/FleetAuthBridge";
import {DatasetTripHistory} from '@/fleet-release/components/vehicle/DatasetTripHistory';
import {TripActivityHistory} from '@/fleet-release/components/vehicle/TripActivityHistory';
import {useFleetWorkspace} from '@/fleet-release/components/fleet/FleetWorkspaceBoundary';
import { Driver } from "@/fleet-release/types";

export default function PastTripsPage() {
  const { user } = useAuth();
  const workspace=useFleetWorkspace();const [historyDate,setHistoryDate]=useState('');const activityDate=historyDate||workspace?.data.end||'';
  const [view,setView]=useState<'dataset'|'ledger'>('dataset');
  const [drivers, setDrivers] = useState<Driver[]>([]);
  const [selectedDriverId, setSelectedDriverId] = useState("");
  const [trips, setTrips] = useState<any[]>([]);
  const [tripsOwner,setTripsOwner]=useState('');const visibleTrips=tripsOwner===selectedDriverId?trips:[];
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active=true;
    async function loadDrivers() {
      setIsLoading(true);
      const result =
        user?.role === "driver"
          ? await api.drivers.me().then((response) => ({
              ...response,
              data: response.success ? [response.data] : [],
            }))
          : await api.drivers.list();

      if(!active)return;
      if (result.success) {
        setDrivers(result.data);
        setSelectedDriverId(result.data[0]?.id || "");
        setError("");
      } else {
        setError(result.error || "Unable to load driver list.");
      }
      setIsLoading(false);
    }

    if (user) loadDrivers();
    return()=>{active=false;};
  }, [user]);

  useEffect(() => {
    let active=true;
    async function loadTrips() {
      if (!selectedDriverId) {
        setTrips([]);
        return;
      }
      setIsLoading(true);
      const result = await api.drivers.trips(selectedDriverId, 50);
      if(!active)return;
      setTripsOwner(selectedDriverId);
      if (result.success) {
        setTrips(result.data);
        setError("");
      } else {
        setTrips([]);
        setError(result.error || "Unable to load trips.");
      }
      setIsLoading(false);
    }

    loadTrips();
    return()=>{active=false;};
  }, [selectedDriverId]);

  const selectedDriver = useMemo(
    () => drivers.find((driver) => driver.id === selectedDriverId),
    [drivers, selectedDriverId]
  );

  return (
    <RoleGuard allowedRoles={["trickee_admin", "fleet_operator", "driver"]}>
      <div className="space-y-5 pb-12 sm:space-y-8">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <h1 className="page-title mb-1">Past Trips</h1>
            <p className="text-text-dim">Trip routes, charging activity, SOC movement, energy, cost, savings, and nudge outcome.</p>
          </div>
          {user?.role !== "driver" && (
            <select
              aria-label="Trip vehicle or driver"
              value={selectedDriverId}
              onChange={(event) => setSelectedDriverId(event.target.value)}
              className="h-10 w-full rounded-lg border border-bg-border bg-bg-card px-3 text-sm text-text-primary outline-none focus:border-accent-teal sm:min-w-[260px] lg:w-auto"
            >
              {drivers.map((driver) => (
                <option key={driver.id} value={driver.id}>
                  {workspace?`${workspace.data.vehicles.find(v=>v.vehicle_id===driver.id)?.presentation?.vehicle_name_reference?.name||driver.full_name} · ${driver.driver_code}`:`${driver.driver_code} - ${driver.full_name}`}
                </option>
              ))}
            </select>
          )}
        </div>

        {error && (
          <Card className="border-accent-red/30 bg-accent-red/5">
            <p className="text-sm text-accent-red">{error}</p>
          </Card>
        )}

        <Card>
          <CardContent className="grid grid-cols-1 gap-3 p-4 sm:grid-cols-2 xl:grid-cols-4">
            {[
              [workspace?"Vehicle":"Driver", selectedDriver?.full_name || "No driver selected"],
              [workspace?"Vehicle code":"Driver code", selectedDriver?.driver_code || "-"],
              ["Existing work allocations", String(visibleTrips.length)],
              ["Detail", workspace?"Dataset trips and routes":visibleTrips.length?"Click any trip":"Day history below"],
            ].map(([label, value]) => (
              <div key={label} className="rounded-lg border border-bg-border bg-bg-primary/40 p-3">
                <p className="text-[10px] uppercase tracking-wider text-text-dim">{label}</p>
                <p className="mt-1 break-words text-sm font-semibold text-text-primary">{value}</p>
              </div>
            ))}
          </CardContent>
        </Card>

        <section>
          <div className="mb-4 flex items-center gap-3">
            <History className="h-5 w-5 text-accent-teal" />
            <h2 className="section-title mb-0">Trip History</h2>
          </div>
          {isLoading ? (
            <Card>
              <div className="flex items-center gap-3 text-sm text-text-dim">
                <RouteIcon className="h-4 w-4 animate-pulse text-accent-teal" />
                Loading trips...
              </div>
            </Card>
          ) : (
            <>{workspace&&selectedDriverId?<div className="space-y-4"><div className="flex flex-wrap gap-3 items-center"><label className="text-sm">Activity date<input aria-label="Past activity date" type="date" className="ml-3 rounded border border-bg-border bg-bg-card p-2" value={activityDate} min={workspace.data.start} max={workspace.data.end} onChange={event=>setHistoryDate(event.target.value)}/></label><button className="f-button" aria-pressed={view==='dataset'} onClick={()=>setView('dataset')}>Dataset trips</button><button className="f-button" aria-pressed={view==='ledger'} onClick={()=>setView('ledger')}>Existing work allocations</button></div>{view==='dataset'?<DatasetTripHistory key={selectedDriverId} vehicleId={selectedDriverId} day={activityDate}/>:<>{!visibleTrips.length&&<TripActivityHistory key={selectedDriverId} vehicleId={selectedDriverId} day={activityDate}/>}<TripHistoryTable trips={visibleTrips}/></>}</div>:<TripHistoryTable trips={visibleTrips}/>}</>
          )}
        </section>
      </div>
    </RoleGuard>
  );
}
