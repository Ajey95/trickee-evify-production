"use client";

import React, { useEffect, useMemo, useState } from "react";
import { Activity, Battery, Bell, Bot, Car, Headphones, MessageSquare, Mic, MicOff, Navigation, RadioTower, Send, Sparkles, Users, Waves, Zap } from "lucide-react";
import { RoleGuard } from "@/fleet-release/components/layout/RoleGuard";
import { Button } from "@/fleet-release/components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "@/fleet-release/components/ui/Card";
import { Badge } from "@/fleet-release/components/ui/Badge";
import { api } from "@/lib/api";
import {assignedVehicleDriver,vehicleChoiceLabel} from '@/fleet-release/lib/ai-vehicle-selection';
import { Driver, Vehicle } from "@/fleet-release/types";
import { useAuth } from "@/fleet-release/components/FleetAuthBridge";
import { useSpeechRecognition } from "@/fleet-release/hooks/useSpeechRecognition";
import { useOperationalResult } from '@/fleet-release/hooks/useOperationalResult';
import { useSupervisorStatus } from '@/fleet-release/hooks/useSupervisorStatus';
import { SupervisorPanel } from '@/fleet-release/components/vehicle/SupervisorPanel';

type PanelKey = "assistant" | "notification" | "route" | "battery" | "charger" | "profile" | "fleet" | "coaching";
type ContextItem = { label: string; value: string; hint?: string };

const panels: Array<{ key: PanelKey; label: string; icon: any; description: string; cta: string }> = [
  { key: "assistant", label: "Ask Assistant", icon: MessageSquare, description: "Ask about the selected vehicle’s battery range, charging, work trips or Finance costs.", cta: "Ask assistant" },
  { key: "notification", label: "Send Nudge", icon: Bell, description: "Preview a grounded charging notification before sending.", cta: "Generate nudge" },
  { key: "route", label: "Explain Route", icon: Navigation, description: "Explain route choice from SOC, traffic, and charger context.", cta: "Explain route" },
  { key: "battery", label: "Battery Insight", icon: Battery, description: "Translate SOC into useful range and risk language.", cta: "Create insight" },
  { key: "charger", label: "Find Charger", icon: Zap, description: "Rank nearby charging options for this driver and stop window.", cta: "Recommend charger" },
  { key: "profile", label: "Driver Profile", icon: Car, description: "Review the deterministic driver memory profile.", cta: "Load profile" },
  { key: "fleet", label: "Fleet Summary", icon: Users, description: "Generate an operator summary from current fleet facts.", cta: "Summarize fleet" },
  { key: "coaching", label: "Coaching", icon: Sparkles, description: "Create end-of-shift coaching based on observed metrics.", cta: "Create coaching" },
];

function formatLabel(value: string) {
  return value.replaceAll("_", " ").replace(/\b\w/g, (char) => char.toUpperCase());
}

function formatPoint(point: { lat: number; lng: number }) {
  return Number.isFinite(point.lat) && Number.isFinite(point.lng) ? `${point.lat.toFixed(3)}, ${point.lng.toFixed(3)}` : "Not available";
}

function renderValue(value: any): React.ReactNode {
  if (value == null) return <span className="text-text-dim">Not available</span>;
  if (typeof value === "boolean") return <Badge variant={value ? "success" : "outline"}>{value ? "Yes" : "No"}</Badge>;
  if (typeof value === "number" || typeof value === "string") return <span>{String(value)}</span>;
  if (Array.isArray(value)) {
    if (!value.length) return <span className="text-text-dim">None</span>;
    return (
      <div className="space-y-2">
        {value.slice(0, 5).map((item, index) => (
          <div key={index} className="rounded-lg border border-bg-border bg-bg-primary/40 p-3">
            {renderValue(item)}
          </div>
        ))}
      </div>
    );
  }
  return (
    <div className="space-y-2">
      {Object.entries(value).slice(0, 8).map(([key, item]) => (
        <div key={key} className="flex items-start justify-between gap-4 border-b border-bg-border/60 pb-2 last:border-0 last:pb-0">
          <span className="text-xs uppercase tracking-wider text-text-dim">{formatLabel(key)}</span>
          <div className="max-w-[70%] text-right text-sm text-text-primary">{renderValue(item)}</div>
        </div>
      ))}
    </div>
  );
}

function ResultView({ result }: { result: any }) {
  if (!result) {
    return (
      <div className="flex min-h-[260px] items-center justify-center rounded-lg border border-dashed border-bg-border text-sm text-text-dim">
        Run an action to see grounded output.
      </div>
    );
  }
  const primary =
    result.answer ||
    result.message ||
    result.explanation ||
    result.reason ||
    result.summary ||
    result.range_translation ||
    result.risk_flag || (result.style_label ? `Driving profile: ${result.style_label}. Review acceleration and braking patterns alongside the same Finance work history.` : "");
  const secondary = { ...result };
  ["answer", "message", "explanation", "reason", "summary", "range_translation", "risk_flag", "supervision", "confidence", "workspace_fingerprint", "decision_authorized", "demo_only", "provenance", "vehicle_id", "driver_id", "fallback_used", "recommendation", "tools_used", "tool_evidence", "facts", "follow_up", "evidence_label"].forEach((key) => delete secondary[key]);
  return (
    <div className="space-y-4">
      {primary && (
        <div className="rounded-xl border border-accent-teal/30 bg-accent-teal/10 p-4">
          <p className="text-sm leading-6 text-text-primary">{String(primary)}</p>
        </div>
      )}
      {result.facts?.length>0&&<dl className="grid gap-3 sm:grid-cols-3">{result.facts.map((fact:any)=><div key={fact.label} className="rounded-lg border border-bg-border p-3"><dt className="text-xs text-text-dim">{fact.label}</dt><dd className="mt-1 text-sm font-semibold">{fact.value}</dd></div>)}</dl>}
      {result.style_label&&<dl className="grid gap-3 sm:grid-cols-2">{[['Driving style',result.style_label],['Driving score',result.driving_score?.value],['Trips in period',result.trips_this_week],['Energy used (kWh)',result.kwh_used_this_week]].filter(([,value])=>value!=null).map(([label,value])=><div key={String(label)} className="rounded-lg border border-bg-border p-3"><dt className="text-xs text-text-dim">{String(label)}</dt><dd className="mt-1 font-semibold">{String(value)}</dd></div>)}</dl>}
      {result.ranked_routes?.length>0&&<div className="space-y-2">{result.ranked_routes.map((route:any,index:number)=><div key={route.route_id||index} className="rounded-lg border border-bg-border p-3"><strong>{route.name||route.route_name}</strong><p className="text-sm text-text-dim">{route.distance_km} km · {route.duration_min} min · Estimated arrival charge {route.soc_end_pct}%</p></div>)}</div>}
      {result.chargers?.length>0&&<div className="space-y-2">{result.chargers.map((charger:any,i:number)=><div key={i} className="rounded-lg border border-bg-border p-3"><strong>{charger.name}</strong><p className="text-sm text-text-dim">Last seed purchase {charger.last_purchase}: ₹{charger.price_per_kwh}/kWh</p></div>)}</div>}
      {result.follow_up&&<p className="text-sm text-text-dim">{result.follow_up}</p>}
      {result.evidence_label&&<p className="text-xs text-text-dim">{result.evidence_label}</p>}
      {!primary&&Object.keys(secondary).length>0&&<div className="rounded-xl border border-bg-border p-4">{renderValue(secondary)}</div>}
    </div>
  );
}

export default function AiFeaturesPage() {
  const { user, status, reauthorizing } = useAuth();
  const contextScope = JSON.stringify([status, reauthorizing, user?.id, user?.role, user?.fleet_id]);
  const [loadedScope, setLoadedScope] = useState('');
  const [loadedDrivers, setDrivers] = useState<Driver[]>([]);
  const [loadedVehicles, setVehicles] = useState<Vehicle[]>([]);
  const drivers = useMemo(() => loadedScope === contextScope ? loadedDrivers : [], [loadedScope, contextScope, loadedDrivers]);
  const vehicles = useMemo(() => loadedScope === contextScope ? loadedVehicles : [], [loadedScope, contextScope, loadedVehicles]);
  const [selectedVehicleId, setSelectedVehicleId] = useState("");
  const [active, setActive] = useState<PanelKey>("assistant");
  const [message, setMessage] = useState("Can I reach my next stop with current battery?");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("Loading fleet context...");
  const [isLoading, setIsLoading] = useState(false);
  const voice = useSpeechRecognition({
    onTranscript: (transcript) => {
      setMessage(transcript);
      setActive("assistant");
    },
    onStatus: setNotice,
  });

  useEffect(() => {
    let retired = false;
    async function load() {
      let driverList: { success: boolean; data: Driver[]; error?: string };
      let vehicleList: { success: boolean; data: Vehicle[]; error?: string };

      try {
        if (user?.role === "driver") {
          const [driverResponse, vehicleResponse] = await Promise.all([
            api.drivers.me().then((result) => ({ ...result, data: result.success ? [result.data] : [] })),
            api.vehicles.mine(),
          ]);
          driverList = driverResponse;
          vehicleList = vehicleResponse;
        } else {
          const [driverResponse, vehicleResponse] = await Promise.all([api.drivers.list(), api.vehicles.list()]);
          driverList = driverResponse;
          vehicleList = vehicleResponse;
        }
      } catch {
        driverList = { success: false, data: [], error: "Unable to reach backend." };
        vehicleList = { success: false, data: [], error: "Unable to reach backend." };
      }

      if (retired) return;
      setLoadedScope(contextScope);
      if (driverList.success) {
        const nextDrivers = driverList.data;
        setDrivers(nextDrivers);
      } else setDrivers([]);
      if (vehicleList.success) {
        const nextVehicles = vehicleList.data;
        setVehicles(nextVehicles);
        setSelectedVehicleId(nextVehicles[0]?.id || "");
      } else {setVehicles([]);setSelectedVehicleId('');}
      if (!driverList.success || !vehicleList.success) {
        setError(driverList.error || vehicleList.error || "Unable to load fleet context.");
        setNotice("Fleet context is unavailable. Please reload to retry.");
      } else {
        setNotice(driverList.data.length && vehicleList.data.length ? "Fleet context loaded from the backend." : "No assigned drivers or vehicles. Ask your fleet administrator to complete your mapping.");
      }
    }
    if (user && status === 'authenticated' && !reauthorizing) load();
    return () => { retired = true; };
  }, [user, status, reauthorizing, contextScope]);

  const visiblePanels = useMemo(
    () => panels.filter((panel) => user?.role !== "driver" || panel.key !== "fleet"),
    [user?.role]
  );

  useEffect(() => {
    if (user?.role === "driver" && active === "fleet") setActive("assistant");
  }, [active, user?.role]);

  const selectedVehicle = useMemo(() => vehicles.find((vehicle) => vehicle.id === selectedVehicleId) || vehicles[0], [vehicles, selectedVehicleId]);
  const selectedDriver = useMemo(() => assignedVehicleDriver(selectedVehicle,drivers),[selectedVehicle,drivers]);
  const selectedDriverId=selectedDriver?.id||"";
  const latest: any = selectedVehicle?.latest || selectedVehicle?.latest_telemetry || {};
  const point = useMemo(
    () => ({ lat: Number(latest.lat ?? Number.NaN), lng: Number(latest.lng ?? Number.NaN) }),
    [latest.lat, latest.lng]
  );
  const soc = Number(latest.soc ?? Number.NaN);
  const [destinationLat, setDestinationLat] = useState("");
  const [destinationLng, setDestinationLng] = useState("");
  const [destinationKm, setDestinationKm] = useState("18");
  const [availableMinutes, setAvailableMinutes] = useState("15");
  const responseScope = JSON.stringify([contextScope, active, selectedDriverId, selectedVehicleId, message, destinationLat, destinationLng, destinationKm, availableMinutes]);
  const latestScope = React.useRef(responseScope); latestScope.current = responseScope;
  const publication = useOperationalResult<any>(responseScope, active === 'fleet' ? null : selectedVehicle?.id, false,
    !['profile', 'fleet', 'coaching'].includes(active));
  const result = publication.data;
  const { supervision } = useSupervisorStatus(selectedVehicle?.id);
  useEffect(() => { setIsLoading(false); setError(''); }, [responseScope]);
  const routeDestination = { lat: destinationLat.trim() ? Number(destinationLat) : Number.NaN, lng: destinationLng.trim() ? Number(destinationLng) : Number.NaN };
  const socLabel = Number.isFinite(soc) ? `${soc.toFixed(1)}%` : "Not available";
  const activePanel = visiblePanels.find((panel) => panel.key === active) || visiblePanels[0] || panels[0];
  const contextItems: ContextItem[] = (() => {
    const driverLabel = selectedDriver ? `${selectedDriver.driver_code} - ${selectedDriver.full_name}` : "No driver selected";
    const vehicleLabel = selectedVehicle?vehicleChoiceLabel(selectedVehicle):"No vehicle selected";
    const speed = latest.speed != null ? `${Number(latest.speed).toFixed(1)} km/h` : "Not available";
    const temp = latest.temp_max != null ? `${Number(latest.temp_max).toFixed(1)}C` : "Not available";
    const current = latest.current != null ? `${Number(latest.current).toFixed(1)} A` : "Not available";
    const recordedAt = latest.recorded_at ? new Date(latest.recorded_at).toLocaleString() : "Not available";
    const base: ContextItem[] = [
      { label: "Driver", value: driverLabel, hint: "Permission and profile scope" },
      { label: "Vehicle", value: vehicleLabel, hint: "Telemetry source" },
    ];

    if (active === "assistant") {
      return [
        ...base,
        { label: "Question", value: message.slice(0, 80) || "No message", hint: "Driver-facing prompt" },
        { label: "Location", value: formatPoint(point), hint: "Used only if charger/location tools are needed" },
      ];
    }
    if (active === "notification") {
      return [
        ...base,
        { label: "Alert type", value: "Charging opportunity", hint: "Backend decides alert category" },
        { label: "Severity", value: soc < 20 ? "High" : "Medium", hint: "LLM cannot change severity" },
        { label: "SOC", value: socLabel, hint: "From latest vehicle telemetry" },
        { label: "Tools", value: "Profile, battery, vehicle, charger", hint: "Allowed backend facts only" },
      ];
    }
    if (active === "route") {
      return [
        ...base,
        { label: "Origin", value: formatPoint(point), hint: "Reported coordinates; fresh road authority is separate" },
        { label: "Destination", value: formatPoint(routeDestination), hint: "Entered route destination" },
        { label: "SOC", value: socLabel, hint: "Battery margin input" },
        { label: "Tools", value: "Route score, traffic/weather, battery, chargers", hint: "Explanation cannot change route rank" },
      ];
    }
    if (active === "battery") {
      return [
        ...base,
        { label: "SOC", value: socLabel, hint: "Range translation input" },
        { label: "Speed", value: speed, hint: "Latest telemetry" },
        { label: "Temperature", value: temp, hint: "Thermal context" },
        { label: "Current draw", value: current, hint: "Drain-vs-baseline signal" },
      ];
    }
    if (active === "charger") {
      return [
        ...base,
        { label: "Location", value: formatPoint(point), hint: "Nearest charger search center" },
        { label: "SOC", value: socLabel, hint: "Urgency and gain estimate" },
        { label: "Destination", value: `${destinationKm} km`, hint: "Entered trip distance" },
        { label: "Wait window", value: `${availableMinutes} min`, hint: "Entered charge window" },
      ];
    }
    if (active === "profile") {
      return [
        ...base,
        { label: "Telemetry age", value: recordedAt, hint: "Latest profile signal freshness" },
        { label: "SOC", value: socLabel, hint: "Recent behavior context" },
      ];
    }
    if (active === "fleet") {
      return [
        { label: "Summary type", value: "Realtime", hint: "Operator-facing snapshot" },
        { label: "Vehicles loaded", value: String(vehicles.length), hint: "Current UI scope" },
        { label: "Drivers loaded", value: String(drivers.length), hint: "Current UI scope" },
        { label: "Tools", value: "Fleet status only", hint: "No invented vehicles or risks" },
      ];
    }
    return [
      ...base,
      { label: "Mode", value: "Shift", hint: "Coaching window" },
      { label: "Baseline", value: "Driver first, fleet fallback", hint: "Comparison rule" },
      { label: "Telemetry age", value: recordedAt, hint: "Latest observed data" },
    ];
  })();

  async function runPanel() {
    setNotice("");
    publication.clear('');
    if (active !== "fleet" && (!selectedDriverId || !selectedVehicle?.id)) {
      setError("Select a vehicle with an assigned driver before requesting intelligence.");
      return;
    }
    if (["battery", "route", "charger", "notification"].includes(active) && !Number.isFinite(soc)) {
      setError("Current battery telemetry is unavailable for this vehicle.");
      return;
    }
    if (["route", "charger"].includes(active) && (!Number.isFinite(point.lat) || !Number.isFinite(point.lng))) {
      setError("Current GPS coordinates are unavailable for this vehicle.");
      return;
    }
    if (active === "route" && (!Number.isFinite(routeDestination.lat) || !Number.isFinite(routeDestination.lng) || Math.abs(routeDestination.lat) > 90 || Math.abs(routeDestination.lng) > 180)) {
      setError("Enter valid destination latitude and longitude.");
      return;
    }
    if (active === "charger" && (!(Number(destinationKm) > 0) || !(Number(availableMinutes) > 0))) {
      setError("Enter a positive trip distance and charging window.");
      return;
    }
    if (active === "fleet" && user?.role === "driver") {
      setError("Fleet summary is available only to fleet managers and admins.");
      return;
    }
    setIsLoading(true);
    setError("");
    const requestedScope = responseScope;
    const ticket = publication.begin();
    const common = { driver_id: selectedDriverId, vehicle_id: selectedVehicle?.id };
    let response;
    if (active === "assistant") {
      response = await api.assistant.message({ ...common, channel: "app", message, ...(Number.isFinite(point.lat) && Number.isFinite(point.lng) ? { location: point } : {}) });
    } else if (active === "notification") {
      response = await api.notifications.personalize({
        ...common,
        alert_type: "charging_opportunity",
        severity: soc < 20 ? "high" : "medium",
        action: "Review the nearest charging option before accepting a longer route",
        raw_data: { soc, lat: point.lat, lng: point.lng },
      });
    } else if (active === "route") {
      response = await api.routes.explain({
        ...common,
        origin: point,
        destination: routeDestination,
        current_soc: soc,
        routes: ["A", "B", "C"],
      });
    } else if (active === "battery") {
      response = await api.battery.insight({ ...common, current_soc: soc, trip_context: {}, environment_context: {} });
    } else if (active === "charger") {
      response = await api.chargers.recommend({ ...common, ...point, soc, destination_km: Number(destinationKm), available_time_min: Number(availableMinutes) });
    } else if (active === "profile") {
      response = await api.drivers.profile(selectedDriverId);
    } else if (active === "fleet") {
      response = await api.fleet.summary({ summary_type: "realtime" });
    } else {
      response = await api.drivers.coaching(selectedDriverId, { ...common, mode: "shift" });
    }
    if (requestedScope !== latestScope.current) return;
    publication.receive(ticket, response);
    if (response.success) {
      setNotice("Response received; current guidance expires with its supporting evidence.");
    } else {
      setError(response.error || "The request failed. Please try again.");
      setNotice("");
    }
    setIsLoading(false);
  }

  return (
    <RoleGuard allowedRoles={["driver", "trickee_admin", "fleet_operator"]}>
      <div className="space-y-6 pb-12">
        <div className="overflow-hidden rounded-xl border border-accent-teal/20 bg-[linear-gradient(135deg,rgba(0,180,216,0.16),rgba(15,19,26,0.94)_42%,rgba(63,185,80,0.10))] p-5 shadow-2xl shadow-black/20 md:p-6">
          <div className="grid gap-6 xl:grid-cols-[1.15fr,0.85fr] xl:items-end">
            <div className="space-y-5">
              <div>
                <h1 className="page-title mb-2">Voice Intelligence</h1>
                <p className="max-w-3xl text-sm leading-6 text-text-dim md:text-base">
                  A voice-ready EV command center for driver questions, route reasoning, charger decisions, and operator summaries. Answers use your assigned fleet and vehicle context.
                </p>
              </div>
              <div className="grid gap-3 sm:grid-cols-3">
                <div className="rounded-lg border border-white/10 bg-black/20 p-3">
                  <div className="flex items-center gap-2 text-accent-teal">
                    <RadioTower className="h-4 w-4" />
                    <span className="text-[11px] font-semibold uppercase tracking-wider">Signal</span>
                  </div>
                  <p className="mt-2 text-xl font-bold text-text-primary">{drivers.length && vehicles.length ? "Fleet loaded" : "No fleet context"}</p>
                  <p className="mt-1 text-xs text-text-dim">API-backed intelligence</p>
                </div>
                <div className="rounded-lg border border-white/10 bg-black/20 p-3">
                  <div className="flex items-center gap-2 text-accent-green">
                    <Activity className="h-4 w-4" />
                    <span className="text-[11px] font-semibold uppercase tracking-wider">Fleet Pulse</span>
                  </div>
                  <p className="mt-2 text-xl font-bold text-text-primary">{socLabel} SOC</p>
                  <p className="mt-1 text-xs text-text-dim">{selectedVehicle?.vehicle_code || "No assigned vehicle"} under watch</p>
                </div>
                <div className="rounded-lg border border-white/10 bg-black/20 p-3">
                  <div className="flex items-center gap-2 text-accent-amber">
                    <Headphones className="h-4 w-4" />
                    <span className="text-[11px] font-semibold uppercase tracking-wider">Voice Layer</span>
                  </div>
                  <p className="mt-2 text-xl font-bold text-text-primary">{voice.isListening ? "Listening" : "Ready"}</p>
                  <p className="mt-1 text-xs text-text-dim">{voice.isSupported ? "Browser speech input" : "Typed fallback"}</p>
                </div>
              </div>
            </div>
            <div className="rounded-xl border border-white/10 bg-[#07090d]/72 p-4">
              <div className="mb-3 flex items-center justify-between gap-3">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wider text-accent-teal">Voice command</p>
                  <p className="mt-1 text-sm text-text-dim">Tap the mic and ask about battery, routes, drivers, or chargers.</p>
                </div>
                <button
                  type="button"
                  onClick={voice.isListening ? voice.stop : voice.start}
                  className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-full border transition ${
                    voice.isListening
                      ? "border-accent-red bg-accent-red text-white"
                      : "border-accent-teal/35 bg-accent-teal/10 text-accent-teal hover:border-accent-teal"
                  }`}
                  aria-label={voice.isListening ? "Stop voice input" : "Start voice input"}
                >
                  {voice.isListening ? <MicOff className="h-5 w-5" /> : <Mic className="h-5 w-5" />}
                </button>
              </div>
              <div className="rounded-lg border border-bg-border bg-bg-primary/60 p-3">
                <div className="flex items-center gap-2 text-xs text-text-dim">
                  <Waves className="h-4 w-4 text-accent-teal" />
                  Current prompt
                </div>
                <p className="mt-2 text-sm leading-6 text-text-primary">{message}</p>
              </div>
            </div>
          </div>
        </div>

        <div className="flex flex-col gap-4 xl:flex-row xl:items-end xl:justify-between">
          <div>
            <h2 className="section-title mb-1">AI Workspace</h2>
            <p className="text-text-dim">Driver assistant, notification previews, route reasoning, charging guidance, and coaching.</p>
          </div>
          <div className="flex w-full flex-col gap-3 sm:flex-row sm:flex-wrap xl:w-auto">
            <select aria-label="Vehicle" value={selectedVehicle?.id||""} onChange={(event) => setSelectedVehicleId(event.target.value)} className="h-10 w-full rounded-lg border border-bg-border bg-bg-card px-3 text-sm text-text-primary outline-none focus:border-accent-teal sm:min-w-[280px] sm:w-auto">
              {!vehicles.length&&<option value="">No assigned vehicles</option>}
              {vehicles.map((vehicle) => <option key={vehicle.id} value={vehicle.id}>{vehicleChoiceLabel(vehicle)}</option>)}
            </select>
            {selectedVehicle?.vehicle_name_reference&&<details className="text-xs text-text-dim"><summary className="cursor-pointer">Vehicle name source</summary><p>{selectedVehicle.vehicle_name_reference.evidence_status==='assumed'?'Assumed Finance model reference.':'Vehicle model reference.'} Original source check: {selectedVehicle.vehicle_name_reference.source_checked_on||'Needs verification'}.</p>{selectedVehicle.vehicle_name_reference.source_url&&/^https?:\/\//.test(selectedVehicle.vehicle_name_reference.source_url)&&<a className="underline" href={selectedVehicle.vehicle_name_reference.source_url} target="_blank" rel="noreferrer">View model reference</a>}</details>}
            {selectedVehicle&&!selectedDriver&&<p className="text-xs text-text-dim">This vehicle needs a clear driver assignment before using vehicle actions.</p>}
          </div>
        </div>

        {notice && <Card className="border-accent-teal/20 bg-accent-teal/5"><p className="text-sm text-accent-teal">{notice}</p></Card>}
        <SupervisorPanel status={publication.supervision?.mode === 'fault' ? publication.supervision : supervision} />
        {publication.error && <p role="status">{publication.error}</p>}

        <div className="grid grid-cols-2 gap-2 sm:gap-3 md:grid-cols-4 xl:grid-cols-8">
          {visiblePanels.map(({ key, label, icon: Icon }) => (
            <button
              key={key}
              onClick={() => setActive(key)}
              className={`min-h-24 rounded-lg border p-3 text-left transition-colors ${active === key ? "border-accent-teal bg-accent-teal/10" : "border-bg-border bg-bg-card hover:border-accent-teal/40"}`}
            >
              <Icon className="mb-3 h-4 w-4 text-accent-teal" />
              <span className="text-xs font-semibold text-text-primary">{label}</span>
            </button>
          ))}
        </div>

        {error && <Card className="border-accent-red/30 bg-accent-red/5"><p className="text-sm text-accent-red">{error}</p></Card>}

        <div className="grid grid-cols-1 gap-6 xl:grid-cols-[420px,1fr]">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <Bot className="h-4 w-4 text-accent-teal" />
                {activePanel.label}
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <p className="text-sm leading-6 text-text-dim">{activePanel.description}</p>
              {active === "assistant" && (
                <div className="space-y-3">
                  <textarea
                    value={message}
                    onChange={(event) => setMessage(event.target.value)}
                    className="min-h-32 w-full resize-none rounded-lg border border-bg-border bg-bg-primary/50 p-3 text-sm text-text-primary outline-none focus:border-accent-teal"
                  />
                  <div className="grid gap-2 sm:grid-cols-[1fr,auto]">
                    <div className="rounded-lg border border-bg-border bg-bg-primary/40 px-3 py-2 text-xs leading-5 text-text-dim">
                      Try: Which vehicle needs charging before the next route?
                    </div>
                    <Button type="button" variant={voice.isListening ? "danger" : "secondary"} onClick={voice.isListening ? voice.stop : voice.start} className="gap-2">
                      {voice.isListening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
                      {voice.isListening ? "Stop" : "Voice"}
                    </Button>
                  </div>
                </div>
              )}
              {active !== "assistant" && (
                <div className="rounded-xl border border-bg-border bg-bg-primary/40 p-4">
                  <p className="text-xs uppercase tracking-wider text-text-dim">Backend Context</p>
                  <p className="mt-2 text-sm leading-6 text-text-primary">
                    The backend resolves additional facts through allowed tools before generating language. These cards show the visible scenario inputs for this feature.
                  </p>
                </div>
              )}
              {active === "route" && (
                <div className="grid gap-3 sm:grid-cols-2">
                  <label className="text-sm">Destination latitude<input type="number" min="-90" max="90" step="any" value={destinationLat} onChange={event => setDestinationLat(event.target.value)} className="mt-2 w-full rounded border border-bg-border bg-bg-primary p-3" /></label>
                  <label className="text-sm">Destination longitude<input type="number" min="-180" max="180" step="any" value={destinationLng} onChange={event => setDestinationLng(event.target.value)} className="mt-2 w-full rounded border border-bg-border bg-bg-primary p-3" /></label>
                </div>
              )}
              {active === "charger" && (
                <div className="grid gap-3 sm:grid-cols-2">
                  <label className="text-sm">Trip distance (km)<input type="number" min="0.1" step="0.1" value={destinationKm} onChange={event => setDestinationKm(event.target.value)} className="mt-2 w-full rounded border border-bg-border bg-bg-primary p-3" /></label>
                  <label className="text-sm">Charging window (minutes)<input type="number" min="1" value={availableMinutes} onChange={event => setAvailableMinutes(event.target.value)} className="mt-2 w-full rounded border border-bg-border bg-bg-primary p-3" /></label>
                </div>
              )}
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {contextItems.map((item) => (
                  <div key={`${item.label}-${item.value}`} className="rounded-lg border border-bg-border bg-bg-primary/40 p-3">
                    <p className="text-[10px] uppercase tracking-wider text-text-dim">{item.label}</p>
                    <p className="mt-1 break-words text-sm font-semibold text-text-primary">{item.value}</p>
                    {item.hint && <p className="mt-2 text-[11px] leading-4 text-text-dim">{item.hint}</p>}
                  </div>
                ))}
              </div>
              <Button onClick={runPanel} isLoading={isLoading} className="w-full gap-2">
                <Send className="h-4 w-4" />
                {activePanel.cta}
              </Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center justify-between text-base">
                Result
                {result?.fallback_used && <Badge variant="warning">Fallback</Badge>}
              </CardTitle>
            </CardHeader>
            <CardContent>
              <ResultView result={result} />
            </CardContent>
          </Card>
        </div>
      </div>
    </RoleGuard>
  );
}
