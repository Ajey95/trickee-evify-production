"use client";

import {useEffect, useRef, useState} from 'react';
import {MapTileNotice} from '@/components/map/MapTileNotice';
import {TILE_WAIT_MS,type TileStatus} from '@/lib/map-tiles';
import {freshStatus, stationStatus, type Connector} from '@/fleet-release/lib/google-charger-status';

type Point = {lat: number; lng: number};
type Charger = {
  id: string;
  displayName?: string;
  formattedAddress?: string;
  businessStatus?: string;
  location?: {toJSON(): Point};
  evChargeOptions?: {connectorAggregations?: Connector[]};
  attributions?: {provider?: string; providerURI?: string}[];
};
type GoogleMap = {addListener(event: 'tilesloaded',handler: () => void): {remove():void}; getCenter(): {toJSON(): Point} | undefined; setCenter(point: Point): void; setZoom(zoom: number): void};
type MapMarker = {setMap(map: GoogleMap | null): void; addListener(event: string, handler: () => void): void};
type Maps = {
  importLibrary(name: 'maps'): Promise<{Map: new (node: HTMLElement, options: object) => GoogleMap}>;
  importLibrary(name: 'marker'): Promise<{Marker: new (options: object) => MapMarker}>;
  importLibrary(name: 'places'): Promise<{Place: {searchNearby(options: object): Promise<{places: Charger[]}>}}>;
};
type MapsWindow = Window & {google?: {maps: Maps}; trickeeChargerMapReady?: () => void; gm_authFailure?: () => void};
const apiKey = process.env.NEXT_PUBLIC_FLEET_GOOGLE_MAPS_KEY;
const areas = {
  Surat: {lat: 21.1702, lng: 72.8311},
  Kochi: {lat: 9.9312, lng: 76.2673},
};
const statusColors: Record<string, string> = {
  'Site closed': '#dc2626',
  'Not open yet': '#64748b',
  'Connectors available': '#16a34a',
  'All connectors out of service': '#dc2626',
  'No free connectors': '#ca8a04',
  'Availability unknown': '#64748b',
};
let loader: Promise<Maps> | undefined;

function loadMaps() {
  const browser = window as MapsWindow;
  if (browser.google?.maps?.importLibrary) return Promise.resolve(browser.google.maps);
  if (!loader) loader = new Promise<Maps>((resolve, reject) => {
    const script = document.createElement('script');
    const timeout = window.setTimeout(fail, 15000);
    function fail() {
      window.clearTimeout(timeout);
      script.remove();
      delete browser.trickeeChargerMapReady;
      reject(new Error('Google Maps could not load'));
    }
    browser.trickeeChargerMapReady = () => {
      window.clearTimeout(timeout);
      delete browser.trickeeChargerMapReady;
      if (browser.google?.maps) resolve(browser.google.maps);
      else fail();
    };
    script.async = true;
    script.onerror = fail;
    script.src = 'https://maps.googleapis.com/maps/api/js?' + new URLSearchParams({
      key: apiKey || '', loading: 'async', callback: 'trickeeChargerMapReady', v: 'quarterly', region: 'IN',
    });
    document.head.append(script);
  }).catch(error => {loader = undefined; throw error;});
  return loader;
}

function straightLineKm(from: Point, to: Point) {
  const rad = Math.PI / 180;
  const a = Math.sin((to.lat - from.lat) * rad / 2) ** 2
    + Math.cos(from.lat * rad) * Math.cos(to.lat * rad) * Math.sin((to.lng - from.lng) * rad / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(Math.min(1, a)));
}

export function GoogleChargerMap({currentLocation,onFleetMap}: {currentLocation: Point | null; onFleetMap?: () => void}) {
  const node = useRef<HTMLDivElement>(null);
  const map = useRef<GoogleMap | null>(null);
  const places = useRef<{Place: {searchNearby(options: object): Promise<{places: Charger[]}>}} | null>(null);
  const markerClass = useRef<(new (options: object) => MapMarker) | null>(null);
  const searchCenter=useRef(areas.Surat);
  const resultsList = useRef<HTMLDivElement>(null);
  const activeSearch = useRef(0);
  const [ready, setReady] = useState(false);
  const [mapReady,setMapReady]=useState(false);
  const [markerReady,setMarkerReady]=useState(false);
  const [tiles,setTiles]=useState<TileStatus>('loading');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [radius, setRadius] = useState(10000);
  const [result, setResult] = useState<{center: Point; stations: Charger[]} | null>(null);
  const [selected, setSelected] = useState('');
  const [now, setNow] = useState(Date.now);

  useEffect(() => {
    if (!apiKey) return;
    let stopped = false;
    let authRejected = false;
    let tileListener: {remove():void}|undefined;
    const tileTimer=window.setTimeout(()=>setTiles('slow'),TILE_WAIT_MS);
    function retireSearch() {
      activeSearch.current++;
    }
    function mapUnavailable() {
      window.clearTimeout(tileTimer);
      if (!stopped) setTiles('unavailable');
    }
    const browser = window as MapsWindow;
    const previousAuthFailure = browser.gm_authFailure;
    const authFailed = () => {
      authRejected = true;
      if (!stopped) {
        mapUnavailable();
        retireSearch();
        setBusy(false);
        setReady(false);
        places.current = null;
        setError('Google Maps authorization failed. Switch to the fleet map for published charger listings.');
      }
      previousAuthFailure?.();
    };
    browser.gm_authFailure = authFailed;
    void loadMaps().then(maps => {
      void maps.importLibrary('places').then(placeLibrary => {
        if (stopped || authRejected) return;
        places.current = placeLibrary;
        setReady(true);
      }).catch(() => {
        if (!stopped) setError('Google charger search could not load. Published listings are available on the fleet map.');
      });
      void maps.importLibrary('maps').then(mapLibrary => {
        if (stopped || authRejected || !node.current) return;
        const instance = new mapLibrary.Map(node.current, {
          center: searchCenter.current, zoom: 12, mapTypeControl: false, streetViewControl: false,
        });
        map.current = instance;
        setMapReady(true);
        tileListener = instance.addListener('tilesloaded', () => {
          window.clearTimeout(tileTimer);
          if (!stopped && !authRejected) setTiles('ready');
        });
      }).catch(mapUnavailable);
      void maps.importLibrary('marker').then(markerLibrary => {
        if (stopped || authRejected) return;
        markerClass.current = markerLibrary.Marker;
        setMarkerReady(true);
      }).catch(() => {});
    }).catch(() => {
      mapUnavailable();
      if (!stopped) setError('Google Maps could not load. Reopen this view to retry.');
    });
    const clock = window.setInterval(() => setNow(Date.now()), 60000);
    return () => {
      stopped = true;
      retireSearch();
      window.clearInterval(clock);
      window.clearTimeout(tileTimer);
      tileListener?.remove();
      if (browser.gm_authFailure === authFailed) browser.gm_authFailure = previousAuthFailure;
      map.current = null;
    };
  }, []);

  useEffect(() => {
    if (!mapReady || !markerReady || !result || !markerClass.current) return;
    const leaves = result.stations.flatMap(station => {
      const position = station.location?.toJSON();
      if (!position || !markerClass.current) return [];
      const status = stationStatus(station.businessStatus, station.evChargeOptions?.connectorAggregations || [], now);
      const marker = new markerClass.current({
        map: map.current, position, title: (station.displayName || 'Charger') + ' · ' + status,
        icon: {path: 0, scale: 9, fillColor: statusColors[status], fillOpacity: 1, strokeColor: '#fff', strokeWeight: 2},
      });
      marker.addListener('click', () => {
        setSelected(station.id);
        resultsList.current?.scrollIntoView({block: 'nearest'});
      });
      return [marker];
    });
    return () => leaves.forEach(marker => marker.setMap(null));
  }, [now, mapReady, markerReady, result]);

  async function search() {
    const center = map.current?.getCenter()?.toJSON() ?? searchCenter.current;
    if (!places.current || busy) return;
    const request = ++activeSearch.current;
    setBusy(true); setError(''); setResult(null); setSelected('');
    try {
      const {places: stations} = await places.current.Place.searchNearby({
        fields: ['id','displayName','formattedAddress','location','businessStatus','evChargeOptions','attributions'],
        locationRestriction: {center, radius},
        includedPrimaryTypes: ['electric_vehicle_charging_station'],
        maxResultCount: 20,
        rankPreference: 'DISTANCE',
      });
      if (request === activeSearch.current) {
        setResult({center, stations});
        setNow(Date.now());
      }
    } catch {
      if (request === activeSearch.current) setError('Google charger search failed. Try again or use the fleet map for published listings.');
    } finally {
      if (request === activeSearch.current) setBusy(false);
    }
  }

  function focusArea(point: Point) {
    searchCenter.current=point;
    map.current?.setCenter(point);
    map.current?.setZoom(12);
  }

  if (!apiKey) return <p className="p-4 text-sm">Google charger search is unavailable for this deployment.</p>;
  return <section aria-label="Google charger status" className="space-y-3">
    <div className="flex flex-wrap items-center gap-2">
      {Object.entries(areas).map(([name, point])=><button key={name} type="button" className="rounded border border-bg-border px-3 py-2 text-sm" disabled={!ready&&!mapReady} onClick={()=>focusArea(point)}>{name}</button>)}
      {currentLocation&&<button type="button" className="rounded border border-bg-border px-3 py-2 text-sm" disabled={!ready&&!mapReady} onClick={()=>focusArea(currentLocation)}>My location</button>}
      <label className="flex items-center gap-2 text-sm">Radius
        <select className="rounded border border-bg-border bg-bg-card p-2" value={radius} onChange={e=>{setRadius(Number(e.target.value));setResult(null);}} disabled={busy}>
          {[5000,10000,25000,50000].map(value=><option key={value} value={value}>{value/1000} km</option>)}
        </select>
      </label>
      <button type="button" className="rounded bg-accent-teal px-3 py-2 text-sm font-semibold text-black disabled:opacity-50" disabled={!ready||busy} onClick={()=>void search()}>{busy?'Searching…':mapReady?'Search this area':'Search selected area'}</button>
    </div>
    <p className="text-xs text-text-dim">{mapReady?'Pan the map and search from its centre.':'Choose a search area using the location buttons.'} Google returns up to 20 chargers per search. Live status depends on operator updates.</p>
    {error?<p role="alert" className="text-sm text-accent-amber">{error}</p>:!ready&&<p role="status" className="text-sm">Loading Google Maps…</p>}
    <MapTileNotice status={tiles}>{ready?'You can still search for chargers and use the directions in the results.':'Published charger listings are available on the fleet map.'} {onFleetMap&&<button type="button" onClick={onFleetMap} className="underline">Open fleet map</button>}</MapTileNotice>
    <div ref={node} hidden={tiles==='unavailable'&&!mapReady} aria-label="Google Maps charger locations" className="h-[min(55vh,480px)] min-h-64 rounded-xl bg-bg-primary"/>
    {result&&<div ref={resultsList} aria-label="Google charger results" className="max-h-96 space-y-2 overflow-auto">
      <p role="status" className="text-xs text-text-dim">{result.stations.length} Google Maps results within {radius/1000} km of the search centre.</p>
      {result.stations.map(station=>{
        const point = station.location?.toJSON();
        const connectors = station.evChargeOptions?.connectorAggregations || [];
        const status = stationStatus(station.businessStatus,connectors,now);
        const directions = point ? 'https://www.google.com/maps/dir/?' + new URLSearchParams({
          api:'1',destination:point.lat+','+point.lng,destination_place_id:station.id,
        }) : '';
        return <details open={selected===station.id} key={station.id} className="rounded border border-bg-border p-3 text-sm">
          <summary className="cursor-pointer" onClick={e=>{e.preventDefault();setSelected(selected===station.id?'':station.id);}}><span className="mr-2 inline-block h-2.5 w-2.5 rounded-full" style={{backgroundColor:statusColors[status]}}/>{station.displayName || 'Charging station'} · {status}</summary>
          <div className="space-y-1 pt-2 text-text-dim">
            <p>{station.formattedAddress}</p>
            {point&&<p>{straightLineKm(result.center,point).toFixed(1)} km straight-line from search centre</p>}
            {connectors.map((connector,index)=> {
              const fresh = freshStatus(connector,now);
              const updated = connector.availabilityLastUpdateTime?.toLocaleString('en-IN',{timeZone:'Asia/Kolkata'});
              return <p key={index}>{connector.type?.replaceAll('_',' ') || 'Connector type unknown'}{connector.maxChargeRateKw!=null ? ' · '+connector.maxChargeRateKw+' kW' : ''}
                {' · '}{fresh&&connector.availableCount!=null ? connector.availableCount+' available / ' : ''}{connector.count} connectors
                {fresh&&connector.outOfServiceCount!=null ? ' · '+connector.outOfServiceCount+' out of service' : ''}
                {updated ? ' · Updated '+updated+' IST'+(fresh?'':' · stale') : ' · Update time unavailable'}</p>;
            })}
            {!connectors.length&&<p>Connector details unavailable.</p>}
            {directions&&<a className="underline" href={directions} target="_blank" rel="noreferrer">Directions in Google Maps</a>}
            {station.attributions?.map((source,index)=>source.provider&&<p key={index}>{source.providerURI?.startsWith('https://')?<a href={source.providerURI} className="underline" target="_blank" rel="noreferrer">{source.provider}</a>:source.provider}</p>)}
          </div>
        </details>;
      })}
    </div>}
  </section>;
}
