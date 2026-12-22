import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import React,{act} from 'react';
import * as runtime from 'react/jsx-runtime';
import {JSDOM} from 'jsdom';
import ts from 'typescript';
const dom=new JSDOM('<html><body></body></html>',{url:'http://localhost/trips'});
globalThis.window=dom.window;globalThis.document=dom.window.document;globalThis.IS_REACT_ACT_ENVIRONMENT=true;
Object.defineProperty(globalThis,'navigator',{value:dom.window.navigator,configurable:true});
const {render,cleanup,fireEvent}=await import('@testing-library/react');
test.afterEach(cleanup);test.after(()=>dom.window.close());
function load(file,modules={}){const out={};const code=ts.transpileModule(readFileSync(new URL('../'+file,import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.ReactJSX,target:ts.ScriptTarget.ES2022,esModuleInterop:true}}).outputText;new Function('exports','require',code)(out,id=>id==='react'?React:id==='react/jsx-runtime'?runtime:modules[id]);return out;}
const date='2026-12-06',start=Date.parse(date+'T00:00:00+05:30');
const fixture={revision:'revision',date,vehicle:{id:'v1',code:'code',model:'EV'},trips:[{id:'t1',started_at:new Date(start+60000).toISOString(),ended_at:new Date(start+300000).toISOString(),origin:{lat:28,lng:77},destination:{lat:28.01,lng:77.01},distance_km:1.23,distance_basis:'odometer',moving_minutes:4,soc_start:0,soc_end:null}],traces:{t1:{path:[{lat:28,lng:77}]}},charging_stops:[{id:'c1',start:new Date(start).toISOString(),end:new Date(start+60000).toISOString(),duration_minutes:1,evidence_status:'recorded',location:{lat:28,lng:77}}],history:{start_time:start,end_time:start+86400000,points:[{time:start,soc:0},{time:start+120000,soc:4}],intervals:[]},total_distance_km:1.23,qualified_points:2,unmapped_trips:0,source:{evidence_cutoff:'2026-12-06T18:30:00Z'},method:'Inferred boundaries; no invented locations.'};
function harness(){
 let auth={status:'authenticated',user:{id:'u',fleet_id:'f',role:'fleet_operator'}};
 const calls=[];
 const shape=()=>({bindTooltip(){return this;},bindPopup(){return this;},addTo(){return this;}});
 const leaflet={map:()=>({fitBounds(){},remove(){}}),circleMarker:shape,divIcon(){},marker:shape,polyline:shape};
 const tag=name=>({children,...props})=>React.createElement(name,props,children);
 const route=load('fleet-release/components/map/TripRouteMap.tsx',{
   'leaflet':leaflet,'@/components/map/MapTileNotice':{MapTileNotice:()=>null},
   '@/lib/map-tiles':{mountStreetTiles:()=>({dispose(){}})},
 });
 const table=load('fleet-release/components/driver/TripHistoryTable.tsx',{
   '@/fleet-release/components/ui/Table':{Table:tag('table'),TableHeader:tag('thead'),TableBody:tag('tbody'),TableRow:tag('tr'),TableHead:tag('th'),TableCell:tag('td')},
   '@/fleet-release/components/ui/Badge':{Badge:tag('span')},
   'lucide-react':{Check:()=>null,Expand:()=>null,Loader2:()=>null,MapPin:()=>null,X:()=>null},
   '@/fleet-release/components/map/TripRouteMap':route,
   '@/lib/api':{api:{drivers:{tripTrace:()=>{throw Error('Dataset trace must come from its scoped response');}}}},
   '../vehicle/TripActivityHistory':{TripActivityHistory:()=>null},
 });
 const exports=load('fleet-release/components/vehicle/DatasetTripHistory.tsx',{
   '@/lib/api':{fetcher:(url,options)=>new Promise(resolve=>calls.push({url,options,resolve}))},
   '../FleetAuthBridge':{useAuth:()=>auth},
   '@/lib/finance-estimate-csv':load('lib/finance-estimate-csv.ts'),
   './BatteryCurve':{batteryTime:at=>String(at),BatteryCurve:p=>React.createElement('div',{role:'img','data-points':JSON.stringify(p.points)})},
   '../driver/TripHistoryTable':table,
 });
 const props={vehicleId:'v1',day:date};
 const view=render(React.createElement(exports.DatasetTripHistory,props));
 return {view,calls,...exports,change:extra=>view.rerender(React.createElement(exports.DatasetTripHistory,{...props,...extra})),withdraw(){auth={status:'anonymous',user:null};view.rerender(React.createElement(exports.DatasetTripHistory,props));}};
}
test('dataset trip selection clips the graph and stale vehicle reads cannot leak',async()=>{
 const h=harness();assert.match(h.calls[0].url,/trip-replay\/v1/);await act(async()=>h.calls[0].resolve({success:true,data:fixture}));
 assert.deepEqual(JSON.parse(h.view.getByRole('img').getAttribute('data-points')),fixture.history.points);
 assert.equal(h.view.getAllByTestId('trip-route-map').length,1);
 assert.equal(h.view.getAllByRole('table').length,2);
 fireEvent.click(h.view.getByRole('button',{name:'Selected trip',exact:true}));
 assert.equal(JSON.parse(h.view.getByRole('img').getAttribute('data-points')).length,1);
 h.change({vehicleId:'v2'});assert.ok(h.calls[0].options.signal.aborted);assert.equal(h.view.queryByRole('img'),null);
 h.change({vehicleId:'v3'});await act(async()=>h.calls[1].resolve({success:true,data:fixture}));assert.equal(h.view.queryByRole('img'),null);
 h.withdraw();assert.ok(h.calls.at(-1).options.signal.aborted);assert.equal(h.view.container.textContent,'');
});
test('missing source and empty movement remain explicit; zero SOC is preserved',async()=>{
 const h=harness();await act(async()=>h.calls[0].resolve({success:false,error:'Source binding needs verification'}));assert.match(h.view.getByRole('alert').textContent,/Source binding/);
 fireEvent.click(h.view.getByRole('button',{name:'Retry trips'}));await act(async()=>h.calls[1].resolve({success:true,data:{...fixture,trips:[],history:{...fixture.history,points:[]}}}));
 assert.match(h.view.container.textContent,/No supported movement trips/);
 assert.equal(h.view.getAllByTestId('trip-route-map').length,1);
 assert.match(h.view.getByLabelText('Day charging activity table').textContent,/Station unconfirmed/);assert.match(h.view.container.textContent,/No source SOC readings/);
 const rows=h.datasetTripCsv(fixture);const row=rows.find(r=>r[0]==='t1');assert.equal(row[10],0);assert.equal(row[11],'');assert.equal(row[12],'Inferred');assert.equal(rows.find(r=>r[0]==='c1').at(-1),'Unconfirmed');
});

test('trip selection changes only the route and labels while the day charging table stays visible',async()=>{
 const h=harness();
 const input=structuredClone(fixture);
 input.trips.push({...input.trips[0],id:'t2',started_at:new Date(start+360000).toISOString()});
 input.traces.t2={path:[{lat:28.01,lng:77.01},{lat:28.02,lng:77.02}]};
 input.charging_stops[0]={...input.charging_stops[0],scope:'trip',trip_id:'t1'};
 input.traces.t1.charging_stops=[input.charging_stops[0]];
 input.station_candidates=[{id:'nearby',name:'Nearby candidate',lat:28.02,lng:77.02}];
 await act(async()=>h.calls[0].resolve({success:true,data:input}));
 const firstMap=h.view.getByTestId('trip-route-map');
 assert.equal(firstMap.dataset.routeNodes,'3');
 const chargeTable=h.view.getByLabelText('Day charging activity table');
 assert.match(chargeTable.textContent,/During this trip/);
 assert.equal(chargeTable.querySelectorAll('tbody tr').length,1);
 await act(async()=>fireEvent.click(h.view.getByRole('row',{name:'Open trip '+input.trips[1].started_at})));
 assert.equal(h.view.getByTestId('trip-route-map'),firstMap);
 assert.equal(firstMap.dataset.routeNodes,'4');
 assert.match(chargeTable.textContent,/During another trip/);
 assert.equal(chargeTable.querySelectorAll('tbody tr').length,1);
 await act(async()=>fireEvent.click(h.view.getByRole('button',{name:'Large view'})));
 assert.equal(h.view.getAllByTestId('trip-route-map').length,1);
 await act(async()=>fireEvent.click(h.view.getByRole('button',{name:'Close trip detail'})));
 assert.equal(h.view.getAllByRole('table').length,2);
 assert.equal(h.calls.length,1);
});
