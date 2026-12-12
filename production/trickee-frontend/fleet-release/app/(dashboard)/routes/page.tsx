"use client";

import {fleetDemoPoint} from '@/fleet-release/lib/fleet-workspace-session';
import React, { useEffect, useMemo, useState } from "react";
import { RouteCompareCards } from "@/fleet-release/components/routes/RouteCompareCards";
import { NudgeCard } from "@/fleet-release/components/driver/NudgeCard";
import { EnergyBarChart } from "@/fleet-release/components/charts/EnergyBarChart";
import { MapPicker, PickedPoint } from "@/fleet-release/components/intelligence/MapPicker";
import { RoleGuard } from "@/fleet-release/components/layout/RoleGuard";
import { Card, CardContent } from "@/fleet-release/components/ui/Card";
import { Button } from "@/fleet-release/components/ui/Button";
import { Badge } from "@/fleet-release/components/ui/Badge";
import { Route as RouteIcon, Search, Clock, BarChart2, AlertTriangle, RefreshCw, BatteryCharging } from "lucide-react";
import { Driver, Route, Vehicle } from "@/fleet-release/types";
import { api } from "@/lib/api";
import { useAuth } from "@/fleet-release/components/FleetAuthBridge";
import {useJourney} from '@/fleet-release/product/useJourney';
import { useOperationalResult } from '@/fleet-release/hooks/useOperationalResult';
import { useSupervisorStatus } from '@/fleet-release/hooks/useSupervisorStatus';
import { SupervisorPanel } from '@/fleet-release/components/vehicle/SupervisorPanel';

const defaultOrigin: PickedPoint = { label: "Ring Road Depot", lat: 21.1702, lng: 72.8311 };
const defaultDestination: PickedPoint = { label: "Varachha Pickup", lat: 21.2131, lng: 72.8708 };

export default function RouteIntelligencePage() {
  const { user, status, reauthorizing } = useAuth();
  const operational = status === 'authenticated' && !reauthorizing;
  const accountScope = JSON.stringify([status, reauthorizing, user?.id, user?.role, user?.fleet_id, user?.driver_id]);
  const [contextScope, setContextScope] = useState('');
  const [driverRows, setDrivers] = useState<Driver[]>([]);
  const [vehicleRows, setVehicles] = useState<Vehicle[]>([]);
  const drivers = useMemo(() => contextScope === accountScope ? driverRows : [], [contextScope, accountScope, driverRows]);
  const vehicles = useMemo(() => contextScope === accountScope ? vehicleRows : [], [contextScope, accountScope, vehicleRows]);
  const [selectedDriverId, setSelectedDriverId] = useState("");
  const [selectedVehicleId, setSelectedVehicleId] = useState("");
  const [dayType, setDayType] = useState("weekday");
  const [slot, setSlot] = useState("morning");
  const [socStart, setSocStart] = useState(0);
  const [origin, setOrigin] = useState<PickedPoint>(()=>fleetDemoPoint(0)||defaultOrigin);
  const [originAuto, setOriginAuto] = useState(true);
  const [destination, setDestination] = useState<PickedPoint>(()=>fleetDemoPoint(1)||defaultDestination);
  const previousVehicle=React.useRef('');
  const [isLoading, setIsLoading] = useState(false);
  const [isCalculating, setIsCalculating] = useState(false);
  const [error, setError] = useState("");
  const decisionScope = JSON.stringify([accountScope, selectedDriverId, selectedVehicleId, dayType, slot, socStart, origin, destination]);
  const publication = useOperationalResult<any>(decisionScope, selectedVehicleId, true);
  const reroute = useOperationalResult<any>(decisionScope + '/reroute', selectedVehicleId, true);
  const {supervision} = useSupervisorStatus(contextScope === accountScope ? selectedVehicleId : null);
  const [viewActive, setViewActive] = useState(true);
  useEffect(() => {
    const update = () => setViewActive(document.visibilityState === 'visible' && navigator.onLine !== false);
    update();
    document.addEventListener('visibilitychange', update);
    window.addEventListener('online', update); window.addEventListener('offline', update);
    return () => { document.removeEventListener('visibilitychange', update); window.removeEventListener('online', update); window.removeEventListener('offline', update); };
  }, []);
  const journeyTransport = useMemo(() => {
    const unwrap = async <T,>(request: Promise<{success: boolean; data: T}>) => {
      const result = await request;
      if (!result.success || !result.data) throw Error('Journey unavailable');
      return result.data;
    };
    return {
      prepare: (body: Parameters<typeof api.routes.prepareJourney>[0]) => unwrap(api.routes.prepareJourney(body)),
      status: (generation: string) => unwrap(api.routes.journeyStatus(generation)),
      cancel: (generation: string) => unwrap(api.routes.cancelJourney(generation)),
    };
  }, []);
  const journey = useJourney(JSON.stringify([accountScope, selectedDriverId, selectedVehicleId, destination]), journeyTransport, operational && viewActive);
  const pendingScore = React.useRef<AbortController | null>(null);
  useEffect(() => {
    setIsCalculating(false);
    return () => { pendingScore.current?.abort(); };
  }, [decisionScope]);

  useEffect(() => {
    let active = true;
    async function loadContext() {
      setIsLoading(true);
      setDrivers([]); setVehicles([]); setSelectedDriverId(''); setSelectedVehicleId('');
      const [driversResult, vehiclesResult] =
        user?.role === "driver"
          ? await Promise.all([
              api.drivers.me().then((result) => ({ ...result, data: result.success ? [result.data] : [] })),
              api.vehicles.mine(),
            ])
          : await Promise.all([api.drivers.list(), api.vehicles.list()]);
      if (!active) return;
      setContextScope(accountScope);
      if (driversResult.success) {
        setDrivers(driversResult.data);
        setSelectedDriverId(driversResult.data[0]?.id || "");
      }
      if (vehiclesResult.success) {
        setVehicles(vehiclesResult.data);
        const firstVehicle = vehiclesResult.data[0];
        setSelectedVehicleId(firstVehicle?.id || "");
        setSocStart(Math.round((firstVehicle?.latest_telemetry || firstVehicle?.latest)?.soc || 0));
      }
      if (!driversResult.success || !vehiclesResult.success) {
        setError(driversResult.error || vehiclesResult.error || "Unable to load route context.");
      }
      setIsLoading(false);
    }
    if (user && operational) loadContext();
    return () => { active = false; };
  }, [user, accountScope, operational]);

  const selectedDriver = useMemo(() => drivers.find((driver) => driver.id === selectedDriverId), [drivers, selectedDriverId]);
  const selectedVehicle = useMemo(() => vehicles.find((vehicle) => vehicle.id === selectedVehicleId), [vehicles, selectedVehicleId]);
  const selectedVehiclePoint = useMemo(() => {
    const latest: any = selectedVehicle?.latest_telemetry || selectedVehicle?.latest;
    const lat = Number(latest?.lat);
    const lng = Number(latest?.lng);
    if (latest?.lat==null||latest?.lng==null||!Number.isFinite(lat) || !Number.isFinite(lng) || Math.abs(lat)>90 || Math.abs(lng)>180) return null;
    return {
      label: `${selectedVehicle?.vehicle_code || "Vehicle"} ${latest?.location_evidence==='estimated'?'estimated planning location':'dated position'}`,
      lat,
      lng,
    };
  }, [selectedVehicle]);

  useEffect(()=>{if(selectedVehicleId&&previousVehicle.current!==selectedVehicleId){previousVehicle.current=selectedVehicleId;setOriginAuto(true);const point=fleetDemoPoint(1,selectedVehicleId);if(point)setDestination(point);}},[selectedVehicleId]);

  useEffect(() => {
    if (originAuto && selectedVehiclePoint) {
      setOrigin(selectedVehiclePoint);
    }
  }, [originAuto, selectedVehiclePoint]);

  const handleOriginChange = (point: PickedPoint) => {
    setOriginAuto(false);
    setOrigin(point);
  };

  const normalizeRoutes = (rows: any[]): Route[] => rows.map((route, index) => {
    const socEnd = route.soc_end_pct ?? route.soc_end ?? null;
    const explicitFeasible = route.is_feasible;
    const isFeasible = explicitFeasible === true && publication.data?.decision_authorized === true;
    return {
      rank: index + 1,
      route_id: route.route ?? route.route_id,
      route_name: route.route_name ?? route.name,
      distance_km: route.distance_km,
      avg_speed_kmh: route.avg_speed_kmh,
      google_eta_min: route.duration_min ?? route.personalized_eta_min,
      personalized_eta_min: route.personalized_eta_min,
      ev_kwh_used: route.ev_kwh_used ?? route.energy_kwh,
      soc_end_pct: socEnd,
      range_remaining_km: route.range_remaining_km ?? null,
      composite_score: route.composite_score,
      is_ev_optimal: route.is_ev_optimal === true && isFeasible,
      is_feasible: isFeasible ? true : explicitFeasible === false ? false : null,
      feasibility_reason: route.feasibility_reason ?? (!isFeasible ? "Current route eligibility is unavailable." : undefined),
      soc_required_pct: route.soc_required_pct,
      destination_charge_plan: route.destination_charge_plan,
      charge_minutes_required: route.charge_minutes_required,
      top_up_soc_required_pct: route.top_up_soc_required_pct,
      stop_and_go_index: route.stop_and_go_index,
    };
  });
  const routes = normalizeRoutes(publication.data?.ranked_routes || []);
  const best = routes.find(route => route.is_feasible === true);
  const informational=routes.find(route=>route.route_id===publication.data?.best_informational_route?.route_id)||routes[0];
  const shownRoute=best||(publication.data?.decision_authorized!==true?informational:undefined);
  const rawNudge=publication.data?.nudge||publication.data?.departure_nudge||{};
  const nudge = publication.data ? {
    ...rawNudge,buffer_applied_min:rawNudge.buffer_applied_min??rawNudge.buffer_min,
    route_name: shownRoute?.route_name, soc_start: socStart,
    soc_end: typeof shownRoute?.soc_end_pct === 'number' ? shownRoute.soc_end_pct : undefined,
    range_remaining_km: typeof shownRoute?.range_remaining_km === 'number' ? shownRoute.range_remaining_km : undefined,
    destination_charge_plan: best?.destination_charge_plan || publication.data.nudge?.destination_charge_plan,
  } : null;
  const routeStatus = publication.data?.route_status || 'idle';
  const rerouteAlert = publication.data && reroute.data?.recommended_reroute?.name
    ? {message: `Switch to ${reroute.data.recommended_reroute.name}.`} : null;
  const shownError = publication.error || reroute.error || error;

  const handleCalculate = async () => {
    if (!operational) return;
    if (!selectedDriver) {
      setError("Select a driver before scoring routes.");
      return;
    }
    setIsCalculating(true);
    setError('');
    pendingScore.current?.abort();
    const controller = new AbortController();
    pendingScore.current = controller;
    const request = publication.begin();
    const result = await api.routes.score({
      vehicle_id: selectedVehicleId,
      driver_id: selectedDriver.id,
      soc_start: socStart,
      day_type: dayType,
      slot,
      origin: { lat: origin.lat, lng: origin.lng },
      destination: { lat: destination.lat, lng: destination.lng },
      origin_label: origin.label,
      dest_label: destination.label,
    }, controller.signal);
    if (!controller.signal.aborted) publication.receive(request, result);
    if (pendingScore.current === controller) setIsCalculating(false);
  };

  const handleSimulateJam = async () => {
    if (!operational || !selectedVehicle || !selectedDriver || !routes.length) return;
    setIsLoading(true);
    const request = reroute.begin();
    const result = await api.routes.reroute({
      vehicle_id: selectedVehicle.id,
      driver_id: selectedDriver.id,
      destination: {lat: destination.lat, lng: destination.lng},
      incident_route_id: routes[0].route_id,
      incident_type: "traffic_jam",
      current_soc: socStart,
      day_type: dayType,
      slot,
    });
    reroute.receive(request, result);
    setIsLoading(false);
  };

  return (
    <RoleGuard allowedRoles={["trickee_admin", "fleet_operator", "driver"]}>
    <div className="space-y-5 pb-12 sm:space-y-8">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="page-title mb-1">Route Intelligence</h1>
          <p className="text-text-dim">Score route choices using driver profile, current SOC, selected GPS points, time slot, and EV battery margin.</p>
        </div>
      </div>

      {shownError && <Card className="border-accent-red/30 bg-accent-red/5"><p className="text-sm text-accent-red">{shownError}</p></Card>}
      <Card>
        <p role="status" className="text-sm text-text-dim">{journey.error || (journey.status ? `Journey preview: ${journey.status.state}. ${journey.status.reason || ''}` : 'Prepare the selected destination from the vehicle’s latest GPS capture before scoring. Preparation readiness does not authorize driving.')}</p>
        <div className="mt-3 flex flex-wrap gap-3">
          <Button disabled={!operational || !selectedVehicleId || !selectedDriverId || journey.preparing} onClick={() => void journey.prepare({vehicle_id: selectedVehicleId, driver_id: selectedDriverId, waypoints: [{lat: destination.lat, lng: destination.lng}], preview: true, trip_id: null})}>Prepare selected journey</Button>
          {journey.status && <Button onClick={() => void journey.cancel()}>Cancel journey</Button>}
        </div>
      </Card>
      <SupervisorPanel status={publication.supervision?.mode === 'fault' ? publication.supervision : supervision} />

      {routeStatus === "charge_required" && nudge?.destination_charge_plan && (
        <Card className="border-accent-amber/40 bg-accent-amber/[0.04]">
          <CardContent className="flex flex-col gap-3 p-5 md:flex-row md:items-center md:justify-between">
            <div className="flex items-start gap-3">
              <BatteryCharging className="mt-1 h-5 w-5 text-accent-amber" />
              <div>
                <h2 className="text-base font-bold text-text-primary">Charge before dispatch</h2>
                <p className="text-sm text-text-dim">
                  {nudge.destination_charge_plan.message}
                </p>
              </div>
            </div>
            <Badge variant="warning">
              {nudge.destination_charge_plan.charge_minutes ?? 'Unavailable'} min top-up
            </Badge>
          </CardContent>
        </Card>
      )}

      <Card className="border-bg-border/40">
        <CardContent className="p-4 grid grid-cols-1 md:grid-cols-6 gap-4">
          <div className="space-y-1.5">
            <label htmlFor="route-driver" className="text-[10px] font-bold text-text-dim uppercase tracking-widest ml-1">Driver</label>
            <select id="route-driver" value={selectedDriverId} onChange={(e) => setSelectedDriverId(e.target.value)} className="w-full bg-bg-primary border border-bg-border rounded-lg p-2.5 text-sm focus:border-accent-teal outline-none">
              {drivers.map((driver) => <option key={driver.id} value={driver.id}>{driver.full_name}</option>)}
            </select>
          </div>
          <div className="space-y-1.5">
            <label htmlFor="route-vehicle" className="text-[10px] font-bold text-text-dim uppercase tracking-widest ml-1">Vehicle</label>
            <select id="route-vehicle" value={selectedVehicleId} onChange={(e) => {
              const vehicle = vehicles.find((row) => row.id === e.target.value);
              setSelectedVehicleId(e.target.value);
              setSocStart(Math.round((vehicle?.latest_telemetry || vehicle?.latest)?.soc || 0));
            }} className="w-full bg-bg-primary border border-bg-border rounded-lg p-2.5 text-sm focus:border-accent-teal outline-none">
              {vehicles.map((vehicle) => <option key={vehicle.id} value={vehicle.id}>{vehicle.vehicle_code}</option>)}
            </select>
          </div>
          <div className="space-y-1.5">
            <label htmlFor="route-day" className="text-[10px] font-bold text-text-dim uppercase tracking-widest ml-1">Day Type</label>
            <select id="route-day" value={dayType} onChange={(e) => setDayType(e.target.value)} className="w-full bg-bg-primary border border-bg-border rounded-lg p-2.5 text-sm focus:border-accent-teal outline-none">
              <option value="weekday">Weekday</option>
              <option value="weekend">Weekend</option>
            </select>
          </div>
          <div className="space-y-1.5">
            <label htmlFor="route-slot" className="text-[10px] font-bold text-text-dim uppercase tracking-widest ml-1">Time Slot</label>
            <select id="route-slot" value={slot} onChange={(e) => setSlot(e.target.value)} className="w-full bg-bg-primary border border-bg-border rounded-lg p-2.5 text-sm focus:border-accent-teal outline-none">
              <option value="morning">Morning</option>
              <option value="evening">Evening</option>
              <option value="brunch">Brunch</option>
              <option value="night">Night</option>
            </select>
          </div>
          <div className="space-y-1.5">
            <label htmlFor="route-soc" className="text-[10px] font-bold text-text-dim uppercase tracking-widest ml-1">SOC Start (%)</label>
            <input id="route-soc" type="number" min="0" max="100" value={socStart} onChange={(e) => setSocStart(Number(e.target.value))} className="w-full bg-bg-primary border border-bg-border rounded-lg p-2.5 text-sm focus:border-accent-teal outline-none" />
          </div>
          <div className="flex items-end">
            <Button className="w-full h-[42px] gap-2" onClick={handleCalculate} isLoading={isCalculating || isLoading} disabled={!operational}>
              <Search className="w-4 h-4" />
              Score
            </Button>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardContent className="grid grid-cols-1 gap-3 p-4 md:grid-cols-5">
          {[
            ["Driver", selectedDriver?.full_name || "No driver selected"],
            ["Vehicle", selectedVehicle?.vehicle_code || "No vehicle selected"],
            ["Origin", origin.label],
            ["Destination", destination.label],
            ["Route basis", publication.data?.route_source||"Select endpoints and score routes"],
          ].map(([label, value]) => (
            <div key={label} className="rounded-lg border border-bg-border bg-bg-primary/40 p-3">
              <p className="text-[10px] uppercase tracking-wider text-text-dim">{label}</p>
              <p className="mt-1 text-sm font-semibold text-text-primary">{value}</p>
            </div>
          ))}
        </CardContent>
      </Card>

      <Card>
        <CardContent className="p-4">
          <MapPicker
            key={selectedVehicleId}
            vehicleId={selectedVehicleId}
            origin={origin}
            destination={destination}
            onOriginChange={handleOriginChange}
            onDestinationChange={setDestination}
          />
        </CardContent>
      </Card>

      <div className="space-y-4">
        <div className="flex items-center gap-3">
          <RouteIcon className="w-5 h-5 text-accent-teal" />
          <h2 className="section-title mb-0">Ranked Alternatives</h2>
        </div>
        {routes.length ? <RouteCompareCards routes={routes} planning={publication.data?.decision_authorized!==true}/> : <Card><p className="text-sm text-text-dim">Score routes to compare ranked alternatives.</p></Card>}
        {publication.data?.message&&<p className="text-xs text-text-dim">{publication.data.message}</p>}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        <section className="space-y-4">
          <div className="flex items-center gap-3">
            <BarChart2 className="w-5 h-5 text-accent-teal" />
            <h2 className="section-title mb-0">EV Energy Consumption Comparison</h2>
          </div>
          <Card className="h-[300px]">
            {routes.length ? <EnergyBarChart data={routes} /> : <div className="h-full flex items-center justify-center text-sm text-text-dim">No route comparison yet.</div>}
          </Card>
        </section>

        <section className="space-y-4">
          <div className="flex items-center gap-3">
            <Clock className="w-5 h-5 text-accent-teal" />
            <h2 className="section-title mb-0">Departure Nudge Engine</h2>
          </div>
          <NudgeCard nudge={nudge} planning={publication.data?.decision_authorized!==true}/>
        </section>
      </div>

      <section className="space-y-4">
        <div className="flex items-center gap-3">
          <AlertTriangle className="w-5 h-5 text-accent-amber" />
          <h2 className="section-title mb-0">Dynamic Rerouting</h2>
        </div>
        <Card className="border-accent-amber/20 bg-accent-amber/[0.02]">
          <CardContent className="flex flex-col items-start justify-between gap-6 p-5 md:flex-row md:items-center md:p-6">
            <div className="flex-1">
              <h3 className="font-bold text-text-primary text-lg mb-2">Reroute Check</h3>
              <p className="text-sm text-text-dim leading-relaxed">
                Re-score the current ranked route against a simulated traffic slowdown and current SOC. This is a decision check, not free-text AI advice.
              </p>
            </div>
            <Button variant="outline" className="w-full gap-2 whitespace-nowrap border-accent-amber/50 text-accent-amber hover:bg-accent-amber/10 md:w-auto" onClick={handleSimulateJam} isLoading={isLoading} disabled={!operational || !routes.length}>
              <RefreshCw className="w-4 h-4" />
              Check Reroute
            </Button>
          </CardContent>

          {rerouteAlert && (
            <div className="mx-6 mb-6 p-4 rounded-xl bg-accent-teal/10 border border-accent-teal/30 flex items-start gap-4">
              <AlertTriangle className="w-5 h-5 text-accent-teal" />
              <p className="text-sm font-medium text-text-primary">{rerouteAlert.message}</p>
            </div>
          )}
        </Card>
      </section>
    </div>
    </RoleGuard>
  );
}
