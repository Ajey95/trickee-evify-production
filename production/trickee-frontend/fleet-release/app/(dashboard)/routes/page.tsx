"use client";

import {fleetDemoPoint,activeFleetWorkspace} from '@/fleet-release/lib/fleet-workspace-session';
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
  const [socStart, setSocStart] = useState<number|null>(null);
  const [socEdited,setSocEdited]=useState(false);
  const [arrival,setArrival]=useState("");const [buffer,setBuffer]=useState(10);
  const [selectedRoad,setSelectedRoad]=useState("");const [delay,setDelay]=useState(0);
  const [origin, setOrigin] = useState<PickedPoint>(()=>fleetDemoPoint(0)||defaultOrigin);
  const [originAuto, setOriginAuto] = useState(true);
  const [destination, setDestination] = useState<PickedPoint>(()=>fleetDemoPoint(1)||defaultDestination);
  const previousVehicle=React.useRef('');
  const [isLoading, setIsLoading] = useState(false);
  const [isCalculating, setIsCalculating] = useState(false);
  const [error, setError] = useState("");
  const decisionScope = JSON.stringify([accountScope, selectedDriverId, selectedVehicleId, dayType, slot, socStart, socEdited, arrival, buffer, origin, destination]);
  const publication = useOperationalResult<any>(decisionScope, selectedVehicleId, false);
  const reroute = useOperationalResult<any>(decisionScope + '/reroute/'+delay, selectedVehicleId, false);
  const {supervision} = useSupervisorStatus(contextScope === accountScope ? selectedVehicleId : null);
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
        setSocStart((firstVehicle?.latest_telemetry || firstVehicle?.latest)?.soc ?? null);setSocEdited(false);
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
  const routes = normalizeRoutes((reroute.data||publication.data)?.ranked_routes || []);
  const result=reroute.data||publication.data;
  const rawRoutes=result?.ranked_routes||[];
  const choices=result?.decision_authorized===true?rawRoutes.filter((r:any)=>r.is_feasible===true):rawRoutes;
  const selectedRaw=choices.find((r:any)=>r.route_id===selectedRoad)||choices.find((r:any)=>r.route_id===result?.selected_route_id)||choices[0];
  const shownRoute=selectedRaw;
  const rawNudge=selectedRaw?.departure||result?.nudge||{};
  const nudge=result?{...rawNudge,route_name:shownRoute?.route_name,soc_start:shownRoute?.soc_start,soc_end:shownRoute?.soc_end_pct,range_remaining_km:shownRoute?.range_remaining_km,destination_charge_plan:shownRoute?.destination_charge_plan}:null;
  const routeStatus=selectedRaw?.destination_charge_plan?.needed?'charge_required':result?.route_status||'idle';
  const rerouteAlert=reroute.data?{message:reroute.data.nudge.message}:null;
  const shownError = publication.error || reroute.error || error;

  const clearPublication=publication.clear,clearReroute=reroute.clear;
  useEffect(()=>{if(!result?.expires_at)return;const timer=setTimeout(()=>{clearPublication('Road preview expired; score again.');clearReroute('');},Math.max(0,Date.parse(result.expires_at)-Date.now()));return()=>clearTimeout(timer);},[result?.expires_at,clearPublication,clearReroute]);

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
    reroute.clear('');setSelectedRoad('');
    const result = await api.routes.roadPlan({
      vehicle_id:selectedVehicleId,driver_id:activeFleetWorkspace()?undefined:selectedDriver.id,
      origin:{lat:origin.lat,lng:origin.lng},destination:{lat:destination.lat,lng:destination.lng},
      soc_start:socEdited?socStart:null,day_type:dayType,slot,
      evidence_end:activeFleetWorkspace()?.data.end,
      arrival_at:arrival?arrival+':00+05:30':null,buffer_minutes:buffer,
    },controller.signal);
    if (!controller.signal.aborted) publication.receive(request, result);
    if (pendingScore.current === controller) setIsCalculating(false);
  };

  const handleSimulateJam = async () => {
    if (!operational || !selectedVehicle || !selectedDriver || !routes.length) return;
    setIsLoading(true);
    pendingScore.current?.abort();const controller=new AbortController();pendingScore.current=controller;
    const request = reroute.begin();
    publication.clear('');
    const result = await api.routes.roadPlan({vehicle_id:selectedVehicle.id,driver_id:activeFleetWorkspace()?undefined:selectedDriver.id,
      origin:{lat:origin.lat,lng:origin.lng},destination:{lat:destination.lat,lng:destination.lng},
      soc_start:socEdited?socStart:null,selected_route_id:selectedRaw?.route_id,
      evidence_end:activeFleetWorkspace()?.data.end,arrival_at:arrival?arrival+':00+05:30':null,buffer_minutes:buffer,
      day_type:dayType,slot,incident_delay_minutes:delay},controller.signal,true);
    if(!controller.signal.aborted&&result.success)setSelectedRoad(result.data.selected_route_id);
    if(!controller.signal.aborted)reroute.receive(request, result);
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
        <p role="status" className="text-sm text-text-dim">{result?'Road preview ready for the selected points. '+result.attribution:'Prepare or Score to request actual road alternatives for the selected start and destination.'}</p>
        <div className="mt-3 flex flex-wrap gap-3">
          <Button disabled={!operational || !selectedVehicleId || !selectedDriverId || isCalculating || isLoading} onClick={() => void handleCalculate()}>Prepare selected journey</Button>
          {(result||isCalculating||isLoading) && <Button onClick={() => {pendingScore.current?.abort();publication.clear('');reroute.clear('');setIsCalculating(false);setIsLoading(false);}}>Cancel journey</Button>}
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

      <Card className="space-y-3 p-4"><div className="flex flex-wrap gap-4"><label>Arrive by (Asia/Kolkata)<input aria-label="Arrival deadline" type="datetime-local" value={arrival} onChange={e=>setArrival(e.target.value)} className="block rounded border border-bg-border bg-bg-primary p-2"/></label><label>Arrival buffer (minutes)<input aria-label="Arrival buffer" type="number" min="0" max="180" value={buffer} onChange={e=>setBuffer(Number(e.target.value))} className="block rounded border border-bg-border bg-bg-primary p-2"/></label></div><p className="text-xs text-text-dim">Day type and time slot are planning context. Road ETA uses provider road speeds; live or future traffic is not supplied. SOC edits are user-entered assumptions; otherwise the shared battery service chooses the available evidence.</p></Card>
      <Card className="border-bg-border/40">
        <CardContent className="p-4 grid grid-cols-1 md:grid-cols-6 gap-4">
          <div className="space-y-1.5">
            <label htmlFor="route-driver" className="text-[10px] font-bold text-text-dim uppercase tracking-widest ml-1">Driver</label>
            <select id="route-driver" value={selectedDriverId} onChange={(e) => {setSelectedDriverId(e.target.value);if(activeFleetWorkspace()){setSelectedVehicleId(e.target.value);const vehicle=vehicles.find(v=>v.id===e.target.value);setSocStart((vehicle?.latest_telemetry||vehicle?.latest)?.soc??null);setSocEdited(false);}}} className="w-full bg-bg-primary border border-bg-border rounded-lg p-2.5 text-sm focus:border-accent-teal outline-none">
              {drivers.map((driver) => <option key={driver.id} value={driver.id}>{driver.full_name}</option>)}
            </select>
          </div>
          <div className="space-y-1.5">
            <label htmlFor="route-vehicle" className="text-[10px] font-bold text-text-dim uppercase tracking-widest ml-1">Vehicle</label>
            <select id="route-vehicle" value={selectedVehicleId} onChange={(e) => {
              const vehicle = vehicles.find((row) => row.id === e.target.value);
              setSelectedVehicleId(e.target.value);if(activeFleetWorkspace())setSelectedDriverId(e.target.value);
              setSocStart((vehicle?.latest_telemetry || vehicle?.latest)?.soc ?? null);setSocEdited(false);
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
            <input id="route-soc" type="number" min="0" max="100" value={socStart??""} placeholder="Unavailable" onChange={(e) => {setSocEdited(true);setSocStart(e.target.value===""?null:Number(e.target.value));}} className="w-full bg-bg-primary border border-bg-border rounded-lg p-2.5 text-sm focus:border-accent-teal outline-none" />
          </div>
          <div className="flex items-end">
            <Button className="w-full h-[42px] gap-2" onClick={()=>void handleCalculate()} isLoading={isCalculating || isLoading} disabled={!operational}>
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
            ["Route basis", result?.route_source||"Select endpoints and score routes"],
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
            roadRoutes={rawRoutes}
            selectedRouteId={selectedRaw?.route_id}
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
        {routes.length ? <RouteCompareCards routes={routes} planning={false} selectedRouteId={selectedRaw?.route_id} onSelect={setSelectedRoad}/> : <Card><p className="text-sm text-text-dim">Score routes to compare ranked alternatives.</p></Card>}
        {result?.message&&<p className="text-xs text-text-dim">{result.message}</p>}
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
          <NudgeCard nudge={nudge} planning roadTiming/>
          {rawNudge.expected_arrival&&<p className="text-sm">Expected arrival: {new Date(rawNudge.expected_arrival).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'})} IST{rawNudge.late_by_minutes>0?` · Suggested departure has passed by ${Math.ceil(rawNudge.late_by_minutes)} minutes; change the deadline or plan to arrive late.`:''}</p>}
          {selectedRaw?.energy_plan&&<details className="rounded border border-bg-border p-4 text-sm"><summary>Battery calculation and sources</summary><p>{selectedRaw.energy_plan.formula}</p><p>Start SOC: {selectedRaw.energy_plan.planning_soc??'Unavailable'}% · as of {selectedRaw.battery_as_of||'Unavailable'} · {selectedRaw.battery_source==='user_entered'?'User-entered':['soc_ensemble','soc_guarded'].includes(selectedRaw.battery_source)?'Model estimate':selectedRaw.battery_source==='measured_bms'?'BMS recorded':'Dated estimate'}</p><p>Consumption: {selectedRaw.energy_plan.consumption_wh_per_km??'Unavailable'} Wh/km; planning margin 15%; reserve {selectedRaw.energy_plan.reserve_pct}%.</p><p>Charge action: {selectedRaw.energy_plan.charge.action.replaceAll('_',' ')}. Battery energy needed: {selectedRaw.energy_plan.charge.battery_kwh??'Unavailable'} kWh. Charging duration and station availability need separate evidence.</p>{selectedRaw.energy_plan.reasons.map((reason:string)=><p key={reason}>{reason}</p>)}</details>}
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
              <h3 className="font-bold text-text-primary text-lg mb-2">Reroute Check</h3><label className="block text-xs">Assumed delay on current route (minutes, optional)<input aria-label="Assumed route delay" type="number" min="0" max="180" value={delay} onChange={e=>setDelay(Number(e.target.value))} className="m-2 rounded border border-bg-border bg-bg-primary p-2"/></label>
              <p className="text-sm text-text-dim leading-relaxed">
                Refresh road alternatives from the selected origin. Change the start marker to your current position when travelling. Live incidents and road-closure avoidance are not available from this provider.
              </p>
            </div>
            <Button variant="outline" className="w-full gap-2 whitespace-nowrap border-accent-amber/50 text-accent-amber hover:bg-accent-amber/10 md:w-auto" onClick={handleSimulateJam} isLoading={isLoading} disabled={!operational || !routes.length}>
              <RefreshCw className="w-4 h-4" />
              Check Reroute
            </Button>
          </CardContent>

          {reroute.data?.delay_comparison&&<p className="px-6 text-xs">Assumed delay: {reroute.data.delay_comparison.assumed_delay_min} min · Original road ETA: {reroute.data.delay_comparison.original_road_eta_min.toFixed(1)} min · With assumed delay: {reroute.data.delay_comparison.assumed_delayed_eta_min.toFixed(1)} min. This comparison is not live traffic evidence.</p>}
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
