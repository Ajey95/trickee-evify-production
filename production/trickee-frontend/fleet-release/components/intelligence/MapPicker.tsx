"use client";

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

function isPicked(a: PickedPoint, b: PickedPoint) {
  return Math.abs(a.lat - b.lat) < 0.0001 && Math.abs(a.lng - b.lng) < 0.0001;
}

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

export function MapPicker({ origin, destination, onOriginChange, onDestinationChange }: MapPickerProps) {
  const presets = activeFleetWorkspace()?.places || mapPresets;
  const [search,setSearch]=React.useState('');
  const [presetIndex,setPresetIndex]=React.useState(0);
  const shown=React.useMemo(()=>presetPage(presets,search,presetIndex),[presets,search,presetIndex]);
  const initialCenter = React.useRef<[number,number]>([origin.lat,origin.lng]);
  const mapRef = React.useRef<HTMLDivElement | null>(null);
  const leafletRef = React.useRef<typeof import("leaflet") | null>(null);
  const mapObjRef = React.useRef<any>(null);
  const originMarkerRef = React.useRef<any>(null);
  const destMarkerRef = React.useRef<any>(null);
  const [target, setTarget] = React.useState<"origin" | "destination">("origin");
  const [mode, setMode] = React.useState<"map" | "fallback">("fallback");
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
        setMode("map");
        const map = L.map(mapRef.current).setView(initialCenter.current, 12);
        L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
          attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
          maxZoom: 19,
        }).addTo(map);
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
        cancelInvalidate=scheduleInvalidate(map);
      })
      .catch(() => {if(!cancelled)setMode("fallback");});

    return () => {
      cancelled = true;
      cancelInvalidate();
      if (mapObjRef.current) mapObjRef.current.remove();
      mapObjRef.current = null;
      leafletRef.current = null;
      originMarkerRef.current = null;
      destMarkerRef.current = null;
    };
  }, []);

  React.useEffect(() => {
    const L = leafletRef.current;
    const map = mapObjRef.current;
    if (!L || !map) return;
    const cancelInvalidate = scheduleInvalidate(map);

    const originLatLng: [number, number] = [origin.lat, origin.lng];
    const destLatLng: [number, number] = [destination.lat, destination.lng];

    if (!originMarkerRef.current) {
      originMarkerRef.current = L.marker(originLatLng, { title: "Origin" }).addTo(map).bindTooltip("Origin");
    } else {
      originMarkerRef.current.setLatLng(originLatLng);
    }
    if (!destMarkerRef.current) {
      destMarkerRef.current = L.marker(destLatLng, { title: "Destination" }).addTo(map).bindTooltip("Destination");
    } else {
      destMarkerRef.current.setLatLng(destLatLng);
    }

    map.fitBounds(L.latLngBounds([originLatLng, destLatLng]), { padding: [42, 42], maxZoom: 14 });

    return cancelInvalidate;
  }, [origin, destination,mode]);

  const choosePreset = (preset: PickedPoint) => {
    if (target === "origin") onOriginChange(preset);
    else onDestinationChange(preset);
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex rounded-lg border border-bg-border bg-bg-primary p-1">
          {(["origin", "destination"] as const).map((key) => (
            <button
              key={key}
              type="button"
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
          {mode === "map" ? "Click map to set the active point" : "Use presets or lat/lng fields"}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-[1.2fr_0.8fr] gap-4">
        <div className="relative min-h-[340px] overflow-hidden rounded-lg border border-bg-border bg-[#101722]">
          <div ref={mapRef} className={`absolute inset-0 ${mode === "map" ? "" : "opacity-0"}`} />
          {mode !== "map" && (
            <div className="absolute inset-0">
              <iframe
                title="OpenStreetMap picker"
                src={osmEmbedUrl(origin, destination)}
                className="absolute inset-0 h-full w-full border-0 opacity-80 grayscale invert"
                loading="lazy"
                referrerPolicy="no-referrer-when-downgrade"
              />
              <div className="absolute inset-x-4 bottom-4 rounded-lg border border-bg-border bg-bg-card/90 p-3 text-xs text-text-dim">
                Select origin/destination from presets. Interactive map controls load when Leaflet is available.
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
            <p className="text-xs text-text-dim" role="status">{shown.total} locations · page {shown.page+1} of {Math.max(1,shown.pages)}</p>
            {shown.rows.map((preset:PickedPoint) => (
              <button
                key={`${preset.lat},${preset.lng}`}
                type="button"
                onClick={() => choosePreset(preset)}
                className={`text-left rounded-lg border px-3 py-2 text-xs transition-colors ${
                  isPicked(origin, preset) || isPicked(destination, preset)
                    ? "border-accent-teal/40 bg-accent-teal/10 text-accent-teal"
                    : "border-bg-border bg-bg-card text-text-dim hover:text-text-primary"
                }`}
              >
                {preset.label}
                <span className="block text-[10px]">{preset.lat.toFixed(5)}, {preset.lng.toFixed(5)}</span>
              </button>
            ))}
            <div className="flex gap-2">
              <button type="button" className="rounded border border-bg-border px-3 py-2 text-xs" disabled={shown.page===0} onClick={()=>setPresetIndex(shown.page-1)}>Previous locations</button>
              <button type="button" className="rounded border border-bg-border px-3 py-2 text-xs" disabled={shown.page+1>=shown.pages} onClick={()=>setPresetIndex(shown.page+1)}>Next locations</button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
