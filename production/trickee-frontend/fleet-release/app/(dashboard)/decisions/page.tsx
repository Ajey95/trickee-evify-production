"use client";

import {activeFleetWorkspace,fleetDemoOrder} from '@/fleet-release/lib/fleet-workspace-session';
import {SocEnergyPlanning} from "@/components/finance/SocEnergyPlanning";
import {SocForecastCard} from "@/components/finance/SocForecast";
import React, { useEffect, useMemo, useState } from "react";
import { BatteryCharging, Clock, History, PackageCheck, Sparkles } from "lucide-react";
import { RoleGuard } from "@/fleet-release/components/layout/RoleGuard";
import { Button } from "@/fleet-release/components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "@/fleet-release/components/ui/Card";
import { Badge } from "@/fleet-release/components/ui/Badge";
import { PitchTelemetryCharts } from "@/fleet-release/components/intelligence/PitchTelemetryCharts";
import { api } from "@/lib/api";
import { Driver, Vehicle } from "@/fleet-release/types";
import {MultipleOrders} from '@/fleet-release/components/intelligence/MultipleOrders';
import {decisionContext,orderDecisionSteps,orderFields,emptyOrderInput,type OrderInput} from '@/fleet-release/lib/decision-orders';
import { parseOrderInput } from "@/fleet-release/lib/operational-inputs.mjs";
import { createDecisionRunCache, runCachedDecisionSteps } from "@/fleet-release/lib/decision-run-cache.mjs";
import { useAuth } from '@/fleet-release/components/FleetAuthBridge';
import { useOperationalResult } from '@/fleet-release/hooks/useOperationalResult';
import { useSupervisorStatus } from '@/fleet-release/hooks/useSupervisorStatus';
import { SupervisorPanel } from '@/fleet-release/components/vehicle/SupervisorPanel';
import { subscribeOperationalWithdrawals } from '@/fleet-release/lib/supervisor-state';

function fmt(value: any, digits = 1) {
  if (value == null) return 'Pending run';
  const num = Number(value);
  return Number.isFinite(num) ? num.toFixed(digits) : "-";
}

function shortDate(value?: string) {
  return value ? new Date(value).toLocaleString() : "-";
}

export default function DecisionsPage() {
  const auth = useAuth();
  const accountScope = JSON.stringify([auth.status, auth.reauthorizing, auth.user?.id, auth.user?.role, auth.user?.fleet_id]);
  const accountRef = React.useRef(accountScope); accountRef.current = accountScope;
  const [drivers, setDrivers] = useState<Driver[]>([]);
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [liveMap, setLiveMap] = useState<any | null>(null);
  const [fleetLive, setFleetLive] = useState<any | null>(null);
  const [selectedDriverId, setSelectedDriverId] = useState("");
  const [seededVehicleId, setSeededVehicleId] = useState("");
  const [loadedScope, setLoadedScope] = useState('');
  const [history, setHistory] = useState<{ waits: any[]; orders: any[]; charging: any[]; nudges: any[] }>({
    waits: [],
    orders: [],
    charging: [],
    nudges: [],
  });
  const [isRunning, setIsRunning] = useState(false);
  const [batchRunning,setBatchRunning]=useState(false);
  const [orderMode,setOrderMode]=useState({scope:accountScope,multiple:false});
  const multiple=orderMode.scope===accountScope&&orderMode.multiple;
  const controlsBusy=isRunning||batchRunning;
  const [error, setError] = useState("");
  const [runSummary, setRunSummary] = useState("");
  const [failedStepIds, setFailedStepIds] = useState<string[]>([]);
  const runningRef = React.useRef(false);
  const decisionCacheRef = React.useRef(createDecisionRunCache());
  useEffect(() => subscribeOperationalWithdrawals(reason => {
    if (reason !== 'current_snapshot') decisionCacheRef.current.clear();
  }), []);
  const [orderDraft,setOrderDraft]=useState<{scope:string;value:OrderInput}>(()=>({scope:accountScope,value:fleetDemoOrder()||emptyOrderInput()}));
  const orderInput=useMemo(()=>orderDraft.scope===accountScope?orderDraft.value:emptyOrderInput(),[orderDraft,accountScope]);
  const setOrderInput=React.useCallback((action:React.SetStateAction<OrderInput>)=>setOrderDraft(current=>{
    const value=current.scope===accountScope?current.value:emptyOrderInput();
    return {scope:accountScope,value:typeof action==='function'?action(value):action};
  }),[accountScope]);

  useEffect(() => {
    setRunSummary("");
    setFailedStepIds([]);
    decisionCacheRef.current.clear();
    runningRef.current = false; setIsRunning(false);
  }, [selectedDriverId, orderInput, accountScope,multiple]);

  const loadHistory = React.useCallback(async () => {
    const requestedScope = accountScope;
    const [waits, orders, charging, nudges] = await Promise.all([
      api.intelligence.waits(20),
      api.intelligence.orderAssignments(20),
      api.intelligence.chargingDecisions(20),
      api.intelligence.nudges(20),
    ]);
    if (requestedScope !== accountRef.current) return false;
    setHistory({
      waits: waits.success ? waits.data : [],
      orders: orders.success ? orders.data : [],
      charging: charging.success ? charging.data : [],
      nudges: nudges.success ? nudges.data : [],
    });
    return waits.success && orders.success && charging.success && nudges.success;
  }, [accountScope]);

  useEffect(() => {
    let retired = false;
    async function load() {
      if (auth.status !== 'authenticated' || auth.reauthorizing) return;
      const [driversResult, vehiclesResult, mapResult, fleetResult] = await Promise.all([
        api.drivers.list(),
        api.vehicles.list(),
        api.intelligence.liveMap(),
        api.intelligence.fleetLive(),
        loadHistory(),
      ]);
      if (retired) return;
      if (driversResult.success) {
        setDrivers(driversResult.data);
        setSelectedDriverId(driversResult.data[0]?.id || "");
      } else {setDrivers([]);setSelectedDriverId('');}
      setVehicles(vehiclesResult.success?vehiclesResult.data:[]);
      setLiveMap(mapResult.success?mapResult.data:null);
      setFleetLive(fleetResult.success?fleetResult.data:null);
      setLoadedScope(accountScope);
      if (!driversResult.success || !vehiclesResult.success) {
        setError(driversResult.error || vehiclesResult.error || "Unable to load decision context.");
      }
    }
    load();
    return () => { retired = true; };
  }, [loadHistory, accountScope, auth.status, auth.reauthorizing]);

  const selectedDriver = useMemo(() => loadedScope === accountScope ? drivers.find((driver) => driver.id === selectedDriverId) : undefined, [drivers, selectedDriverId, loadedScope, accountScope]);
  const selectedLiveDriver = useMemo(
    () => (fleetLive?.drivers || []).find((row: any) => row.driver_id === selectedDriverId),
    [fleetLive, selectedDriverId]
  );
  const selectedVehicle = useMemo(() => {
    return loadedScope === accountScope ? vehicles.find((vehicle) => ((vehicle.latest_telemetry || vehicle.latest)?.driver_id ?? vehicle.latest_driver?.id) === selectedDriverId) : undefined;
  }, [selectedDriverId, vehicles, loadedScope, accountScope]);
  const selectedVehicleId=selectedVehicle?.id;
  useEffect(()=>{const example=fleetDemoOrder(selectedVehicleId);if(example&&selectedVehicleId){setOrderInput(example);setSeededVehicleId(selectedVehicleId);}},[selectedVehicleId,setOrderInput]);

  const decisionScope = JSON.stringify([accountScope, selectedDriverId, selectedVehicle?.id, orderInput,multiple]);
  const currentDecision = React.useRef(decisionScope); currentDecision.current = decisionScope;
  const wait = useOperationalResult<any>(decisionScope + '/wait', selectedVehicle?.id);
  const order = useOperationalResult<any>(decisionScope + '/order', null, true);
  const charging = useOperationalResult<any>(decisionScope + '/charging', selectedVehicle?.id, true);
  const waitResult = wait.data, orderResult = order.data, chargingResult = charging.data;
  const seedVehicle=activeFleetWorkspace()?.data.vehicles.find(v=>v.vehicle_id===selectedVehicle?.id);
  const seedCharge=[...(seedVehicle?.days||[])].reverse().flatMap(d=>d.charges).at(0) as any;

  const { supervision } = useSupervisorStatus(selectedVehicle?.id);

  const runDecisionStack = async () => {
    if (runningRef.current) return;
    setError("");
    setRunSummary("");
    if (!selectedDriver) {
      setError("Select a driver before running the decision stack.");
      return;
    }
    let context,orderPayload;
    try{context=decisionContext(drivers,vehicles,fleetLive,liveMap,selectedDriverId);orderPayload=parseOrderInput(orderInput);}
    catch(error){setError(error instanceof Error?error.message:'Enter valid order details.');return;}
    runningRef.current = true;
    setIsRunning(true);
    const requestedScope = decisionScope;
    const requests = { wait: wait.begin(), order: order.begin(), charging: charging.begin() };

    try {
    const steps=orderDecisionSteps(api,context,orderPayload,Boolean(activeFleetWorkspace()));
    const outcomes = await runCachedDecisionSteps(decisionCacheRef.current, steps);
    if (requestedScope !== currentDecision.current) return;
    wait.receive(requests.wait, outcomes.wait.result);
    order.receive(requests.order, outcomes.order.result);
    charging.receive(requests.charging, outcomes.charging.result);

    const failedSteps = steps.filter((step) => !outcomes[step.id].result?.success);
    const newSuccesses = steps.filter((step) => outcomes[step.id].result?.success && !outcomes[step.id].cached);
    const historyRefreshed = newSuccesses.length ? await loadHistory() : true;
    if (requestedScope !== currentDecision.current) return;
    const successfulCount = steps.length - failedSteps.length;
    setFailedStepIds(failedSteps.map((step) => step.id));

    if (failedSteps.length) {
      const names = failedSteps.map((step) => step.label).join(", ");
      setRunSummary(`Partial result: ${successfulCount} of ${steps.length} decisions completed. Retry will run only ${names}.`);
      setError(failedSteps.map((step) => `${step.label}: ${outcomes[step.id].result?.error || "request failed"}`).join(" "));
    } else {
      const cachedCount = steps.filter((step) => outcomes[step.id].cached).length;
      setRunSummary(cachedCount
        ? `Request receipt: ${cachedCount} previous response${cachedCount === 1 ? '' : 's'} reused within their evidence lifetime. Current guidance is shown separately below.`
        : `Request receipt: ${steps.length} requests completed. Current guidance is shown separately below.`);
    }
    if (!historyRefreshed) {
      setError((current) => `${current ? `${current} ` : ""}Decision history could not be refreshed.`);
    }
    } catch {
      if (requestedScope !== currentDecision.current) return;
      setError("Unable to complete the decision requests. Please try again.");
      setRunSummary("No new decisions completed. Retry the decision requests.");
    } finally {
      if (requestedScope === currentDecision.current) { runningRef.current = false; setIsRunning(false); }
    }
  };

  useEffect(()=>{
    if(!multiple&&activeFleetWorkspace()&&selectedDriver&&selectedVehicle&&seededVehicleId===selectedVehicle.id)void runDecisionStack();
    // Re-seed the selected vehicle only; editing the order retains the explicit Run control.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  },[accountScope,selectedDriverId,selectedVehicle?.id,seededVehicleId]);

  return (
    <RoleGuard allowedRoles={["trickee_admin", "fleet_operator"]}>
      <div className="space-y-8 pb-12">
        {selectedVehicle && <div className="finance-product"><SocEnergyPlanning vehicleId={selectedVehicle.id} routeKm={Math.max(0,Math.min(500,Number(orderInput.distanceKm)||0))} end={activeFleetWorkspace()?.data.end} /></div>}
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <h1 className="page-title mb-1">Wait, Order, Charging Decisions</h1>
            <p className="text-text-dim">Single operator console for dispatch timing, assignment, and opportunistic charging calls.</p>
          </div>
          <div className="flex flex-wrap gap-3">
            <select
              aria-label="Decision driver"
              disabled={controlsBusy}
              value={selectedDriverId}
              onChange={(event) => setSelectedDriverId(event.target.value)}
              className="h-10 min-w-[240px] rounded-lg border border-bg-border bg-bg-card px-3 text-sm text-text-primary outline-none focus:border-accent-teal"
            >
              {drivers.map((driver) => (
                <option key={driver.id} value={driver.id}>{driver.driver_code} - {driver.full_name}</option>
              ))}
            </select>
            {!multiple&&<Button type="submit" form="decision-order" isLoading={isRunning} disabled={batchRunning} className="gap-2">
              <Sparkles className="w-4 h-4" />
              {failedStepIds.length ? "Retry failed decisions" : "Run Decisions"}
            </Button>}
          </div>
        </div>

        {!multiple&&error && <Card className="border-accent-red/30 bg-accent-red/5"><p className="text-sm text-accent-red">{error}</p></Card>}
        <SupervisorPanel status={supervision} />
        {!multiple&&(order.error || charging.error) && <p role="status">{order.error || charging.error}</p>}
        {!multiple&&runSummary && <Card className="border-accent-teal/30 bg-accent-teal/5"><p className="text-sm text-text-primary">{runSummary}</p></Card>}

        <Card>
          <CardHeader><CardTitle>Order details</CardTitle></CardHeader>
          <CardContent>
            <div className="mb-4 flex flex-wrap gap-2" aria-label="Order entry mode"><Button type="button" variant={multiple?'outline':'primary'} disabled={controlsBusy} aria-pressed={!multiple} onClick={()=>setOrderMode({scope:accountScope,multiple:false})}>Single order</Button><Button type="button" variant={multiple?'primary':'outline'} disabled={controlsBusy} aria-pressed={multiple} onClick={()=>setOrderMode({scope:accountScope,multiple:true})}>Multiple orders</Button></div>
            <p className="mb-4 text-sm text-text-dim">Edit the selected vehicle’s latest working-trip example, or enter another order. The example keeps its Finance distance and pickup/drop-off locations.</p>
            {multiple&&<p className="mb-3 text-xs text-text-dim">The battery planner above applies to the current order in this editor. Add it below, then enter another order ID and its details.</p>}
            <form id="decision-order" onSubmit={(event) => { event.preventDefault(); if(!multiple)void runDecisionStack(); }} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {orderFields.map(([key, label, type, min, max]) => <label key={key} className="space-y-2 text-xs text-text-dim">
                <span>{label}</span>
                <input type={type} min={min} max={max} step={type === "number" ? "any" : undefined} maxLength={key === "orderId" ? 100 : undefined} required value={orderInput[key]} disabled={controlsBusy} onChange={(event) => setOrderInput((current) => ({...current, [key]: event.target.value}))} className="h-10 w-full rounded-lg border border-bg-border bg-bg-primary px-3 text-sm text-text-primary focus-visible:outline-accent-teal" />
              </label>)}
            </form>
            <div hidden={!multiple}><MultipleOrders key={accountScope} input={orderInput} onEdit={setOrderInput} drivers={loadedScope===accountScope?drivers:[]} vehicles={loadedScope===accountScope?vehicles:[]} fleetLive={loadedScope===accountScope?fleetLive:null} liveMap={loadedScope===accountScope?liveMap:null} driverId={selectedDriverId} accountScope={accountScope} enabled={multiple} blocked={isRunning} onRunningChange={setBatchRunning} refreshHistory={loadHistory}/></div>
          </CardContent>
        </Card>

        <div hidden={multiple}><div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-base flex items-center gap-2">
                <Clock className="w-4 h-4 text-accent-teal" />
                Wait Decision
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <Badge variant="outline">{waitResult?.wait_type || "Assumed preparation preview"}</Badge>
              <p className="text-3xl font-bold text-text-primary">{fmt(waitResult?.estimated_wait_min ?? waitResult?.wait_min ?? Number(orderInput.waitMinutes||3))} min</p>
              <p className="text-sm text-text-dim">{waitResult?.message || "Run decisions to review pickup wait and charging opportunity."}</p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base flex items-center gap-2">
                <PackageCheck className="w-4 h-4 text-accent-teal" />
                Order Assignment
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <Badge variant={orderResult ? 'success' : 'outline'}>{orderResult?.strategy || "Selected vehicle candidate"}</Badge>
              <p className="text-3xl font-bold text-text-primary">{(orderResult?drivers.find(d=>d.id===orderResult.assigned_driver_id)?.full_name:undefined) || selectedDriver?.full_name || "Choose a vehicle"}</p>
              <p className="text-sm text-text-dim">Score {fmt(orderResult?.assignment_score ?? orderResult?.score ?? selectedLiveDriver?.driving_score?.value, 2)}</p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base flex items-center gap-2">
                <BatteryCharging className="w-4 h-4 text-accent-teal" />
                Charging Decision
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <Badge variant={chargingResult?.chosen_option === "charge_now" ? "warning" : "info"}>
                {chargingResult?.chosen_option || "Assumed charging plan"}
              </Badge>
              <p className="text-xl font-bold text-text-primary">{chargingResult?.chosen_option==="enough_for_trip"?"No top-up needed for this example":chargingResult?.selected_charger?.name || seedCharge?.location?.name || "Selected vehicle charging outlook"}</p>
              <p className="text-sm text-text-dim">{chargingResult?.message || "Run decisions to compare charging now vs continuing."}</p>
            </CardContent>
          </Card>
        </div>

        </div>
        <PitchTelemetryCharts key={accountScope} compact prediction={<section aria-label="Predicted SOC for selected vehicle" className="finance-product space-y-4 xl:col-span-2">
          <h2 className="text-lg font-semibold text-text-primary">Predicted SOC{selectedVehicle?` · ${selectedVehicle.vehicle_code}`:''}</h2>
          {selectedVehicle?<SocForecastCard key={selectedVehicle.id} vehicleId={selectedVehicle.id}/>:<p className="text-sm text-text-dim">Select an assigned vehicle to view its SOC forecast.</p>}
          <p className="text-xs text-text-dim">The five-minute model outlook uses battery observations at the displayed times. The order’s trip budget uses separate dated battery inventory; this plot does not predict the entire delivery or combined orders.</p>
        </section>} />

        <Card>
          <CardHeader>
            <CardTitle className="text-base flex items-center gap-2">
              <History className="w-4 h-4 text-accent-teal" />
              Nudge and Outcome History
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-1 xl:grid-cols-4 gap-4">
              {[
                ["Waits", history.waits, "wait_type"],
                ["Orders", history.orders, "assigned_driver_id"],
                ["Charging", history.charging, "chosen_option"],
                ["Nudges", history.nudges, "nudge_type"],
              ].map(([title, rows, key]) => (
                <div key={String(title)} className="rounded-lg border border-bg-border bg-bg-primary/40 p-4">
                  <p className="text-sm font-bold text-text-primary mb-3">{String(title)}</p>
                  <div className="space-y-3">
                    {(rows as any[]).slice(0, 5).map((row) => (
                      <div key={row.id} className="border-b border-bg-border/60 pb-2 last:border-b-0">
                        <p className="text-xs font-semibold text-text-primary capitalize">{String(row[String(key)] || row.outcome || "record").replaceAll("_", " ")}</p>
                        <p className="text-[11px] text-text-dim">{shortDate(row.created_at || row.started_at)}</p>
                      </div>
                    ))}
                    {!(rows as any[]).length && <p className="text-xs text-text-dim">No records yet.</p>}
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>
    </RoleGuard>
  );
}
