import { useState } from "react";
import { ExternalLink, MapPin, MapPinOff } from "lucide-react";
import type { DayDetail } from "./DailyEarnings";

export type TripPoint = {
  name?: string;
  latitude?: number | null;
  longitude?: number | null;
  geographic_meaning?: string;
  evidence_status?: string;
};

type Trip = DayDetail["trips"][number];
type View = "Route" | "Start" | "End";

function coordinate(lat: unknown, lng: unknown) {
  if (typeof lat !== "number" || typeof lng !== "number" ||
      !Number.isFinite(lat) || !Number.isFinite(lng) ||
      Math.abs(lat) > 90 || Math.abs(lng) > 180 || (lat === 0 && lng === 0)) return null;
  return `${lat},${lng}`;
}

export function mapOptions(trip: Trip) {
  const fixes = (trip.recorded_path ?? [])
    .map(p => coordinate(p.lat, p.lng)).filter((p): p is string => p !== null);
  const from = coordinate(trip.origin?.latitude, trip.origin?.longitude);
  const to = coordinate(trip.destination?.latitude, trip.destination?.longitude);
  // Only declared examples already linked to Maps can request directions automatically.
  const demo = Boolean(from && to && /^(DEMO|EST)-/.test(trip.reference) &&
    trip.maps_url?.startsWith("https://www.google.com/maps/dir/") &&
    !trip.origin?.geographic_meaning && !trip.destination?.geographic_meaning &&
    !trip.origin?.evidence_status && !trip.destination?.evidence_status && !fixes.length);
  const start = fixes[0] ?? from;
  const end = fixes.length ? fixes[fixes.length - 1] : to;
  const views: View[] = [];
  if (demo && start !== end) views.push("Route");
  if (start) views.push("Start");
  if (end && start !== end) views.push("End");
  return { start, end, demo, views, sampled: fixes.length > 0 };
}

export function TripMap({ trip, number }: { trip: Trip; number: number }) {
  const { start, end, demo, views, sampled } = mapOptions(trip);
  const [view, setView] = useState<View>(views[0] ?? "Start");
  const [allowed, setAllowed] = useState(demo);
  const [loaded, setLoaded] = useState(false);
  if (!views.length) return (
    <div className="trip-map-empty">
      <MapPinOff aria-hidden size={24} />
      <strong>Location unavailable</strong>
      <span>No usable coordinates for this trip.</span>
    </div>
  );

  const point = view === "End" ? end : start;
  const directions = view === "Route";
  const maps = "https://www.google.com/maps";
  const params = directions
    ? new URLSearchParams({ saddr: start!, daddr: end!, output: "embed" })
    : new URLSearchParams({ q: point!, z: "14", output: "embed" });
  const external = directions
    ? maps + "/dir/?" + new URLSearchParams({ api: "1", origin: start!, destination: end! })
    : maps + "/search/?" + new URLSearchParams({ api: "1", query: point! });
  const label = demo ? "Example locations · Google suggests the route."
    : sampled ? "Sampled positions · Trip boundaries and geography are unverified."
    : "Estimated area · Actual trip locations are unverified.";

  return (
    <section className="trip-map" aria-label={`Map for trip ${number}`}>
      <div className="trip-map-head">
        <strong><MapPin size={16} aria-hidden /> Google Maps</strong>
        {views.length > 1 && (
          <div className="trip-map-switch" role="group" aria-label="Map view">
            {views.map(option => (
              <button key={option} type="button" aria-pressed={option === view}
                onClick={() => { if (view !== option) { setLoaded(false); setView(option); } }}>
                {sampled ? (option === "Start" ? "First fix" : "Last fix") : option}
              </button>
            ))}
          </div>
        )}
      </div>
      <div className="trip-map-frame">
        {allowed ? <>
          {!loaded && <span role="status">Loading Google Maps…</span>}
          <iframe key={view} title={`Trip ${number} · ${view} on Google Maps`}
            src={maps + "?" + params} referrerPolicy="no-referrer"
            allowFullScreen onLoad={() => setLoaded(true)} />
        </> : (
          <div className="trip-map-empty">
            <MapPin size={24} aria-hidden />
            <strong>{sampled ? "Sampled GPS position" : "Estimated location"}</strong>
            <span>Opening the map shares this coordinate with Google.</span>
            <button type="button" className="f-button" onClick={() => setAllowed(true)}>Show on Google Maps</button>
          </div>
        )}
      </div>
      <div className="trip-map-foot">
        <span>{label}</span>
        {allowed && <a href={external} target="_blank" rel="noopener noreferrer">
          Open map <ExternalLink size={13} aria-hidden />
        </a>}
      </div>
    </section>
  );
}
