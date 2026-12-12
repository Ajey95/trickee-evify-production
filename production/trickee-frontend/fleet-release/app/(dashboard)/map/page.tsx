"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Activity, BatteryCharging, Clock, LocateFixed, MapPin, RefreshCcw, TriangleAlert } from "lucide-react";
import { LiveMapPanel } from "@/fleet-release/components/map/LiveMapPanel";
import { RoleGuard } from "@/fleet-release/components/layout/RoleGuard";
import { Card, CardContent, CardHeader, CardTitle } from "@/fleet-release/components/ui/Card";
import { Button } from "@/fleet-release/components/ui/Button";
import { api,fetcher } from "@/lib/api";
import {FleetChargingStations} from "@/fleet-release/components/map/FleetChargingStations";
import type {StationSearch} from "@/fleet-release/lib/charging-stations";
import { useDriverLocationWS } from "@/fleet-release/hooks/useDriverLocationWS";
import { useVisibilityPolling } from "@/fleet-release/hooks/useVisibilityPolling";
import { useAuth } from "@/fleet-release/components/FleetAuthBridge";
import { readAuthSessionVersion } from '@/lib/auth-storage';
import { observedSoc } from '@/fleet-release/lib/observed-telemetry';
import {FleetStopInfo} from '@/fleet-release/components/map/FleetStopInfo';

const MAP_POLL_MS = 30_000;
const MAP_REQUEST_TIMEOUT_MS = 20_000;
type BrowserLocation = { lat: number; lng: number; accuracy_m?: number; captured_at: string };

function isTransientMapError(message?: string) {
  const text = (message || "").toLowerCase();
  return text.includes("timed out") || text.includes("failed to fetch") || text.includes("network");
}

export default function LiveMapPage() {
  const { user, status, reauthorizing } = useAuth();
  const enabled = status === 'authenticated' && !reauthorizing;
  const accountScope = JSON.stringify([status, reauthorizing, user?.id, user?.role, user?.fleet_id, user?.driver_id, readAuthSessionVersion()]);
  const currentAccount = React.useRef(accountScope); currentAccount.current = accountScope;
  const [selection, setSelection] = useState({ scope: accountScope, id: '' });
  const selectedDriverId = selection.scope === accountScope ? selection.id : '';
  const setSelectedDriverId = (id: string) => setSelection({ scope: accountScope, id });
  const [isLoading, setIsLoading] = useState(true);
  const [browserLocation, setBrowserLocation] = useState<BrowserLocation | null>(null);
  const [locationStatus, setLocationStatus] = useState<"idle" | "requesting" | "enabled" | "blocked">("idle");
  const locationWatchIdRef = React.useRef<number | null>(null);
  const alive = React.useRef(false);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
  const { data: wsMapData, connected: wsConnected } = useDriverLocationWS(selectedDriverId || undefined);
  const marker = useMemo(() => ({ accountScope, selectedDriverId, wsConnected }), [accountScope, selectedDriverId, wsConnected]);
  const currentMarker = React.useRef(marker); currentMarker.current = marker;
  const [failure, setFailure] = useState<{ marker: object; message: string } | null>(null);
  const error = failure?.marker === marker ? failure.message : '';
  const setError = useCallback((message: string) => setFailure({ marker: currentMarker.current, message }), []);
  type Snapshot = { marker: object; data: any; receivedAt: Date };
  const [stream, setStream] = useState<Snapshot | null>(null);
  const [rest, setRest] = useState<Snapshot | null>(null);
  const [fleet, setFleet] = useState<{ scope: string; data: any } | null>(null);
  const mapFlight = React.useRef<{ marker: object; controller: AbortController; promise: ReturnType<typeof api.intelligence.liveMap> } | null>(null);
  const snapshot = enabled ? stream?.marker === marker && wsConnected ? stream : rest?.marker === marker ? rest : null : null;
  const mapData = snapshot?.data || null;
  const [stationRadius,setStationRadius]=useState(10000);
  const [stationRefresh,setStationRefresh]=useState(0);
  const [stationResult,setStationResult]=useState<{key:string;data:StationSearch|null;error?:string;loading:boolean}|null>(null);
  const periodStart=mapData?.fleet_period?.start;
  const periodEnd=mapData?.fleet_period?.end;
  const stationKey=JSON.stringify([accountScope,selectedDriverId,periodStart,periodEnd,stationRadius]);
  const stationSnapshot=enabled&&stationResult?.key===stationKey?stationResult:null;
  useEffect(()=>{
    if(!enabled||!periodStart||!periodEnd)return;
    let cancelled=false;const controller=new AbortController();
    const query=new URLSearchParams({start:periodStart,end:periodEnd,radius_m:String(stationRadius)});
    if(selectedDriverId)query.set('vehicle_id',selectedDriverId);
    // Station reads run separately so the vehicle map remains usable while they load.
    setStationResult(previous=>({key:stationKey,data:previous?.key===stationKey?previous.data:null,loading:true}));
    fetcher<StationSearch>(`/fleet/dataset/chargers?${query}`,{signal:controller.signal,timeoutMs:60000,cacheTtlMs:0,cache:'no-store'}).then(result=>{
      if(cancelled)return;
      setStationResult({key:stationKey,data:result.success?result.data:null,error:result.success?undefined:result.error||'Unable to load station listings.',loading:false});
    });
    return()=>{cancelled=true;controller.abort();};
  },[enabled,periodStart,periodEnd,selectedDriverId,stationRadius,stationKey,stationRefresh]);
  const renderedMapData=useMemo(()=>mapData?.fleet_period?{...mapData,charger_points:stationSnapshot?.data?.stations||[],charger_search:stationSnapshot?.data?{radius_m:stationSnapshot.data.radius_m,revision:stationSnapshot.data.catalog.source_revision}:null}:mapData,[mapData,stationSnapshot]);
  const lastSync = snapshot?.receivedAt || null;
  const fleetLive = enabled && fleet?.scope === accountScope ? fleet.data : null;

  const drivers = useMemo(() => fleetLive?.drivers || [], [fleetLive]);
  const visibleVehicles = useMemo(() => {
    const rows = mapData?.vehicle_points || [];
    return selectedDriverId ? rows.filter((row: any) => row.driver_id === selectedDriverId) : rows;
  }, [mapData, selectedDriverId]);

  useEffect(() => {
    if (!wsMapData || !enabled) { setStream(null); return; }
    setStream({ marker, data: wsMapData, receivedAt: new Date() });
    setError("");
    setIsLoading(false);
  }, [wsMapData, marker, enabled, setError]);
  useEffect(() => () => {
    if (mapFlight.current?.marker === marker) {
      mapFlight.current.controller.abort(); mapFlight.current = null;
    }
  }, [marker]);

  const readMap = useCallback(async () => {
    if (!enabled) return null;
    const requested = currentMarker.current;
    const previous = mapFlight.current;
    if (previous?.marker === requested) return { marker: requested, result: await previous.promise };
    const controller = new AbortController();
    const pending = { marker: requested, controller, promise: api.intelligence.liveMap(selectedDriverId || undefined, {
      timeoutMs: MAP_REQUEST_TIMEOUT_MS, cacheTtlMs: 0, signal: controller.signal, cache: 'no-store',
    }) };
    mapFlight.current = pending;
    try { return { marker: requested, result: await pending.promise }; }
    finally { if (mapFlight.current === pending) mapFlight.current = null; }
  }, [enabled, selectedDriverId]);

  const pollLiveMap = useCallback(async () => {
    const request = await readMap();
    if (!request || !alive.current || request.marker !== currentMarker.current) return;
    const result = request.result;
    if (result.success) {
      setRest({ marker: request.marker, data: result.data, receivedAt: new Date() });
      setError("");
    } else {
      setRest(null);
      if (!isTransientMapError(result.error)) setError(result.error || "Unable to refresh map observations");
    }
  }, [readMap, setError]);

  // Fallback only: when WebSocket is unavailable, refresh through REST with
  // visibility/idle awareness, backoff in the hook, and no overlapping calls.
  useVisibilityPolling(pollLiveMap, {
    enabled: enabled && !wsConnected,
    intervalMs: MAP_POLL_MS,
    immediate: true,
  });

  // ── Manual / initial load (also refreshes fleet summary) ─────────────────
  const loadMap = useCallback(async () => {
    if (!enabled) return;
    const requestedAccount = accountScope;
    setIsLoading(true);
    setStationRefresh(value=>value+1);
    const [request, fleetResult] = await Promise.all([
      readMap(),
      user?.role === "driver"
        ? Promise.resolve({ success: false, data: null })
        : api.intelligence.fleetLive(),
    ]);
    if (!alive.current || requestedAccount !== currentAccount.current) return;
    if (request?.marker === currentMarker.current) {
      if (request.result.success) {
        setRest({ marker: request.marker, data: request.result.data, receivedAt: new Date() }); setError('');
      } else {
        setRest(null);
        const message = request.result.error || 'Map observations are unavailable.';
        if (!isTransientMapError(message)) setError(message);
      }
    }
    setFleet({ scope: requestedAccount, data: fleetResult.success ? fleetResult.data : null });
    setIsLoading(false);
  }, [accountScope, enabled, readMap, user?.role, setError]);

  // Run once on mount (and when selectedDriverId changes) to populate the page
  // immediately, before the WebSocket delivers its first push.
  useEffect(() => {
    loadMap();
  }, [loadMap]);

  const applyBrowserPosition = useCallback((position: GeolocationPosition) => {
    setBrowserLocation({
      lat: position.coords.latitude,
      lng: position.coords.longitude,
      accuracy_m: position.coords.accuracy,
      captured_at: new Date(position.timestamp).toISOString(),
    });
    setLocationStatus("enabled");
    setError("");
  }, [setError]);

  const clearBrowserLocationWatch = useCallback(() => {
    if (locationWatchIdRef.current !== null && "geolocation" in navigator) {
      navigator.geolocation.clearWatch(locationWatchIdRef.current);
      locationWatchIdRef.current = null;
    }
  }, []);

  const stopBrowserLocation = useCallback(() => {
    clearBrowserLocationWatch();
    setLocationStatus("idle");
  }, [clearBrowserLocationWatch]);

  const requestBrowserLocation = useCallback(() => {
    if (locationStatus === "enabled") {
      stopBrowserLocation();
      return;
    }

    if (!("geolocation" in navigator)) {
      setLocationStatus("blocked");
      setError("This browser does not support location access.");
      return;
    }

    setLocationStatus("requesting");
    const options: PositionOptions = {
      enableHighAccuracy: true,
      maximumAge: 10_000,
      timeout: 15_000,
    };

    navigator.geolocation.getCurrentPosition(
      applyBrowserPosition,
      (geoError) => {
        setLocationStatus("blocked");
        setError(geoError.message || "Location permission was not allowed.");
      },
      options
    );

    clearBrowserLocationWatch();
    locationWatchIdRef.current = navigator.geolocation.watchPosition(
      applyBrowserPosition,
      (geoError) => {
        setLocationStatus("blocked");
        setError(geoError.message || "Location permission was not allowed.");
      },
      options
    );
  }, [applyBrowserPosition, clearBrowserLocationWatch, locationStatus, stopBrowserLocation, setError]);

  useEffect(() => clearBrowserLocationWatch, [clearBrowserLocationWatch]);

  useEffect(() => {
    if (user?.role === "driver" && locationStatus === "idle") {
      requestBrowserLocation();
    }
  }, [locationStatus, requestBrowserLocation, user?.role]);

  return (
    <RoleGuard allowedRoles={["trickee_admin", "fleet_operator", "driver"]}>
      <div className="space-y-6 pb-10">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <h1 className="page-title mb-1">Live Fleet Map</h1>
            <p className="text-text-dim">Reported positions and dated observations. Map heuristics do not establish current battery safety or driving permission.</p>
          </div>
          <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-center">
            <select
              aria-label="Map vehicle"
              value={selectedDriverId}
              onChange={(event) => setSelectedDriverId(event.target.value)}
              className="h-10 w-full rounded-lg border border-bg-border bg-bg-card px-3 text-sm text-text-primary outline-none focus:border-accent-teal sm:min-w-[220px] sm:w-auto"
            >
              <option value="">All drivers</option>
              {drivers.map((driver: any) => (
                <option key={driver.driver_id} value={driver.driver_id}>
                  {driver.driver_code} - {driver.driver_name}
                </option>
              ))}
            </select>
            <Button variant="outline" size="sm" className="min-h-10 gap-2" onClick={loadMap} disabled={isLoading}>
              <RefreshCcw className={`w-4 h-4 ${isLoading ? "animate-spin" : ""}`} />
              Refresh
            </Button>
            <Button
              variant={locationStatus === "enabled" ? "primary" : "outline"}
              size="sm"
              className="min-h-10 gap-2"
              onClick={requestBrowserLocation}
              disabled={locationStatus === "requesting"}
              title="Ask this browser for location permission"
            >
              <LocateFixed className={`w-4 h-4 ${locationStatus === "requesting" ? "animate-pulse" : ""}`} />
              {locationStatus === "enabled" ? "Location On" : "Use my location"}
            </Button>
          </div>
        </div>

        <div className="grid grid-cols-2 md:grid-cols-6 gap-4">
          {[
            ["Vehicles", visibleVehicles.length, Activity],
            ["Recorded risk flags", fleetLive?.summary?.battery_risk_drivers ?? 'Unavailable', TriangleAlert],
            [mapData?.stop_summary?'Waiting stops':"Waiting", mapData?.stop_summary?.waiting??fleetLive?.summary?.stuck_or_waiting_drivers ?? 'Unavailable', Clock],
            ["Stops",mapData?.stop_summary?.total??mapData?.frequent_stop_zones?.length??0,MapPin],
            ["Chargers", renderedMapData?.charger_points?.length || 0, BatteryCharging],
            ["Low SOC Zones", mapData?.low_soc_zones?.length || 0, MapPin],
          ].map(([label, value, Icon]) => (
            <Card key={String(label)} className="p-4">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <p className="text-xl font-bold text-text-primary">{String(value)}</p>
                  <p className="text-[10px] uppercase tracking-wider text-text-dim">{String(label)}</p>
                </div>
                <Icon className="w-5 h-5 text-accent-teal" />
              </div>
            </Card>
          ))}
        </div>

        {error && (
          <Card className="border-accent-red/30 bg-accent-red/5">
            <p className="text-sm text-accent-red">{error}</p>
          </Card>
        )}

        <Card className="p-4">
          {isLoading && !mapData ? (
            <div className="relative min-h-[560px] overflow-hidden rounded-[22px] border border-white/10 bg-[#eef0ec]">
              <div className="absolute inset-0 bg-[linear-gradient(115deg,transparent,rgba(255,255,255,0.55),transparent)] animate-pulse" />
              <div className="absolute left-5 top-5 h-20 w-56 rounded-2xl bg-white/60" />
              <div className="absolute bottom-5 left-5 h-10 w-96 max-w-[calc(100%-7rem)] rounded-2xl bg-white/60" />
              <div className="absolute bottom-5 right-5 h-24 w-11 rounded-2xl bg-white/60" />
              <div className="absolute left-[28%] top-[42%] h-8 w-28 rounded-full bg-white/70" />
              <div className="absolute left-[58%] top-[36%] h-8 w-28 rounded-full bg-white/70" />
              <div className="absolute left-[48%] top-[62%] h-24 w-24 rounded-full border border-[#df6d63]/30 bg-[#df6d63]/10" />
            </div>
          ) : (
            <LiveMapPanel
              data={renderedMapData}
              selectedDriverId={selectedDriverId || undefined}
              wsConnected={wsConnected}
              userLocation={browserLocation}
            />
          )}
        </Card>

        {mapData?.stop_events&&mapData?.stop_summary&&<FleetStopInfo key={accountScope} events={mapData.stop_events} summary={mapData.stop_summary}/>}

        <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Reported vehicle positions</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {visibleVehicles.slice(0, 8).map((point: any) => {
                const soc = observedSoc(point);
                return (
                <div key={`${point.driver_id}-${point.vehicle_id}`} className="flex items-center justify-between gap-4 rounded-lg border border-bg-border bg-bg-primary/40 p-3">
                  <div>
                    <p className="text-sm font-semibold text-text-primary">{point.driver_code}</p>
                    <p className="text-xs text-text-dim font-mono">
                      {Number(point.lat).toFixed(4)}, {Number(point.lng).toFixed(4)}
                    </p>
                  </div>
                  <div className="text-right">
                    <p className="text-sm font-mono text-text-primary">{soc ? `${soc.value.toFixed(1)}% reported SOC` : 'SOC unavailable'}</p>
                    <p className="text-[10px] text-text-dim">{soc ? `Point recorded ${new Date(soc.recordedAt).toLocaleString()}` : 'SOC timestamp unavailable'}</p>
                    <p className="text-[10px] uppercase tracking-wider text-text-dim">Recorded heuristic: {point.risk_level || "unknown"}</p>
                  </div>
                </div>
              ); })}
              {!visibleVehicles.length && <p className="text-sm text-text-dim">No live vehicle GPS points available.</p>}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Charging Context</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {mapData?.fleet_period?<FleetChargingStations data={stationSnapshot?.data||null} loading={stationSnapshot?.loading??Boolean(periodStart)} error={stationSnapshot?.error} radius={stationRadius} onRadius={setStationRadius}/>:<>
              <p className="text-xs text-text-dim">
                Chargers are ranked from the current visible driver or fleet positions. The list refreshes as live GPS changes.
              </p>
              {(mapData?.charger_points || []).map((charger: any) => (
                <div key={`${charger.name}-${charger.lat}-${charger.lng}`} className="rounded-lg border border-bg-border bg-bg-primary/40 p-3">
                  <p className="text-sm font-semibold text-text-primary">{charger.name}</p>
                  <p className="text-xs text-text-dim">
                    {Number(charger.distance_m || 0).toLocaleString()}m - {charger.source || "live"}
                  </p>
                </div>
              ))}
              {!mapData?.charger_points?.length && <p className="text-sm text-text-dim">No charger context yet.</p>}</>}

            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Sync Status</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="rounded-lg border border-bg-border bg-bg-primary/40 p-3">
                <p className="text-xs font-bold uppercase tracking-wider text-text-dim mb-1">Connection</p>
                <p className={`text-sm font-semibold ${wsConnected ? "text-accent-green" : "text-accent-amber"}`}>
                  {wsConnected ? "Connected" : "Reconnecting"}
                </p>
              </div>
              <div className="rounded-lg border border-bg-border bg-bg-primary/40 p-3">
                <p className="text-xs font-bold uppercase tracking-wider text-text-dim mb-1">Last refresh</p>
                <p className="text-sm text-text-primary">{lastSync ? lastSync.toLocaleTimeString() : "Waiting"}</p>
              </div>
              <div className="rounded-lg border border-bg-border bg-bg-primary/40 p-3">
                <p className="text-xs font-bold uppercase tracking-wider text-text-dim mb-1">Map updated</p>
                <p className="text-sm text-text-primary">
                  {mapData?.generated_at ? new Date(mapData.generated_at).toLocaleString() : "Waiting for vehicle data"}
                </p>
              </div>
              <div className="rounded-lg border border-bg-border bg-bg-primary/40 p-3">
                <p className="text-xs font-bold uppercase tracking-wider text-text-dim mb-1">Map provider</p>
                <p className="text-sm text-text-primary">OpenStreetMap</p>
              </div>
              <div className="rounded-lg border border-bg-border bg-bg-primary/40 p-3">
                <p className="text-xs font-bold uppercase tracking-wider text-text-dim mb-1">Browser location</p>
                <p className="text-sm text-text-primary">
                  {browserLocation
                    ? `${browserLocation.lat.toFixed(5)}, ${browserLocation.lng.toFixed(5)}`
                    : locationStatus === "blocked"
                      ? "Permission blocked"
                      : "Tap Use my location"}
                </p>
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    </RoleGuard>
  );
}
