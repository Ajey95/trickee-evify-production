"use client";

import {MapTileNotice} from '@/components/map/MapTileNotice';
import {mountStreetTiles,type TileStatus} from '@/lib/map-tiles';
import {activeFleetWorkspace} from '@/fleet-release/lib/fleet-workspace-session';
import React from "react";
import { LocateFixed, Navigation } from "lucide-react";
import {presetPage} from '@/fleet-release/lib/preset-page.mjs';

export type PickedPoint = {
  lat: number;
  lng: number;
  label: string;
};

type MapPickerProps = {
  origin: PickedPoint;
  destination: PickedPoint;
  onOriginChange: (point: PickedPoint) => void;
  onDestinationChange: (point: PickedPoint) => void;
  vehicleId?: string;
  presets?: PickedPoint[];
  roadRoutes?: {route_id:string;geometry:{type:string;coordinates:number[][]}}[];
  selectedRouteId?:string;
  actionLabel?:string;
  compact?:boolean;
};

export const mapPresets = [
  { label: "Ring Road Depot", lat: 21.1702, lng: 72.8311 },
  { label: "Varachha Pickup", lat: 21.2131, lng: 72.8708 },
  { label: "Katargam", lat: 21.2244, lng: 72.8313 },
  { label: "Adajan", lat: 21.1959, lng: 72.7925 },
  { label: "Hotel Kohinoor", lat: 21.1862, lng: 72.8316 },
  { label: "Surat Railway Station", lat: 21.2045, lng: 72.8402 },
  { label: "Udhna", lat: 21.1700, lng: 72.8526 },
  { label: "Vesu", lat: 21.1419, lng: 72.7709 },
  { label: "Piplod", lat: 21.1598, lng: 72.7779 },
  { label: "Dumas Road", lat: 21.1266, lng: 72.7411 },
  { label: "Sarthana", lat: 21.2307, lng: 72.9021 },
  { label: "Ghod Dod Road", lat: 21.1747, lng: 72.8052 },
  { label: "Textile Market", lat: 21.1933, lng: 72.8336 },
  { label: "Pal", lat: 21.1806, lng: 72.7669 },
];

const pointKey=(p:PickedPoint)=>`${p.lat},${p.lng}`;
const validPoint=(p:PickedPoint)=>Number.isFinite(p.lat)&&Number.isFinite(p.lng)&&Math.abs(p.lat)<=90&&Math.abs(p.lng)<=180;

type LeafletModule = typeof import("leaflet");

declare global {
  interface Window {
    L?: LeafletModule;
  }
}

function normalizeLeaflet(module: LeafletModule | { default?: LeafletModule }) {
  return ("default" in module && module.default ? module.default : module) as typeof import("leaflet");
}

function ensureStylesheet(id: string, href: string) {
  if (document.getElementById(id)) return;
  const link = document.createElement("link");
  link.id = id;
  link.rel = "stylesheet";
  link.href = href;
  document.head.appendChild(link);
}

function loadScript(id: string, src: string) {
  return new Promise<void>((resolve, reject) => {
    const existing = document.getElementById(id) as HTMLScriptElement | null;
    if (existing) {
      if (window.L) resolve();
      else existing.addEventListener("load", () => resolve(), { once: true });
      return;
    }
    const script = document.createElement("script");
    script.id = id;
    script.src = src;
    script.async = true;
    script.onload = () => resolve();
    script.onerror = () => reject(new Error(`Failed to load ${src}`));
    document.body.appendChild(script);
  });
}

async function loadLeaflet() {
  try {
    return normalizeLeaflet(await import("leaflet"));
  } catch {
    ensureStylesheet("leaflet-cdn-css", "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css");
    await loadScript("leaflet-cdn-js", "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js");
    if (!window.L) throw new Error("Leaflet CDN loaded without window.L");
    return window.L;
  }
}

function osmEmbedUrl(origin: PickedPoint, destination: PickedPoint) {
  const minLat = Math.min(origin.lat, destination.lat) - 0.025;
  const maxLat = Math.max(origin.lat, destination.lat) + 0.025;
  const minLng = Math.min(origin.lng, destination.lng) - 0.025;
  const maxLng = Math.max(origin.lng, destination.lng) + 0.025;
  const bbox = [minLng, minLat, maxLng, maxLat].map((value) => value.toFixed(5)).join("%2C");
  return `https://www.openstreetmap.org/export/embed.html?bbox=${bbox}&layer=mapnik`;
}

function scheduleInvalidate(map: { invalidateSize: () => void }) {
  let cancelled=false;
  const frames:number[]=[];
  const timers = [0, 250, 700].map((delay) =>
    window.setTimeout(() => {
      if(!cancelled)frames.push(window.requestAnimationFrame(() => {if(!cancelled)map.invalidateSize();}));
    }, delay)
  );
  return () => {cancelled=true;timers.forEach((timer) => window.clearTimeout(timer));frames.forEach(frame=>window.cancelAnimationFrame(frame));};
}

export function MapPicker({ origin, destination, onOriginChange, onDestinationChange,vehicleId,presets:providedPresets,roadRoutes,selectedRouteId,actionLabel='Score',compact=false }: MapPickerProps) {
  const allPresets = providedPresets ?? activeFleetWorkspace()?.places ?? mapPresets;
  const presets=React.useMemo(()=>allPresets.filter(p=>validPoint(p)&&(!vehicleId||!('vehicle_id' in p)||p.vehicle_id===vehicleId)),[allPresets,vehicleId]);
  const [search,setSearch]=React.useState('');
  const [presetIndex,setPresetIndex]=React.useState(0);
  const shown=React.useMemo(()=>presetPage(presets,search,presetIndex),[presets,search,presetIndex]);
  const initialCenter = React.useRef<[number,number]>([origin.lat,origin.lng]);
  const mapRef = React.useRef<HTMLDivElement | null>(null);
  const leafletRef = React.useRef<typeof import("leaflet") | null>(null);
  const mapObjRef = React.useRef<any>(null);
  const [tiles,setTiles]=React.useState<TileStatus>('loading');
  const basemap=React.useRef<ReturnType<typeof mountStreetTiles>|null>(null);
  const originMarkerRef = React.useRef<any>(null);
  const destMarkerRef = React.useRef<any>(null);
  const roadsRef=React.useRef<import('leaflet').LayerGroup|null>(null);
  const connectorRef=React.useRef<import('leaflet').Polyline|null>(null);
  const [target, setTarget] = React.useState<"origin" | "destination">("origin");
  const [mode, setMode] = React.useState<"loading" | "map" | "fallback">("loading");
  const [mapIssue,setMapIssue]=React.useState('');
  const selection=React.useRef({target,onOriginChange,onDestinationChange});
  selection.current={target,onOriginChange,onDestinationChange};

  React.useEffect(() => {
    if (!mapRef.current) return;
    let cancelled = false;
    let cancelInvalidate=()=>{};
    loadLeaflet()
      .then((L) => {
        if (cancelled || !mapRef.current || mapObjRef.current) return;
        leafletRef.current = L;
        const map = L.map(mapRef.current).setView(initialCenter.current, 12);

        map.on("click", (event: any) => {
          const point = {
            lat: Number(event.latlng.lat.toFixed(6)),
            lng: Number(event.latlng.lng.toFixed(6)),
            label: selection.current.target === "origin" ? "Picked origin" : "Picked destination",
          };
          if (selection.current.target === "origin") selection.current.onOriginChange(point);
          else selection.current.onDestinationChange(point);
        });
        mapObjRef.current = map;
        setMode("map");
        cancelInvalidate=scheduleInvalidate(map);
      })
      .catch(() => {if(!cancelled){setMode("fallback");setMapIssue('Interactive map could not load. Choose a saved location or enter coordinates.');}});

    return () => {
      cancelled = true;
      cancelInvalidate();
      basemap.current?.dispose();
      basemap.current=null;
      if (mapObjRef.current) mapObjRef.current.remove();
      mapObjRef.current = null;
      leafletRef.current = null;
      originMarkerRef.current = null;
      destMarkerRef.current = null;
      connectorRef.current=null;
    };
  }, []);

  React.useEffect(() => {
    const L = leafletRef.current;
    const map = mapObjRef.current;
    if (!L || !map) return;
    if(!validPoint(origin)||!validPoint(destination))return;
    const cancelInvalidate = scheduleInvalidate(map);

    const originLatLng: [number, number] = [origin.lat, origin.lng];
    const destLatLng: [number, number] = [destination.lat, destination.lng];

    if (!originMarkerRef.current) {
      originMarkerRef.current = L.circleMarker(originLatLng, {radius:11,color:'#fff',weight:2,fillColor:'#0d9488',fillOpacity:1}).addTo(map).bindTooltip("Origin",{permanent:true,direction:'left'});
    } else {
      originMarkerRef.current.setLatLng(originLatLng);
    }
    if (!destMarkerRef.current) {
      destMarkerRef.current = L.circleMarker(destLatLng, {radius:7,color:'#fff',weight:2,fillColor:'#e11d48',fillOpacity:1}).addTo(map).bindTooltip("Destination",{permanent:true,direction:'right'});
    } else {
      destMarkerRef.current.setLatLng(destLatLng);
    }

    roadsRef.current?.remove();roadsRef.current=roadRoutes?.length?L.layerGroup().addTo(map):null;
    const roadPoints:import('leaflet').LatLngTuple[]=[];
    for(const route of roadRoutes||[]){const coords=route.geometry?.coordinates||[];if(route.geometry?.type!=='LineString'||coords.length<2)continue;const points=coords.map(p=>[p[1],p[0]] as import('leaflet').LatLngTuple);L.polyline(points,{color:route.route_id===selectedRouteId?'#14b8a6':'#94a3b8',weight:route.route_id===selectedRouteId?6:3,opacity:.9}).addTo(roadsRef.current!);roadPoints.push(...points);}
    if(roadPoints.length){connectorRef.current?.remove();connectorRef.current=null;}
    else if(connectorRef.current)connectorRef.current.setLatLngs([originLatLng,destLatLng]);
    else connectorRef.current=L.polyline([originLatLng,destLatLng],{color:'#0d9488',weight:3,dashArray:'7 7',opacity:.8}).addTo(map);
    map.fitBounds(L.latLngBounds(roadPoints.length?roadPoints:[originLatLng, destLatLng]), { padding: [60, 60], maxZoom: 16,animate:false });

    if (!basemap.current) basemap.current=mountStreetTiles(L,map,setTiles);
    return cancelInvalidate;
  }, [origin, destination,mode,roadRoutes,selectedRouteId]);

  const choosePreset = (preset: PickedPoint) => {
    if (target === "origin") onOriginChange(preset);
    else onDestinationChange(preset);
  };
  const selectedPoint=target==='origin'?origin:destination;
  const selectedKey=pointKey(selectedPoint);

  return (
    <div className="space-y-4">
      {mode === "map" && <MapTileNotice status={tiles} onRetry={()=>basemap.current?.retry()}>Route points remain visible. Use saved locations or coordinates if you cannot identify a street.</MapTileNotice>}
      <p role="status" className="text-xs text-text-dim">{roadRoutes?.length?`${roadRoutes.length} road routes plotted; highlighted route is selected. © OpenStreetMap contributors · OSRM.`:`Endpoint markers only. The dashed connector is not a road route; use ${actionLabel} to obtain road geometry.`}</p>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex rounded-lg border border-bg-border bg-bg-primary p-1">
          {(["origin", "destination"] as const).map((key) => (
            <button
              key={key}
              type="button"
              aria-pressed={target===key}
              onClick={() => setTarget(key)}
              className={`h-8 px-3 rounded-md text-xs font-bold uppercase tracking-wider transition-colors ${
                target === key ? "bg-accent-teal text-bg-primary" : "text-text-dim"
              }`}
            >
              {key}
            </button>
          ))}
        </div>
        <div className="text-xs text-text-dim">
          {mode === "map" ? `Click the map to set ${target}` : "Choose a saved location or enter coordinates"}
        </div>
      </div>

      <div className={compact?'grid grid-cols-1 gap-4':'grid grid-cols-1 lg:grid-cols-[1.2fr_0.8fr] gap-4'}>
        <div className="relative min-h-[340px] overflow-hidden rounded-lg border border-bg-border bg-[#101722]">
          <div ref={mapRef} aria-label="Selected origin and destination map" className={`street-map-surface isolate absolute inset-0 z-0 ${mode === "map" ? "" : "opacity-0"}`} />
          {mode !== "map" && (
            <div className="absolute inset-0">
              {mode === "fallback" && <iframe
                title="OpenStreetMap picker"
                src={osmEmbedUrl(origin, destination)}
                className="absolute inset-0 h-full w-full border-0 opacity-80 grayscale invert"
                loading="lazy"
                referrerPolicy="no-referrer-when-downgrade"
              />}
              <div className="absolute inset-x-4 bottom-4 rounded-lg border border-bg-border bg-bg-card/90 p-3 text-xs text-text-dim">
                {mapIssue||'Interactive map is loading. The saved-location and coordinate controls remain usable.'}
              </div>
            </div>
          )}
        </div>

        <div className="space-y-3">
          {[origin, destination].map((point, index) => (
            <div key={index === 0 ? "origin" : "destination"} className="rounded-lg border border-bg-border bg-bg-primary/40 p-3">
              <div className="flex items-center gap-2 mb-2">
                {index === 0 ? <LocateFixed className="w-4 h-4 text-accent-teal" /> : <Navigation className="w-4 h-4 text-accent-green" />}
                <p className="text-xs font-bold uppercase tracking-wider text-text-dim">{index === 0 ? "Origin" : "Destination"}</p>
              </div>
              <p className="text-sm font-semibold text-text-primary">{point.label}</p>
              <p className="text-xs text-text-dim font-mono">{point.lat.toFixed(5)}, {point.lng.toFixed(5)}</p>
            </div>
          ))}

          <div className="grid grid-cols-1 gap-2">
            <label className="text-xs text-text-dim">Search saved locations
              <input type="search" value={search} onChange={e=>{setSearch(e.target.value);setPresetIndex(0);}} className="mt-1 w-full rounded border border-bg-border bg-bg-card p-2" placeholder="Name or coordinates"/>
            </label>
            <label className="text-xs text-text-dim">Saved {target} location
              <select aria-label={`Saved ${target} location`} value={selectedKey} onChange={e=>{const point=shown.rows.find((p:PickedPoint)=>pointKey(p)===e.target.value);if(point)choosePreset(point);}} className="mt-1 w-full min-w-0 rounded border border-bg-border bg-bg-card p-2 text-text-primary">
                {!shown.rows.some((p:PickedPoint)=>pointKey(p)===selectedKey)&&<option value={selectedKey}>{selectedPoint.label} · {selectedPoint.lat.toFixed(6)}, {selectedPoint.lng.toFixed(6)} · current</option>}
                {shown.rows.map((p:PickedPoint)=><option key={pointKey(p)} value={pointKey(p)}>{p.label} · {p.lat.toFixed(6)}, {p.lng.toFixed(6)}</option>)}
              </select>
            </label>
            <p className="text-xs text-text-dim" role="status">{shown.total} matching locations{vehicleId?' for this vehicle':''} · {shown.total?`${shown.page*24+1}–${Math.min(shown.total,(shown.page+1)*24)}`:'0'} shown. Search covers every saved point.</p>
            {shown.pages>1&&<div className="flex gap-2">
              <button type="button" className="rounded border border-bg-border px-3 py-2 text-xs" disabled={shown.page===0} onClick={()=>setPresetIndex(shown.page-1)}>Previous results</button>
              <button type="button" className="rounded border border-bg-border px-3 py-2 text-xs" disabled={shown.page+1>=shown.pages} onClick={()=>setPresetIndex(shown.page+1)}>Next results</button>
            </div>}
            <details><summary className="cursor-pointer text-xs text-text-dim">Enter coordinates</summary>
              <form key={`${target}:${selectedKey}`} className="mt-2 grid grid-cols-2 gap-2" onSubmit={e=>{e.preventDefault();if(!e.currentTarget.checkValidity())return;const values=new FormData(e.currentTarget);const point={lat:Number(values.get('latitude')),lng:Number(values.get('longitude')),label:`Entered ${target}`};if(validPoint(point))choosePreset(point);}}>
                <label className="text-xs">Latitude<input className="mt-1 w-full rounded border border-bg-border bg-bg-card p-2" name="latitude" type="number" required min={-90} max={90} step="any" defaultValue={selectedPoint.lat}/></label>
                <label className="text-xs">Longitude<input className="mt-1 w-full rounded border border-bg-border bg-bg-card p-2" name="longitude" type="number" required min={-180} max={180} step="any" defaultValue={selectedPoint.lng}/></label>
                <button className="col-span-2 rounded border border-bg-border p-2 text-xs" type="submit">Apply coordinates</button>
              </form>
            </details>
          </div>
        </div>
      </div>
      <p className="text-xs text-text-dim">Teal: origin · Red: destination. The dashed line connects selected endpoints; it is not a road route or a recorded trip path. Saved coordinates retain their source uncertainty.</p>
    </div>
  );
}
