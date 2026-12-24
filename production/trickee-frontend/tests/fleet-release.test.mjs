import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync,existsSync} from 'node:fs';
import path from 'node:path';
import {createRequire} from 'node:module';
import React,{act} from 'react';
import {JSDOM} from 'jsdom';
import ts from 'typescript';
const dom=new JSDOM('<html><body></body></html>',{url:'https://dataset.example/fleet'});
globalThis.window=dom.window;globalThis.document=dom.window.document;globalThis.IS_REACT_ACT_ENVIRONMENT=true;
Object.defineProperty(globalThis,'navigator',{value:dom.window.navigator,configurable:true});
Object.defineProperty(document,'visibilityState',{value:'visible',configurable:true});
Object.defineProperty(navigator,'onLine',{value:true,configurable:true});
const {render,cleanup,fireEvent,within}=await import('@testing-library/react');
const local=createRequire(import.meta.url);const root=path.resolve(new URL('..',import.meta.url).pathname.replace(/^\/([A-Za-z]:)/,'$1'));
const seed=JSON.parse(readFileSync(new URL('./fixtures/fleet-workspace.json',import.meta.url),'utf8'));
const weekFixture=JSON.parse(readFileSync(new URL('./fixtures/week-plan.json',import.meta.url),'utf8'));
const emptyStationSearch={stations:[],radius_m:10000,searched_vehicles:[],excluded_vehicles:[],catalog:{source:'Open Charge Map Contributors',source_url:'https://github.com/openchargemap/ocm-export',source_revision:'catalogue-revision',published_at:'2026-04-22',checked_on:'2026-12-12',licence:'CC BY 4.0',licence_url:'https://creativecommons.org/licenses/by/4.0/'}};
const originalFetch=globalThis.fetch;
globalThis.fetch=async (url,options)=>{
 if(String(url).includes("/routes/plan")){const body=JSON.parse(options.body);assert.equal(body.vehicle_id,"fixture-v");return Response.json({success:true,data:roadPlanFixture()});}
 if(String(url).includes('/fleet/dataset/charts?'))return Response.json({success:true,data:{summary:{telemetry_rows:2},period:{start:'2026-12-05',end:'2026-12-06'},telemetry_series:[{time:'2026-12-06',avg_soc:50,avg_speed:20}],range_accuracy:[],speed_energy:[],energy_distribution:[],wait_type_counts:[],charging_decisions:[],metric_evidence:durationFixture(),charging_activity:chargingFixture(),fixture_source:'fixture-source'}});
 if(String(url).includes('/fleet/dataset/history/'))return Response.json({success:true,data:JSON.parse(readFileSync(path.join(root,'tests/fixtures/trip-activity-history.json'),'utf8'))});
 if(String(url).includes('/fleet/dataset/metrics?'))return Response.json({success:true,data:{metric_evidence:durationFixture()}});
 if(String(url).includes('/fleet/dataset/impact?'))return Response.json({success:true,data:{headline:'Daily activity evidence',period:{start:'2026-12-06',end:'2026-12-06'},summary:{distance_km:10,estimated_work_allocations:1},metric_evidence:durationFixture(),driver_reports:[{driver_id:'fixture-v',driver_code:'fixture-source',driver_name:'fixture-source',headline:'Estimated allocation',metrics:{distance_km:10},metric_evidence:durationFixture()}]}});
 if(String(url).includes('/fleet/dataset/decision-history?'))return Response.json({success:true,data:historyFixture()});
 if(String(url).includes('/soc5/vehicles/'))return Response.json({success:true,data:{forecasts:[],measurements:[],reason:'No compatible SOC model for this fixture'}});
 if(String(url).includes('/fleet/energy-plan?')){assert.equal(new URL(String(url),'https://dataset.example').searchParams.get('vehicle_id'),'fixture-v');return Response.json({success:true,data:{source:'seeded_inventory',mode:'planning',as_of:'2026-12-06',fallback_used:false,reasons:[],context:{consumption_source:'unit test fixture',consumption_start:'2026-12-05',consumption_end:'2026-12-06'},charge:{action:'enough_for_trip',battery_kwh:0,wall_kwh:0,estimated_cost:0}}});}
 assert.match(String(url),/\/fleet\/dataset\/chargers\?/);return Response.json({success:true,data:emptyStationSearch});
};
test.after(()=>{globalThis.fetch=originalFetch;});
const Auth=React.createContext({status:'authenticated',reauthorizing:false,user:{id:'fleet-user',role:'fleet_operator',fleet_id:'dataset-fleet-demo'}});
const child=({children})=>React.createElement('section',null,children);
const button=({children,isLoading,variant,...props})=>React.createElement('button',{...props,disabled:props.disabled||isLoading},children);
test.afterEach(cleanup);test.after(()=>dom.window.close());
function harness(route,input=seed){
 const router={destination:null,replace(value){this.destination=value;},push(value){this.destination=value;}};let version=0;const user={id:'fleet-user',role:'fleet_operator',fleet_id:'dataset-fleet-demo'};let calls=0;
 const mods={'@/fleet-release/components/map/TripRouteMap':{TripRouteMap:()=>React.createElement('div',null,'Interactive trip road map')},react:React,'@/components/AuthProvider':{useAuth:()=>React.useContext(Auth)},'next/navigation':{useParams:()=>({id:'fixture-v'}),useRouter:()=>router,usePathname:()=>route},'next/link':{__esModule:true,default:({children,...props})=>React.createElement('a',props,children)},
 '@/lib/auth-storage':{readCachedProfile:()=>user,readAuthSessionVersion:()=>version,readAccessToken:()=>`private-${version}`,readRefreshToken:()=>null,AUTH_SESSION_EVENT:'auth-session-changed',isAuthSessionEvent:()=>true},
 '@/fleet-release/components/ui/Card':{Card:child,CardHeader:child,CardTitle:child,CardContent:child,CardDescription:child},'@/fleet-release/components/ui/Badge':{Badge:child},'@/fleet-release/components/ui/Button':{Button:button},'@/fleet-release/components/ui/Spinner':{Spinner:()=>null},'@/components/layout/RoleGuard':{RoleGuard:({children})=>children},
 '@/fleet-release/hooks/useVisibilityPolling':{useVisibilityPolling(){}},'@/fleet-release/hooks/useSpeechRecognition':{useSpeechRecognition:()=>({isSupported:true,isListening:false,start(){},stop(){},cancel(){}})},
 '@/fleet-release/hooks/useSupervisorStatus':{useSupervisorStatus:()=>({supervision:null})},'@/fleet-release/hooks/useDriverLocationWS':{useDriverLocationWS:()=>({data:null,connected:false})},
 '@/fleet-release/components/map/LiveMapPanel':{LiveMapPanel:({data})=>React.createElement('div',{'data-testid':'map'},JSON.stringify(data))},
 '@/fleet-release/components/intelligence/MapPicker':{mapPresets:[],MapPicker:()=>React.createElement('div',null,'Map selection control retained')},
 'react-markdown':{__esModule:true,default:child},'lucide-react':new Proxy({},{get:()=>()=>null}),
 recharts:new Proxy({},{get:(_,name)=>({children,data})=>React.createElement(name==='ComposedChart'?'svg':'div',{'data-chart':data?JSON.stringify(data):undefined},children)})};
 const cache=new Map();
 function load(file){if(cache.has(file))return cache.get(file);const exports={};cache.set(file,exports);const js=ts.transpileModule(readFileSync(file,'utf8'),{fileName:file,compilerOptions:{jsx:ts.JsxEmit.ReactJSX,module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022,esModuleInterop:true}}).outputText;
 let compiled;try{compiled=new Function('exports','require',js);}catch(error){throw new Error('Test module '+file+': '+error.message);}compiled(exports,s=>{if(s.endsWith('.css'))return {};if(mods[s])return mods[s];if(s.startsWith('@/')||s.startsWith('.')){const base=s.startsWith('@/')?path.join(root,s.slice(2)):path.resolve(path.dirname(file),s);const resolved=['','.ts','.tsx','.mjs'].map(ext=>base+ext).find(existsSync);if(!resolved)throw Error(s);return resolved.endsWith('.mjs')?local(resolved):load(resolved);}return local(s);});return exports;}
 const workspace=load(path.join(root,'fleet-release/lib/fleet-workspace.ts')).createFleetWorkspace(input,'test');
 const session=load(path.join(root,'fleet-release/lib/fleet-workspace-session.ts'));
 const remove=session.installFleetWorkspace({workspace,user,version});
 const api=load(path.join(root,'lib/api.ts')).api;
 for(const group of Object.values(api))for(const [name,fn]of Object.entries(group))if(typeof fn==='function')group[name]=(...args)=>{calls++;return fn(...args);};
 return {override:(name,value)=>{mods[name]=value;},router,load:relative=>load(path.join(root,relative)),api,workspace,session,remove,changeSession:()=>{version++;},user,calls:()=>calls};
}
for(const name of ['vehicle','vehicle/[id]','trips','map','ai','decisions','routes','schedule','impact','scorecards','reports','alerts','data-quality'])test(`actual ${name} screen renders only Finance seed data`,async()=>{
 const h=harness('/'+name.replace('/[id]','/fixture-v'));
 if(name==='schedule'){
  h.override('@/fleet-release/components/fleet/FleetWorkspaceBoundary',{useFleetWorkspace:()=>({data:seed,period:{start:'2026-10-26',end:'2026-12-06'},setWindow(){}})});
  h.api.fleet.weekContext=async()=>({success:true,data:weekFixture.context});h.api.fleet.weekPreview=async()=>({success:true,data:weekFixture.plan});h.api.fleet.weekSaved=async()=>({success:true,data:[]});
 }
 const Page=h.load(`fleet-release/app/(dashboard)/${name}/page.tsx`).default;let view;
 try{
  await act(async()=>{view=render(React.createElement(Page));});
  assert.ok(h.calls()>0||name==='schedule'||name==='data-quality','pages fetch or reuse the authenticated shared dataset');
  assert.ok(!view.container.textContent.includes('OLD-SECRET'));
  assert.ok(!view.container.textContent.includes('Unable to load'),view.container.textContent.slice(0,700));
  assert.ok(view.container.querySelectorAll('[data-chart]').length||view.container.textContent.includes('fixture-source')||name==='alerts'||name==='data-quality'||(name==='vehicle'&&h.router.destination==='/vehicle/fixture-v'),'seeded data is visible');
  if(name==='trips'){await act(async()=>fireEvent.click(view.container.querySelector('tbody tr')));await act(async()=>fireEvent.click(view.getByText('Large view')));assert.ok(view.container.textContent.includes('Estimated energy cost'),view.container.textContent.slice(-2500));}
  if(name==='routes'){await act(async()=>fireEvent.click(view.getByText(/^Score$/)));assert.ok(view.container.textContent.includes('Estimated'),'comparison retains an estimated evidence label');}
  if(name==='schedule'){assert.equal(view.getByLabelText('Seven-day plan').querySelectorAll('button').length,7);assert.equal(view.getAllByLabelText('Schedule vehicle').length,1);assert.equal(view.queryByLabelText('Schedule driver'),null);assert.ok(view.getByLabelText('Full-day activity table'));}
  if(name==='alerts'){const resolve=view.queryAllByText(/Resolve/)[0];if(resolve)await act(async()=>fireEvent.click(resolve));}
 }finally{cleanup();h.remove();}
});
test('session withdrawal blocks legacy reads and demo results never grant authority',async()=>{
 const h=harness('/routes');try{const r=await h.api.routes.score({vehicle_id:'fixture-v',driver_id:'fixture-v',soc_start:50,day_type:'weekday',slot:'morning',origin_label:'A',dest_label:'B'});assert.equal(r.data.decision_authorized,false);assert.equal(h.session.ownsFleetDemoResult(r.data,'fixture-v'),false);assert.equal(r.data.route_source,'OSRM / OpenStreetMap');assert.equal(h.session.ownsFleetDemoResult({...r.data},'fixture-v'),false);h.changeSession();assert.equal(h.session.ownsFleetDemoResult(r.data,'fixture-v'),false);const blocked=await h.api.vehicles.list();assert.equal(blocked.status,403);}finally{h.remove();}
});


test('workspace boundary gates children during load, error and source-period changes',async()=>{
 const h=harness('/fleet');h.remove();let finish;
 h.api.fleet.dataset=()=>new Promise(resolve=>{finish=resolve;});
 const Boundary=h.load('fleet-release/components/fleet/FleetWorkspaceBoundary.tsx').FleetWorkspaceBoundary;
 let view;await act(async()=>{view=render(React.createElement(Boundary,null,React.createElement('p',null,'GATED CHILD')));});
 assert.equal(view.queryByText('GATED CHILD'),null);
 await act(async()=>finish({success:true,data:seed}));assert.ok(view.queryByText('GATED CHILD'));
 await act(async()=>fireEvent.click(view.getByText('Refresh dataset')));assert.equal(view.queryByText('GATED CHILD'),null);
 await act(async()=>finish({success:false,error:'Access revoked'}));assert.equal(view.queryByText('GATED CHILD'),null);assert.match(view.getByRole('alert').textContent,/Access revoked/);
 cleanup();h.remove();
});

test('actual map exposes parked and stationary stops with times and missing-location details',async()=>{
 const data=structuredClone(seed);data.vehicles[0].activity_version='dataset-activity-v2';
 const day=data.vehicles[0].days[0];day.stop_samples=['waiting','parked','stationary'].map((state,i)=>({state,start:`${day.date}T0${i}:00:00Z`,end:`${day.date}T0${i}:10:00Z`,duration_minutes:10,lat:i===1?null:10,lng:i===1?null:76,observed_at:`${day.date}T0${i}:01:00Z`}));
 const h=harness('/map',data);const Page=h.load('fleet-release/app/(dashboard)/map/page.tsx').default;let ui;
 try{await act(async()=>{ui=render(React.createElement(Page));});assert.ok(ui.getByRole('region',{name:'Fleet stop information'}));assert.match(ui.container.textContent,/Parked: 1/);assert.match(ui.container.textContent,/Stationary: 1/);await act(async()=>fireEvent.change(ui.getByLabelText('Stop type'),{target:{value:'parked'}}));const list=ui.getByRole('region',{name:'Retained stop list'});assert.equal(list.querySelectorAll('details').length,1);assert.match(list.textContent,/Location not recorded/);assert.match(list.textContent,/Start:|End:/);await act(async()=>fireEvent.click(ui.getByText('Refresh',{exact:true})));assert.equal(ui.getByLabelText('Stop type').value,'parked');}finally{cleanup();h.remove();}
});

test('station reads do not block the map; late radius results cannot replace the current search',async()=>{
 const h=harness('/map');const Page=h.load('fleet-release/app/(dashboard)/map/page.tsx').default;
 const previous=globalThis.fetch;const pending=[];globalThis.fetch=(url)=>new Promise(resolve=>pending.push({url:String(url),resolve}));
 let ui;
 const station={id:'ocm-1',name:'Provider Station',lat:28,lng:77,distance_m:0,source:'Open Charge Map',source_url:'https://openchargemap.org/site/poi/details/1',source_updated_at:'2025-01-01',connections:[],nearby_vehicles:[{vehicle_id:'fixture-v',vehicle_code:'fixture-source',observed_at:'2026-12-06T12:00:00Z'}]};
 try{
  await act(async()=>{ui=render(React.createElement(Page));});
  assert.ok(ui.getByTestId('map'));assert.match(ui.getByRole('status').textContent,/Loading published/);assert.equal(pending.length,1);
  const first=pending.shift();
  await act(async()=>fireEvent.change(ui.getByLabelText('Charging station radius'),{target:{value:'25000'}}));
  const latest=pending.shift();assert.match(latest.url,/radius_m=25000/);
  await act(async()=>latest.resolve(Response.json({success:true,data:{...emptyStationSearch,radius_m:25000,stations:[station]}})));
  assert.ok(ui.getByRole('region',{name:'Charging station list'}).textContent.includes('Provider Station'));
  assert.match(ui.getByRole('region',{name:'Charging station list'}).textContent,/0 km/);
  const mapped=JSON.parse(ui.getByTestId('map').textContent);assert.equal(mapped.charger_points[0].id,'ocm-1');assert.equal(mapped.charger_search.radius_m,25000);
  await act(async()=>first.resolve(Response.json({success:true,data:{...emptyStationSearch,stations:[{...station,name:'OLD-SECRET'}]}})));
  assert.ok(!ui.container.textContent.includes('OLD-SECRET'));assert.equal(ui.getByLabelText('Charging station radius').value,'25000');
  await act(async()=>fireEvent.change(ui.getByLabelText('Charging station radius'),{target:{value:'5000'}}));
  const absent=pending.shift();assert.ok(!ui.getByTestId('map').textContent.includes('Provider Station'));
  await act(async()=>absent.resolve(Response.json({success:true,data:{...emptyStationSearch,radius_m:5000,excluded_vehicles:[{vehicle_id:'fixture-v',vehicle_code:'fixture-source',reason:'No recorded position'}]}})));
  assert.match(ui.container.textContent,/recorded vehicle position is needed/);assert.equal(JSON.parse(ui.getByTestId('map').textContent).charger_points.length,0);
 }finally{cleanup();h.remove();globalThis.fetch=previous;}
});

test('a fleet-wide station distance names its nearest recorded vehicle',()=>{
 const h=harness('/map');try{
  const {stationLines}=h.load('fleet-release/lib/charging-stations.ts');
  const lines=stationLines({name:'Station',distance_m:500,nearby_vehicles:[{vehicle_code:'Vehicle A',distance_m:500},{vehicle_code:'Vehicle B',distance_m:3000}]});
  assert.match(lines[2],/0.5 km.*nearest recorded position: Vehicle A/);assert.doesNotMatch(lines[2],/Vehicle B/);
 }finally{h.remove();}
});

test('vehicle positions show every vehicle with Critical/High first and keep SOC clocks separate from positions',async()=>{
 const h=harness('/map');const Component=h.load('fleet-release/components/map/VehiclePositions.tsx').VehiclePositions;
 const points=Array.from({length:10},(_,index)=>({vehicle_id:`v${index}`,driver_id:`v${index}`,driver_code:`Vehicle ${index}`,lat:28,lng:77,soc:index===9?0:20,recorded_at:'2026-12-03T12:00:00Z',soc_as_of:'2026-12-06T18:29:00Z',soc_evidence_status:'estimated',location_evidence:index===8?'estimated':'provider_recorded',location_estimated_for:'2026-12-06',demo_only:true,review_priority:{level:index===9?'critical':index===8?'high':'low',evidence_status:'estimated',as_of:'2026-12-06T18:29:00Z',basis:'Dated planning inventory.'}}));
 let ui;try{await act(async()=>{ui=render(React.createElement(Component,{points}));});
  const rows=ui.getByRole('region',{name:'Vehicle position list'}).querySelectorAll('article');assert.equal(rows.length,10);assert.match(rows[0].textContent,/Vehicle 9/);assert.match(rows[1].textContent,/Vehicle 8/);
  assert.match(rows[0].textContent,/Estimated SOC: 0.0%/);assert.match(rows[0].textContent,/Position recorded:/);assert.match(rows[0].textContent,/Battery value as of/);assert.match(rows[1].textContent,/Estimated position/);assert.doesNotMatch(rows[1].textContent,/Position recorded:/);
  assert.ok(!ui.container.textContent.toLowerCase().includes('heuristic'));
  await act(async()=>fireEvent.change(ui.getByLabelText('Vehicle review priority'),{target:{value:'high'}}));assert.equal(ui.getByRole('region',{name:'Vehicle position list'}).querySelectorAll('article').length,1);
  await act(async()=>{ui.rerender(React.createElement(Component,{points:points.slice()}));});assert.equal(ui.getByLabelText('Vehicle review priority').value,'high');
  await act(async()=>fireEvent.change(ui.getByLabelText('Vehicle review priority'),{target:{value:'unknown'}}));assert.match(ui.container.textContent,/No vehicles match/);
 }finally{cleanup();h.remove();}
});

test('map status preserves unknowns, source type and shared backend priority instead of deriving severity in the browser',async()=>{
 const data=structuredClone(seed);data.vehicles[0].presentation.review_priority={level:'critical',planning_soc:'0.00',source:'seeded_inventory',evidence_status:'estimated',soc_evidence_status:'estimated',as_of:'2026-12-06T18:29:00Z'};
 const h=harness('/map',data);try{
  const response=await h.api.intelligence.liveMap();const point=response.data.vehicle_points[0];assert.equal(point.risk_level,'critical');assert.equal(point.soc,0);assert.equal(point.soc_as_of,'2026-12-06T18:29:00Z');
  const {mapReview,mapSoc,positionEvidence}=h.load('fleet-release/lib/map-vehicle-status.ts');assert.equal(mapReview({risk_level:'CRITICAL'}).label,'Critical');assert.equal(mapReview({risk_level:'bad-enum'}).label,'Needs verification');
  assert.equal(mapSoc({...point,soc_as_of:null}).value,null);assert.equal(mapSoc({...point,soc_evidence_status:'provider_recorded'}).label,'Provider recorded SOC');
  assert.equal(positionEvidence({...point,location_evidence:'estimated',recorded_at:'2026-12-03T12:00:00Z'}).at,null);
 }finally{h.remove();}
});

test('AI vehicle choice uses explicit driver mapping and labels without duplicate manufacturer names',()=>{
 const h=harness('/ai');try{
  const {assignedVehicleDriver,vehicleChoiceLabel}=h.load('fleet-release/lib/ai-vehicle-selection.ts');
  const v={id:'v2',vehicle_code:'CODE-2',make:'Euler',model:'Euler HiLoad DV',latest_driver:{id:'old-driver'}};
  const drivers=[{id:'wrong',current_vehicle:'v1'},{id:'right',current_vehicle:'v2'}];
  assert.equal(assignedVehicleDriver(v,drivers).id,'right');assert.equal(assignedVehicleDriver(v,drivers.slice(0,1)),undefined);
  assert.equal(assignedVehicleDriver(v,[...drivers,{id:'ambiguous',current_vehicle:'v2'}]),undefined);
  assert.equal(assignedVehicleDriver(v,[{id:'old-driver',current_vehicle:'v1'}]),undefined);
  assert.equal(vehicleChoiceLabel(v),'CODE-2 — Euler HiLoad DV');assert.equal(vehicleChoiceLabel({...v,make:'jsa',model:'Dataset-linked vehicle'}),'CODE-2 — JSA');
 }finally{h.remove();}
});

test('actual AI workspace has one codename/model selector and sends the matching vehicle and driver on change',async()=>{
 const data=structuredClone(seed);data.vehicles[0].presentation.vehicle_name_reference={name:'Euler HiLoad DV',evidence_status:'assumed',source_url:'https://example.org/price',source_checked_on:'2026-12-09'};
 const second=structuredClone(data.vehicles[0]);second.vehicle_id='fixture-second';second.source_vehicle='SECOND-CODE';second.oem='piaggio';second.presentation.vehicle_name_reference={name:'Piaggio Ape E-City',evidence_status:'assumed'};data.vehicles.push(second);
 const h=harness('/ai',data);const Page=h.load('fleet-release/app/(dashboard)/ai/page.tsx').default;const requests=[];const send=h.api.assistant.message;h.api.assistant.message=body=>{requests.push(body);return send(body);};let ui;
 try{
  await act(async()=>{ui=render(React.createElement(Page));});assert.equal(ui.getAllByRole('combobox').length,1);const select=ui.getByLabelText('Vehicle');assert.match(select.options[0].textContent,/fixture-source — Euler HiLoad DV/);assert.equal(select.options[1].textContent,'SECOND-CODE — Piaggio Ape E-City');
  await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Ask assistant',exact:true})));assert.equal(requests[0].vehicle_id,'fixture-v');assert.equal(requests[0].driver_id,'fixture-v');
  await act(async()=>fireEvent.change(select,{target:{value:'fixture-second'}}));await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Ask assistant',exact:true})));
  assert.equal(requests.at(-1).vehicle_id,'fixture-second');assert.equal(requests.at(-1).driver_id,'fixture-second');assert.equal(select.value,'fixture-second');assert.equal(ui.getAllByRole('combobox').length,1);
  assert.match(ui.container.textContent,/Assumed Finance model reference/);assert.ok(ui.getByRole('button',{name:'Driver Profile',exact:true}));assert.ok(ui.getByRole('button',{name:'Coaching',exact:true}));
 }finally{cleanup();h.remove();}
});

test('AI selector cannot reveal the previous account when new context reads fail',async()=>{
 const h=harness('/ai');const Page=h.load('fleet-release/app/(dashboard)/ai/page.tsx').default;let ui;
 const context={status:'authenticated',reauthorizing:false,user:h.user};
 try{
  await act(async()=>{ui=render(React.createElement(Auth.Provider,{value:context},React.createElement(Page)));});assert.equal(ui.getByLabelText('Vehicle').options.length,1);assert.match(ui.getByLabelText('Vehicle').textContent,/fixture-source/);
  h.changeSession();await act(async()=>{ui.rerender(React.createElement(Auth.Provider,{value:{...context,user:{...h.user,id:'other-user',fleet_id:'other-fleet'}}},React.createElement(Page)));});
  assert.equal(ui.getByLabelText('Vehicle').value,'');assert.equal(ui.getByLabelText('Vehicle').textContent,'No assigned vehicles');assert.ok(!ui.container.textContent.includes('fixture-source'));
 }finally{cleanup();h.remove();}
});

const orderDraft=(id,extra={})=>({orderId:id,waitMinutes:'0',distanceKm:'4',requiredRangeKm:'5',pickupLat:'0',pickupLng:'0',dropLat:'0.01',dropLng:'0.02',...extra});
async function fillOrder(ui,input){for(const [field,label]of [['orderId','Order ID'],['waitMinutes','Preparation time (minutes)'],['distanceKm','Delivery distance (km)'],['requiredRangeKm','Required range (km)'],['pickupLat','Pickup latitude'],['pickupLng','Pickup longitude'],['dropLat','Drop-off latitude'],['dropLng','Drop-off longitude']])await act(async()=>fireEvent.change(ui.getByLabelText(label),{target:{value:input[field]}}));}
function captureDecisions(h,override=()=>undefined){const calls=[];for(const name of ['waitTime','assignOrder','chargingDecision']){const send=h.api.intelligence[name];h.api.intelligence[name]=body=>{calls.push({name,body});return override(name,body,send)??send(body);};}return calls;}

test('multiple-order validation keeps selected rows, unique IDs, limits and known zero inputs',()=>{
 const h=harness('/decisions');try{const {parseSelectedOrders}=h.load('fleet-release/lib/decision-orders.ts');const row=id=>({key:id,selected:true,input:orderDraft(id)});
  const parsed=parseSelectedOrders([row(' A '),{...row('invalid'),selected:false,input:{}}]);assert.equal(parsed.length,1);assert.equal(parsed[0].payload.order_id,'A');assert.equal(parsed[0].payload.restaurant_wait_min,0);assert.deepEqual(parsed[0].payload.pickup_location,{lat:0,lng:0});
  assert.throws(()=>parseSelectedOrders([]),/Select at least one/);assert.throws(()=>parseSelectedOrders([row('A'),row(' A ')]),/repeated/);assert.throws(()=>parseSelectedOrders(Array.from({length:11},(_,i)=>row(String(i)))),/at most 10/);assert.throws(()=>parseSelectedOrders([{...row('A'),input:orderDraft('A',{distanceKm:''})}]),/delivery distance/);
 }finally{h.remove();}
});

test('actual order details adds independent drafts, evaluates selected orders and retains single-order mode',async()=>{
 const h=harness('/decisions');const Page=h.load('fleet-release/app/(dashboard)/decisions/page.tsx').default;const calls=captureDecisions(h);let ui;
 try{
  await act(async()=>{ui=render(React.createElement(Page));});calls.length=0;
  await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Multiple orders',exact:true})));
  await fillOrder(ui,orderDraft('ORDER-A'));await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Add order',exact:true})));
  await fillOrder(ui,orderDraft('ORDER-B',{distanceKm:'8'}));await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Add order',exact:true})));
  const a=ui.getByRole('article',{name:'Order ORDER-A'});assert.match(a.textContent,/4 km/);assert.match(ui.getByRole('article',{name:'Order ORDER-B'}).textContent,/8 km/);
  await act(async()=>fireEvent.click(ui.getByLabelText('Select order ORDER-B')));await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Evaluate selected orders (1)'})));
  assert.equal(calls.length,3);assert.ok(calls.filter(x=>x.body.order).every(x=>x.body.order.order_id==='ORDER-A'));assert.equal(calls[0].body.prep_min,0);assert.match(a.textContent,/0 min/);assert.match(a.textContent,/3 of 3/);assert.doesNotMatch(ui.getByRole('article',{name:'Order ORDER-B'}).textContent,/Request receipt/);
  await act(async()=>fireEvent.click(within(a).getByRole('button',{name:'Edit',exact:true})));await fillOrder(ui,orderDraft('ORDER-A',{distanceKm:'6'}));await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Update order'})));assert.doesNotMatch(a.textContent,/Request receipt/);assert.match(a.textContent,/6 km/);
  await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Single order',exact:true})));assert.ok(ui.getByRole('button',{name:'Run Decisions'}));await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Multiple orders',exact:true})));assert.equal(ui.getAllByRole('article',{name:/^Order /}).length,2);
  await act(async()=>fireEvent.click(within(ui.getByRole('article',{name:'Order ORDER-B'})).getByRole('button',{name:'Remove'})));assert.equal(ui.getAllByRole('article',{name:/^Order /}).length,1);
 }finally{cleanup();h.remove();}
});

test('multiple-order partial retry reuses each successful request without duplicating other orders',async()=>{
 const h=harness('/decisions');const Page=h.load('fleet-release/app/(dashboard)/decisions/page.tsx').default;let failed=false;
 const calls=captureDecisions(h,(name,body)=>{if(name==='assignOrder'&&body.order.order_id==='RETRY-B'&&!failed){failed=true;return Promise.resolve({success:false,error:'Temporary assignment error',data:null});}});let ui;
 try{await act(async()=>{ui=render(React.createElement(Page));});calls.length=0;await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Multiple orders',exact:true})));
  for(const id of ['RETRY-A','RETRY-B']){await fillOrder(ui,orderDraft(id));await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Add order',exact:true})));}
  const run=()=>ui.getByRole('button',{name:'Evaluate selected orders (2)'});await act(async()=>fireEvent.click(run()));assert.equal(calls.length,6);assert.match(ui.getByRole('article',{name:'Order RETRY-B'}).textContent,/2 of 3/);
  await act(async()=>fireEvent.click(run()));assert.equal(calls.length,7);assert.equal(calls.at(-1).name,'assignOrder');assert.equal(calls.at(-1).body.order.order_id,'RETRY-B');assert.match(ui.getByRole('article',{name:'Order RETRY-B'}).textContent,/3 of 3/);
 }finally{cleanup();h.remove();}
});

test('stop finishes the in-flight order and does not start the remaining selected orders',async()=>{
 const h=harness('/decisions');const Page=h.load('fleet-release/app/(dashboard)/decisions/page.tsx').default;let hold=false,finish;const calls=captureDecisions(h,(name,body,send)=>hold&&name==='waitTime'?new Promise(resolve=>{finish=async()=>resolve(await send(body));}):undefined);let ui;
 try{await act(async()=>{ui=render(React.createElement(Page));});calls.length=0;await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Multiple orders',exact:true})));for(const id of ['STOP-A','STOP-B']){await fillOrder(ui,orderDraft(id));await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Add order',exact:true})));}
  hold=true;await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Evaluate selected orders (2)'})));assert.equal(calls.length,3);assert.ok(ui.getByLabelText('Order ID').disabled);await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Stop evaluation'})));await act(async()=>finish());assert.equal(calls.length,3);assert.match(ui.container.textContent,/Stopped after 1 orders/);assert.doesNotMatch(ui.getByRole('article',{name:'Order STOP-B'}).textContent,/Request receipt/);
 }finally{cleanup();h.remove();}
});

test('changing accounts retires a pending multiple-order run and clears its cart and draft',async()=>{
 const h=harness('/decisions');const Page=h.load('fleet-release/app/(dashboard)/decisions/page.tsx').default;let hold=false,finish;const calls=captureDecisions(h,(name,body,send)=>hold&&name==='waitTime'?new Promise(resolve=>{finish=async()=>resolve(await send(body));}):undefined);const context={status:'authenticated',reauthorizing:false,user:h.user};let ui;
 try{await act(async()=>{ui=render(React.createElement(Auth.Provider,{value:context},React.createElement(Page)));});calls.length=0;await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Multiple orders',exact:true})));for(const id of ['PRIVATE-A','PRIVATE-B']){await fillOrder(ui,orderDraft(id));await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Add order',exact:true})));}
  hold=true;await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Evaluate selected orders (2)'})));assert.equal(calls.length,3);h.changeSession();await act(async()=>ui.rerender(React.createElement(Auth.Provider,{value:{...context,user:{...h.user,id:'another-user',fleet_id:'another-fleet'}}},React.createElement(Page))));await act(async()=>finish());assert.equal(calls.length,3);assert.equal(ui.getByLabelText('Order ID').value,'');assert.ok(!ui.container.textContent.includes('PRIVATE-'));await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Multiple orders',exact:true})));assert.equal(ui.queryAllByRole('article').length,0);
 }finally{cleanup();h.remove();}
});

test('Order Decisions plots the selected model with original timestamps and known zero; both modes retain it',async()=>{
 const h=harness('/decisions');const Page=h.load('fleet-release/app/(dashboard)/decisions/page.tsx').default;const previous=globalThis.fetch;const reads=[];
 const forecast={forecast_id:'observed-model-1',mode:'archived_replay',issued_at:'2026-12-06T05:00:00Z',target_at:'2026-12-06T05:05:00Z',observed_start_soc:1,start_event_time:'2026-12-06T05:00:00Z',start_available_at:'2026-12-06T05:00:00Z',lead:{status:'ok',predicted_soc:0,consumption_pp:1},profile:{}};
 globalThis.fetch=async (url,options)=>{
 if(String(url).includes("/routes/plan")){const body=JSON.parse(options.body);assert.equal(body.vehicle_id,"fixture-v");return Response.json({success:true,data:roadPlanFixture()});}
 if(String(url).includes('/fleet/dataset/charts?'))return Response.json({success:true,data:{summary:{telemetry_rows:2},period:{start:'2026-12-05',end:'2026-12-06'},telemetry_series:[{time:'2026-12-06',avg_soc:50,avg_speed:20}],range_accuracy:[],speed_energy:[],energy_distribution:[],wait_type_counts:[],charging_decisions:[],metric_evidence:durationFixture(),charging_activity:chargingFixture(),fixture_source:'fixture-source'}});
 if(String(url).includes('/fleet/dataset/history/'))return Response.json({success:true,data:JSON.parse(readFileSync(path.join(root,'tests/fixtures/trip-activity-history.json'),'utf8'))});
 if(String(url).includes('/fleet/dataset/metrics?'))return Response.json({success:true,data:{metric_evidence:durationFixture()}});
 if(String(url).includes('/fleet/dataset/impact?'))return Response.json({success:true,data:{headline:'Daily activity evidence',period:{start:'2026-12-06',end:'2026-12-06'},summary:{distance_km:10,estimated_work_allocations:1},metric_evidence:durationFixture(),driver_reports:[{driver_id:'fixture-v',driver_code:'fixture-source',driver_name:'fixture-source',headline:'Estimated allocation',metrics:{distance_km:10},metric_evidence:durationFixture()}]}});if(String(url).includes('/soc5/vehicles/')){reads.push(String(url));return Response.json({success:true,data:{forecasts:[forecast],measurements:[{event_time:forecast.issued_at,soc:1}]}});}return previous(url);};let ui;
 try{await act(async()=>{ui=render(React.createElement(Page));});const plot=ui.getByRole('region',{name:'Predicted SOC for selected vehicle'});assert.match(plot.textContent,/Predicted SOC.*fixture-source/);assert.match(plot.textContent,/0.00%/);assert.match(plot.textContent,/Archived data replay/);assert.doesNotMatch(ui.container.textContent,/No prediction records in this window/);assert.ok(reads.some(url=>url.includes('/soc5/vehicles/fixture-v?comparison=false')));
  const chart=[...plot.querySelectorAll('[data-chart]')].map(node=>JSON.parse(node.dataset.chart)).find(rows=>rows.some(row=>row.ensemble===0));assert.ok(chart);assert.equal(chart.find(row=>row.ensemble===0).time,Date.parse(forecast.target_at));assert.equal(chart.find(row=>row.measured===1).time,Date.parse(forecast.issued_at));
  await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Multiple orders',exact:true})));assert.ok(ui.getByRole('region',{name:'Predicted SOC for selected vehicle'}));await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Single order',exact:true})));assert.ok(ui.getByRole('region',{name:'Predicted SOC for selected vehicle'}));
 }finally{cleanup();h.remove();globalThis.fetch=previous;}
});

test('changing the decision vehicle retires late model reads and unsupported vehicles keep an honest empty state',async()=>{
 const data=structuredClone(seed);const next=structuredClone(data.vehicles[0]);next.vehicle_id='fixture-second';next.source_vehicle='SECOND-CODE';for(const day of next.days)for(const trip of day.trips)trip.reference='second-'+trip.reference;data.vehicles.push(next);
 const h=harness('/decisions',data);const Page=h.load('fleet-release/app/(dashboard)/decisions/page.tsx').default;const previous=globalThis.fetch;let finish;const reads=[];
 globalThis.fetch=async (url,options)=>{
 if(String(url).includes("/routes/plan")){const body=JSON.parse(options.body);assert.equal(body.vehicle_id,"fixture-v");return Response.json({success:true,data:roadPlanFixture()});}
 if(String(url).includes('/fleet/dataset/charts?'))return Response.json({success:true,data:{summary:{telemetry_rows:2},period:{start:'2026-12-05',end:'2026-12-06'},telemetry_series:[{time:'2026-12-06',avg_soc:50,avg_speed:20}],range_accuracy:[],speed_energy:[],energy_distribution:[],wait_type_counts:[],charging_decisions:[],metric_evidence:durationFixture(),charging_activity:chargingFixture(),fixture_source:'fixture-source'}});
 if(String(url).includes('/fleet/dataset/history/'))return Response.json({success:true,data:JSON.parse(readFileSync(path.join(root,'tests/fixtures/trip-activity-history.json'),'utf8'))});
 if(String(url).includes('/fleet/dataset/metrics?'))return Response.json({success:true,data:{metric_evidence:durationFixture()}});
 if(String(url).includes('/fleet/dataset/impact?'))return Response.json({success:true,data:{headline:'Daily activity evidence',period:{start:'2026-12-06',end:'2026-12-06'},summary:{distance_km:10,estimated_work_allocations:1},metric_evidence:durationFixture(),driver_reports:[{driver_id:'fixture-v',driver_code:'fixture-source',driver_name:'fixture-source',headline:'Estimated allocation',metrics:{distance_km:10},metric_evidence:durationFixture()}]}});if(String(url).includes('/soc5/vehicles/')){reads.push(String(url));if(String(url).includes('/fixture-v?'))return new Promise(resolve=>{finish=()=>resolve(Response.json({success:true,data:{forecasts:[],measurements:[],reason:'OLD-VEHICLE-SECRET'}}));});return Response.json({success:true,data:{forecasts:[],measurements:[],reason:'This vehicle has no compatible SOC model'}});}return previous(String(url).replace('vehicle_id=fixture-second','vehicle_id=fixture-v'));};let ui;
 try{await act(async()=>{ui=render(React.createElement(Page));});await act(async()=>fireEvent.change(ui.getByLabelText('Decision driver'),{target:{value:'fixture-second'}}));await act(async()=>finish());const plot=ui.getByRole('region',{name:'Predicted SOC for selected vehicle'});assert.match(plot.textContent,/SECOND-CODE/);assert.match(plot.textContent,/no compatible SOC model/);assert.ok(!ui.container.textContent.includes('OLD-VEHICLE-SECRET'));assert.doesNotMatch(plot.textContent,/Forecast available/);assert.equal(plot.querySelectorAll('[data-chart]').length,0);assert.ok(reads.some(url=>url.includes('/fixture-second?')));assert.ok(ui.getByLabelText('Order ID'));
 }finally{cleanup();h.remove();globalThis.fetch=previous;}
});

const waitingFixture={bins:[{band:'<5 min',count:2,minutes:'4.00'},{band:'5–<15 min',count:2,minutes:'19.00'},{band:'15–<30 min',count:2,minutes:'44.00'},{band:'30–<60 min',count:2,minutes:'89.00'},{band:'60+ min',count:2,minutes:'150.00'}],count:10,known_count:10,unknown_duration_count:0,source_days:1,missing_source_days:0,total_minutes:'306.00',average_minutes:'30.60',unobserved_minutes:'500.00',assumed_turnaround_count:2032,method:'Inferred waiting intervals. Parking and recording gaps excluded.'};
test('waiting chart shows duration bands, frequency and minutes with matching CSV; refresh preserves the chosen measure',async()=>{
 const h=harness('/decisions');const Chart=h.load('fleet-release/components/intelligence/WaitingTimeChart.tsx').WaitingTimeChart;let exported;
 h.load('lib/finance-estimate-csv.ts').downloadEstimateCsv=(rows,name)=>{exported={rows,name};};let ui;
 try{await act(async()=>{ui=render(React.createElement(Chart,{data:waitingFixture,period:{start:'2026-12-01',end:'2026-12-07'}}));});assert.ok(ui.getByText('306 min'));assert.ok(ui.getByText('30.6 min'));assert.equal(ui.getByRole('button',{name:'Number of times',exact:true}).getAttribute('aria-pressed'),'true');
  assert.deepEqual(JSON.parse(ui.container.querySelector('[data-chart]').dataset.chart).map(row=>row.count),[2,2,2,2,2]);await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Total stationary minutes',exact:true})));await act(async()=>ui.rerender(React.createElement(Chart,{data:structuredClone(waitingFixture),period:{start:'2026-12-01',end:'2026-12-07'}})));assert.equal(ui.getByRole('button',{name:'Total stationary minutes',exact:true}).getAttribute('aria-pressed'),'true');assert.match(ui.container.textContent,/Total stationary minutes in each duration band/);
  await act(async()=>fireEvent.click(ui.getByText('Stationary values & sources',{exact:true})));await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Download waiting CSV'})));assert.equal(exported.name,'trickee-waiting-time.csv');assert.equal(exported.rows.find(row=>row[0]==='Stationary intervals')[1],10);assert.equal(exported.rows.find(row=>row[0]==='Total known stationary minutes')[1],'306.00');assert.equal(exported.rows.find(row=>row[0]==='Assumed trip turnarounds (separate)')[1],2032);assert.equal(exported.rows.slice(-5).reduce((sum,row)=>sum+row[1],0),10);assert.equal(exported.rows.slice(-5).reduce((sum,row)=>sum+Number(row[2]),0),306);
 }finally{cleanup();h.remove();}
});

test('waiting chart distinguishes known zero, unknown duration and missing source without turning them into a giant count bar',async()=>{
 const h=harness('/decisions');const Chart=h.load('fleet-release/components/intelligence/WaitingTimeChart.tsx').WaitingTimeChart;let ui;
 try{const zero={...waitingFixture,bins:waitingFixture.bins.map(row=>({...row,count:0,minutes:'0.00'})),count:0,known_count:0,total_minutes:'0.00',average_minutes:null};await act(async()=>{ui=render(React.createElement(Chart,{data:zero}));});assert.ok(ui.getByText('0 min'));assert.match(ui.container.textContent,/No ignition-on stationary intervals inferred/);assert.equal(ui.container.querySelectorAll('[data-chart]').length,0);
  await act(async()=>ui.rerender(React.createElement(Chart,{data:{...zero,count:3,unknown_duration_count:3,total_minutes:null}})));assert.match(ui.container.textContent,/Waiting durations need verification/);assert.equal(ui.queryByText('0 min'),null);await act(async()=>ui.rerender(React.createElement(Chart,{})));assert.match(ui.container.textContent,/Waiting durations need verification/);assert.equal(ui.queryByText('0 min'),null);
 }finally{cleanup();h.remove();}
});

for(const name of ['decisions','reports'])test(`${name} uses the shared waiting-duration API rows without relabelling 2032 turnarounds as waits`,async()=>{
 const h=harness('/'+name);const Page=h.load(`fleet-release/app/(dashboard)/${name}/page.tsx`).default;const read=h.api.intelligence.reportCharts;let reads=0;h.api.intelligence.reportCharts=async days=>{reads++;const result=await read(days);return {...result,data:{...result.data,waiting_time:waitingFixture}};};let ui;
 try{await act(async()=>{ui=render(React.createElement(Page));});const region=ui.getByRole('region',{name:'Waiting time and frequency'});assert.match(region.textContent,/306 min/);assert.equal(region.querySelectorAll('[data-chart]').length,1);const calls=reads;await act(async()=>fireEvent.click(within(region).getByRole('button',{name:'Total stationary minutes',exact:true})));assert.equal(reads,calls);assert.deepEqual(JSON.parse(region.querySelector('[data-chart]').dataset.chart).map(row=>row.minutes),[4,19,44,89,150]);assert.doesNotMatch(region.querySelector('[data-chart]').textContent,/2032/);
 }finally{cleanup();h.remove();}
});

test('late previous report windows cannot replace the selected waiting-duration period',async()=>{
 const h=harness('/reports');const Page=h.load('fleet-release/app/(dashboard)/reports/page.tsx').default;const pending=[];h.api.intelligence.reportCharts=days=>new Promise(resolve=>pending.push({days,resolve}));let ui;
 try{await act(async()=>{ui=render(React.createElement(Page));});assert.equal(pending[0].days,7);await act(async()=>fireEvent.change(ui.getByLabelText('Report period'),{target:{value:'1'}}));assert.equal(pending[1].days,1);
  await act(async()=>pending[1].resolve({success:true,data:{waiting_time:waitingFixture,period:{start:'2026-12-06',end:'2026-12-06'}}}));await act(async()=>pending[0].resolve({success:true,data:{waiting_time:{...waitingFixture,total_minutes:'99999.00'},period:{start:'OLD-PERIOD',end:'OLD-PERIOD'}}}));const region=ui.getByRole('region',{name:'Waiting time and frequency'});assert.match(region.textContent,/306 min/);assert.match(region.textContent,/2026-12-06 to 2026-12-06/);assert.doesNotMatch(region.textContent,/OLD-PERIOD|99,999/);
 }finally{cleanup();h.remove();}
});


test('departure card presents the available informational route and SOC without granting driving authority',async()=>{
 const h=harness('/routes');const Page=h.load('fleet-release/app/(dashboard)/routes/page.tsx').default;let ui;
 try{await act(async()=>{ui=render(React.createElement(Page));});await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Score',exact:true})));
  const card=ui.getByText('Departure planning outlook',{exact:true}).closest('section');assert.match(card.textContent,/Planning route/);assert.ok(card.textContent.includes('Road option 1'));assert.ok(!card.textContent.includes(seed.vehicles[0].days.at(-1).trips.at(-1).route));assert.doesNotMatch(card.textContent,/Route pending|Run route scoring/);assert.match(card.textContent,/15:40 IST/);assert.match(card.textContent,/selected road route/);assert.match(card.textContent,/%/);
  const response=await h.api.routes.score({vehicle_id:'fixture-v',driver_id:'fixture-v',soc_start:50});assert.equal(response.data.decision_authorized,false);
 }finally{cleanup();h.remove();}
});

test('week planner uses one model/number selector, explicit updates, isolated day selection and the same CSV rows',async()=>{
 const data=structuredClone(seed);data.planning_today='2026-12-12';const second=structuredClone(data.vehicles[0]);second.vehicle_id='fixture-second';second.source_vehicle='SECOND';data.vehicles.push(second);
 const h=harness('/schedule',data);const calls=[];let exported;
 h.override('@/fleet-release/components/fleet/FleetWorkspaceBoundary',{useFleetWorkspace:()=>({data,period:{start:'2026-10-26',end:'2026-12-06'},setWindow(){}})});
 h.api.fleet.weekContext=async vehicle=>({success:true,data:{...weekFixture.context,vehicle:{...weekFixture.context.vehicle,id:vehicle}}});
 h.api.fleet.weekPreview=async terms=>{calls.push(terms);return {success:true,data:{...weekFixture.plan,vehicle:{...weekFixture.plan.vehicle,id:terms.vehicle_id},inputs:terms}};};
 h.api.fleet.weekSaved=async()=>({success:true,data:[]});h.load('lib/finance-estimate-csv.ts').downloadEstimateCsv=(rows,name)=>{exported={rows,name};};
 const Page=h.load('fleet-release/app/(dashboard)/schedule/page.tsx').default;let ui;
 try{await act(async()=>{ui=render(React.createElement(Page));});assert.equal(ui.getAllByLabelText('Schedule vehicle').length,1);assert.equal(ui.queryByLabelText('Schedule driver'),null);
  const days=ui.getByLabelText('Seven-day plan').querySelectorAll('button');assert.equal(days.length,7);await act(async()=>fireEvent.click(days[3]));assert.equal([...days].filter(x=>x.getAttribute('aria-pressed')==='true').length,1);assert.equal(days[3].getAttribute('aria-pressed'),'true');
  const count=calls.length;await act(async()=>fireEvent.click(ui.getByLabelText('Rotate saved destinations by day')));assert.equal(calls.length,count);assert.match(ui.container.textContent,/previous applied inputs/);
  await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Update plan',exact:true})));assert.equal(calls.at(-1).rotate_destinations,true);
  await act(async()=>fireEvent.change(ui.getByLabelText('Schedule vehicle'),{target:{value:'fixture-second'}}));assert.equal(calls.at(-1).vehicle_id,'fixture-second');assert.equal(calls.at(-1).rotate_destinations,false);
  await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Download plan CSV'})));assert.equal(exported.rows.filter(r=>r[0]==='Day').length,7);assert.equal(exported.rows.filter(r=>r[0]==='Hour').length,175);assert.equal(exported.rows.find(r=>r[0]==='Day')[4],weekFixture.plan.days[0].distance_km);
 }finally{cleanup();h.remove();}
});


test('route energy comparison keeps values and known zero while using readable route labels',()=>{
 const h=harness('/routes');try{const Chart=h.load('fleet-release/components/charts/EnergyBarChart.tsx').EnergyBarChart;const result=Chart({data:[{route_id:'INTERNAL-ID-1',route_name:'North work leg',ev_kwh_used:0,rank:1},{route_id:'INTERNAL-ID-2',ev_kwh_used:1.25,rank:2},{route_id:'INTERNAL-ID-3',ev_kwh_used:null,rank:3}]});const chart=result.props.children;
  assert.deepEqual(chart.props.data.map(r=>[r.label,r.ev_kwh_used]),[['North work leg',0],['Route 2',1.25]]);assert.ok(!chart.props.data.some(r=>r.label.includes('INTERNAL-ID')));
 }finally{h.remove();}
});

test('week activity durations, boundary peaks and CSV keep the server values without inventing hours',async()=>{
 const data=structuredClone(seed);data.planning_today='2026-12-12';const plan=structuredClone(weekFixture.plan);plan.version='fleet-week-plan-v2';
 for(const day of plan.days){
  day.activity_minutes=Object.fromEntries(['driving','waiting','work_stop','charging','parked','break','inspection'].map(kind=>[kind,day.activities.filter(a=>a.kind===kind).reduce((n,a)=>n+a.end_minute-a.start_minute,0)]));
  const points=new Map(day.hours.map(h=>[h.time,h]));for(const a of day.activities){const time=day.hours[0].time+a.end_minute*60000;points.set(time,{hour:a.end,time,soc:a.end_soc,activity:a.kind});}day.soc_timeline=[...points.values()].sort((a,b)=>a.time-b.time);day.rest_during_charging_minutes=0;
 }
 const h=harness('/schedule',data);let exported;
 h.override('@/fleet-release/components/fleet/FleetWorkspaceBoundary',{useFleetWorkspace:()=>({data,period:{start:'2026-10-26',end:'2026-12-06'},setWindow(){}})});
 h.api.fleet.weekContext=async()=>({success:true,data:weekFixture.context});h.api.fleet.weekSaved=async()=>({success:true,data:[]});h.api.fleet.weekPreview=async terms=>({success:true,data:{...plan,vehicle:{...plan.vehicle,id:terms.vehicle_id},inputs:terms}});
 h.load('lib/finance-estimate-csv.ts').downloadEstimateCsv=rows=>{exported=rows;};const Page=h.load('fleet-release/app/(dashboard)/schedule/page.tsx').default;
 try{let ui;await act(async()=>{ui=render(React.createElement(Page));});assert.ok(ui.getByLabelText('Planned activity durations'));const charts=[...ui.container.querySelectorAll('[data-chart]')].map(n=>JSON.parse(n.getAttribute('data-chart')));const graph=charts.find(rows=>Array.isArray(rows)&&rows.length>25&&rows[0].time);assert.equal(graph.length,plan.days[0].soc_timeline.length);assert.equal(graph[1].time,plan.days[0].soc_timeline[1].time);
  await act(async()=>fireEvent.click(ui.getByText('Download plan CSV',{exact:true})));assert.equal(exported.filter(r=>r[0]==='SOC point').length,plan.days.reduce((n,d)=>n+d.soc_timeline.length,0));const row=exported.find(r=>r[0]==='Day');assert.equal(row[18],plan.days[0].activity_minutes.waiting);assert.equal(row[20],plan.days[0].activity_minutes.charging);assert.equal(exported.filter(r=>r[0]==='Hour').length,7*25);
 }finally{cleanup();h.remove();}
});


test('an explicitly blocked operational route is never substituted into the recommended-route card',async()=>{
 const h=harness('/routes');const data={decision_authorized:true,ranked_routes:[{route_id:'blocked',route_name:'BLOCKED-ROUTE',distance_km:10,is_feasible:false,soc_end_pct:2}],nudge:{message:'Review charging before assigning work'}};
 h.override('@/fleet-release/hooks/useOperationalResult',{useOperationalResult:()=>({data,error:'',supervision:null,begin(){return {}},receive(){}})});const Page=h.load('fleet-release/app/(dashboard)/routes/page.tsx').default;let ui;
 try{await act(async()=>{ui=render(React.createElement(Page));});const card=ui.getByText('Departure planning outlook',{exact:true}).closest('section');assert.ok(!card.textContent.includes('BLOCKED-ROUTE'));assert.match(card.textContent,/No route returned; review the scoring result/);assert.match(card.textContent,/battery estimate was not returned/);
 }finally{cleanup();h.remove();}
});

test('late planning context cannot cross an account or fleet change',async()=>{
 const h=harness('/schedule');let finish,contexts=0,previews=0;
 h.override('@/fleet-release/components/fleet/FleetWorkspaceBoundary',{useFleetWorkspace:()=>({data:{...seed,planning_today:'2026-12-12'},period:{start:'2026-10-26',end:'2026-12-06'},setWindow(){}})});
 h.api.fleet.weekContext=async()=>{if(++contexts===1)return new Promise(resolve=>{finish=()=>resolve({success:true,data:{...weekFixture.context,vehicle:{...weekFixture.context.vehicle,model:'OLD-PRIVATE-CONTEXT'}}});});return {success:true,data:weekFixture.context};};
 h.api.fleet.weekPreview=async()=>{previews++;return {success:true,data:weekFixture.plan};};h.api.fleet.weekSaved=async()=>({success:true,data:[]});
 const Page=h.load('fleet-release/app/(dashboard)/schedule/page.tsx').default;const auth={status:'authenticated',reauthorizing:false,user:h.user};let ui;
 try{await act(async()=>{ui=render(React.createElement(Auth.Provider,{value:auth},React.createElement(Page)));});h.changeSession();await act(async()=>ui.rerender(React.createElement(Auth.Provider,{value:{...auth,user:{...h.user,id:'another-actor',fleet_id:'another-fleet'}}},React.createElement(Page))));await act(async()=>finish());assert.equal(previews,1);assert.equal(contexts,2);assert.ok(!ui.container.textContent.includes('OLD-PRIVATE-CONTEXT'));assert.ok(ui.getByLabelText('Seven-day plan'));
 }finally{cleanup();h.remove();}
});

function chargingFixture(){
 const record={id:'recorded-1',vehicle_id:'fixture-v',vehicle:'fixture-source',oem:'montra',evidence_type:'provider_recorded',source_field:'vehicle_status',source_values:['Charging'],source_clock:'event_utc_time',source_file:'montra.parquet',source_sha256:'immutable-source',source_row_ranges:[[1,2]],first_observation:'2026-12-05T18:29:00Z',last_observation:'2026-12-05T18:31:00Z',count_date:'2026-12-05',observed_span_seconds:120,sample_count:3,raw_sample_count:3,max_internal_gap_seconds:60,max_gap_seconds:180,boundary_status:'incomplete',session_boundaries_confirmed:false,counted_in_range:true};
 return {version:'charging-status-periods-v1',timezone:'Asia/Kolkata',period:{start:'2026-12-05',end:'2026-12-06'},series:[{date:'2026-12-05',recorded_periods:1,estimated_sessions:1,recorded_ids:[record.id],continuing_ids:[],estimated_ids:[]},{date:'2026-12-06',recorded_periods:0,estimated_sessions:0,recorded_ids:[],continuing_ids:[record.id],estimated_ids:[]}],vehicles:[{vehicle_id:'fixture-v',vehicle:'fixture-source',oem:'montra',status:'charging_observed',source_field:'vehicle_status',source_clock:'event_utc_time',valid_observations:3,charging_observations:3,max_gap_seconds:180,median_cadence_seconds:60}],recorded_periods:[record],estimated_sessions:[],totals:{recorded_periods:1,estimated_sessions:1,recorded_available_vehicles:1,selected_vehicles:1},count_convention:'Count once by first observation in Asia/Kolkata.',limitation:'Status is not purchased energy or payment.'};
}

test('charging chart separates evidence, retains continuing period details and preserves selection on refresh',async()=>{
 const h=harness('/decisions');const Component=h.load('fleet-release/components/intelligence/ChargingActivityChart.tsx').ChargingActivityChart;
 const activity=chargingFixture();const report={workspace_fingerprint:'test',period:activity.period,charging_activity:activity};let ui;
 try{
  await act(async()=>{ui=render(React.createElement(Component,{report}));});
  assert.ok(ui.getByRole('region',{name:'Charging Activity'}));assert.match(ui.getByLabelText('Charging activity legend').textContent,/Recorded charging periods.*Estimated charging sessions/);
  let marks=JSON.parse(ui.container.querySelector('[data-chart]').dataset.chart);assert.equal(marks[0].recorded_periods,1);assert.equal(marks[0].estimated_sessions,1);
  const list=ui.getByLabelText('Charging record list');assert.match(list.textContent,/vehicle_status = Charging/);assert.match(list.textContent,/Physical session boundaries unconfirmed/);assert.match(list.textContent,/3 unique samples/);
  await act(async()=>fireEvent.change(ui.getByLabelText('Charging record date'),{target:{value:'2026-12-06'}}));assert.match(list.textContent,/fixture-source/,'continuing periods remain inspectable even when daily start count is zero');
  await act(async()=>ui.rerender(React.createElement(Component,{report:{...report}})));assert.equal(ui.getByLabelText('Charging record date').value,'2026-12-06');
  const unknown=structuredClone(activity);unknown.totals.recorded_periods=null;unknown.vehicles[0].status='unavailable';unknown.vehicles[0].reason='Numeric codes need a verified dictionary';unknown.recorded_periods=[];unknown.series[0].recorded_periods=null;
  await act(async()=>ui.rerender(React.createElement(Component,{report:{...report,charging_activity:unknown}})));marks=JSON.parse(ui.container.querySelector('[data-chart]').dataset.chart);assert.equal(marks[0].recorded_periods,null);assert.match(ui.getByLabelText('Charging evidence coverage').textContent,/Charging data unavailable/);
 }finally{cleanup();h.remove();}
});

test('charging vehicle requests reject late results and clear evidence after workspace withdrawal',async()=>{
 const data=structuredClone(seed);const second=structuredClone(data.vehicles[0]);second.vehicle_id='second-v';second.source_vehicle='second-source';data.vehicles.push(second);
 const h=harness('/decisions',data);const Component=h.load('fleet-release/components/intelligence/ChargingActivityChart.tsx').ChargingActivityChart;
 const activity=chargingFixture();const report={workspace_fingerprint:'test',period:activity.period,charging_activity:activity};const previous=globalThis.fetch;const pending=[];globalThis.fetch=(url)=>new Promise(resolve=>pending.push({url:String(url),resolve}));let ui;
 try{
  await act(async()=>{ui=render(React.createElement(Component,{report}));});
  await act(async()=>fireEvent.change(ui.getByLabelText('Charging vehicle'),{target:{value:'fixture-v'}}));assert.match(pending[0].url,/vehicle_id=fixture-v/);
  await act(async()=>fireEvent.change(ui.getByLabelText('Charging vehicle'),{target:{value:'second-v'}}));assert.match(pending[1].url,/vehicle_id=second-v/);
  const latest=structuredClone(activity);latest.recorded_periods[0].vehicle='SECOND-CURRENT';
  await act(async()=>pending[1].resolve(Response.json({success:true,data:latest})));assert.match(ui.getByLabelText('Charging record list').textContent,/SECOND-CURRENT/);
  const old=structuredClone(activity);old.recorded_periods[0].vehicle='OLD-SECRET';
  await act(async()=>pending[0].resolve(Response.json({success:true,data:old})));assert.ok(!ui.container.textContent.includes('OLD-SECRET'));assert.equal(ui.getByLabelText('Charging vehicle').value,'second-v');
  h.changeSession();await act(async()=>ui.rerender(React.createElement(Component,{report:{...report}})));assert.ok(!ui.container.textContent.includes('SECOND-CURRENT'));assert.equal(ui.queryByLabelText('Charging vehicle'),null);
 }finally{cleanup();h.remove();globalThis.fetch=previous;}
});


function historyFixture(){
 const example={id:'example',label:'Example recommendation',vehicle_id:'fixture-v',vehicle:'fixture-source',oem:'montra',evidence_type:'estimated',source_field:'workspace.example_recommendation',timestamp:'2026-12-06T12:30:00Z',timestamp_evidence:'assumed',message:'Review battery before the next work allocation.',trigger:'charging_opportunity',lifecycle:Object.fromEntries(['generated','sent','delivered','acknowledged','acted_on'].map(k=>[k,null])),note:'No application event proves send or acknowledgement.'};
 const group=(id,table,label,evidence_type,rows=[],total=rows.length)=>({id,table,label,evidence_type,available:total!==null,total,offset:0,rows,has_more:false});
 return {period:{start:'2026-12-05',end:'2026-12-06'},groups:[group('turnarounds','waits','Estimated turnaround','estimated',[{...example,id:'wait',label:'Estimated turnaround',duration_minutes:0,lifecycle:undefined}]),group('stationary','waits','Stationary activity','inferred',[],null),group('allocations','orders','Estimated work allocation','estimated'),group('order_actions','orders','Application assignment evaluations','application_action'),group('charging_recorded','charging','OEM-observed charging periods','provider_recorded',[],null),group('charging_estimated','charging','Estimated charging sessions','estimated'),group('examples','nudges','Example recommendation','estimated',[example]),group('nudge_actions','nudges','Application message events','application_action')],missing_interval_days:1,charging_count_convention:'Count starts once on the IST first-observation date.',charging_counts:{recorded_periods:null,estimated_sessions:0},charging_coverage:[],limits:'Only attributable source records are shown.',outcome_limit:'Delivery and acted-on evidence are unavailable.'};
}

test('decision history shows explicit evidence, actual example messages and unknown message states',async()=>{
 const h=harness('/decisions');const Component=h.load('fleet-release/components/intelligence/DecisionEvidenceHistory.tsx').DecisionEvidenceHistory;let ui;
 try{await act(async()=>{ui=render(React.createElement(Component,{vehicleId:'fixture-v'}));});const history=ui.getByRole('region',{name:'Activity and Decision History'});assert.ok(!history.textContent.includes('Outcome History'));assert.match(history.textContent,/Review battery before the next work allocation/);assert.match(history.textContent,/Trigger: Charging plan review/);assert.match(history.textContent,/Duration \/ allowance: 0 min/);assert.equal(within(history).getAllByText('No event record').length,5);assert.match(history.textContent,/Source data unavailable/);assert.ok(!history.textContent.includes('acknowledged=false'));assert.match(history.textContent,/No matching application assignment evaluations records/);
 }finally{cleanup();h.remove();}
});

test('decision history rejects late vehicle reads and session withdrawal; failures do not become examples',async()=>{
 const data=structuredClone(seed);const second=structuredClone(data.vehicles[0]);second.vehicle_id='second-v';data.vehicles.push(second);const h=harness('/decisions',data);const Component=h.load('fleet-release/components/intelligence/DecisionEvidenceHistory.tsx').DecisionEvidenceHistory;const previous=globalThis.fetch;const pending=[];globalThis.fetch=url=>new Promise(resolve=>pending.push({url:String(url),resolve}));let ui;
 try{await act(async()=>{ui=render(React.createElement(Component,{vehicleId:'fixture-v'}));});assert.match(pending[0].url,/vehicle_id=fixture-v/);assert.match(pending[0].url,new RegExp('start='+seed.start));await act(async()=>ui.rerender(React.createElement(Component,{vehicleId:'second-v'})));assert.match(pending[1].url,/vehicle_id=second-v/);
  await act(async()=>pending[1].resolve(Response.json({success:false,error:'Evidence read denied'})));assert.match(ui.getByRole('alert').textContent,/No example rows have been substituted/);await act(async()=>pending[0].resolve(Response.json({success:true,data:historyFixture()})));assert.ok(!ui.container.textContent.includes('Review battery'));h.changeSession();await act(async()=>ui.rerender(React.createElement(Component,{vehicleId:'fixture-v'})));assert.ok(!ui.container.textContent.includes('fixture-source'));
 }finally{cleanup();h.remove();globalThis.fetch=previous;}
});

test('legacy nudge mapping has an explicit example type and selected-vehicle chart aggregation is isolated',async()=>{
 const data=structuredClone(seed);const second=structuredClone(data.vehicles[0]);second.vehicle_id='other-v';second.source_vehicle='OTHER';for(const day of second.days)day.payout='999999';data.vehicles.push(second);const h=harness('/decisions',data);
 try{const nudges=await h.api.intelligence.nudges(20);assert.ok(nudges.data.every(row=>row.nudge_type===row.alert_type&&row.evidence_type==='estimated'&&row.acknowledgement_evidence==='unavailable'));
  const requests=[];h.override('@/lib/api',{fetcher:async url=>{requests.push(String(url));return {success:true,data:{summary:{payout:123}}};}});const selected=await h.api.intelligence.reportCharts(7,'fixture-v');assert.equal(selected.data.summary.payout,123);assert.match(requests[0],/vehicle_id=fixture-v/);assert.match(requests[0],new RegExp('start='+seed.start));const missing=await h.api.intelligence.reportCharts(7,'foreign');assert.equal(missing.status,404);
 }finally{h.remove();}
});

test('SOC forecast date filter keeps original targets and exposes an empty selected period without a fallback',async()=>{
 const h=harness('/decisions');const Component=h.load('components/finance/SocForecast.tsx').SocForecastCard;const previous=globalThis.fetch;
 const forecast={forecast_id:'dated',mode:'archived_replay',issued_at:'2026-12-06T05:00:00Z',target_at:'2026-12-06T05:05:00Z',observed_start_soc:1,start_event_time:'2026-12-06T05:00:00Z',lead:{status:'ok',predicted_soc:0},profile:{}};
 globalThis.fetch=async url=>String(url).includes('/soc5/vehicles/')?Response.json({success:true,data:{forecasts:[forecast],measurements:[{event_time:forecast.issued_at,soc:1}]}}):previous(url);let ui;
 try{await act(async()=>{ui=render(React.createElement(Component,{vehicleId:'fixture-v',period:{start:'2026-12-05',end:'2026-12-05'}}));});assert.match(ui.container.textContent,/compatible SOC readings/);assert.doesNotMatch(ui.container.textContent,/ensemble.*(?:unavailable|not available)/i);assert.equal(ui.container.querySelectorAll('[data-chart]').length,0);
  await act(async()=>ui.rerender(React.createElement(Component,{vehicleId:'fixture-v',period:{start:'2026-12-06',end:'2026-12-06'}})));assert.match(ui.container.textContent,/0.00%/);const rows=JSON.parse(ui.container.querySelector('[data-chart]').dataset.chart);assert.ok(rows.some(row=>row.time===Date.parse(forecast.target_at)&&row.ensemble===0));
 }finally{cleanup();h.remove();globalThis.fetch=previous;}
});

function durationFixture(){
 const base={unit:'min',source_status:['provider_recorded'],period:{start:'2026-12-06',end:'2026-12-06',timezone:'Asia/Kolkata'},coverage:{selected_vehicles:1,available_vehicles:1,contributing_vehicles:1,partial:false},contributing_records:1,records:[{id:'source-1',vehicle_id:'fixture-v',source:'vehicle_status',source_status:'provider_recorded',start:'2026-12-06T08:00:00Z',end:'2026-12-06T08:10:00Z'}],calculation_version:'activity-duration-evidence-v1',unavailable_reasons:[],exclusions:{},assumptions:['Duration is not time saved']};
 return {recorded_charging_minutes:{...base,value:10,classification:'recorded'},modelled_charging_minutes:{...base,value:0,classification:'modelled'},recorded_waiting_minutes:{...base,value:null,classification:'unavailable',unavailable_reasons:['No qualifying waiting interval']},time_saved_min:{...base,value:null,classification:'unavailable'}};
}

test('activity metrics retain null and zero, explain source evidence and export the same values',async()=>{
 const h=harness('/impact');let saved;h.override('@/lib/finance-estimate-csv',{downloadEstimateCsv:(rows,filename)=>{saved={rows,filename}}});const Component=h.load('fleet-release/components/intelligence/ActivityMetrics.tsx').ActivityMetrics;let ui;
 try{await act(async()=>{ui=render(React.createElement(Component,{metrics:durationFixture()}));});assert.match(ui.getByRole('article',{name:'Recorded charging duration'}).textContent,/10 min/);assert.match(ui.getByRole('article',{name:'Modelled charging duration'}).textContent,/0 min/);const waiting=ui.getByRole('article',{name:'Recorded waiting duration'});assert.match(waiting.textContent,/Unavailable/);assert.doesNotMatch(waiting.textContent,/0 min/);assert.ok(ui.getAllByText('How calculated').length>=9);assert.match(ui.container.textContent,/vehicle_status/);assert.ok(!ui.container.textContent.includes('Useful charging'));
  await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Download activity CSV'})));assert.equal(saved.rows.find(r=>r[0]==='Recorded charging duration')[1],10);assert.equal(saved.rows.find(r=>r[0]==='Modelled charging duration')[1],0);assert.equal(saved.rows.find(r=>r[0]==='Recorded waiting duration')[1],'');assert.equal(saved.rows.find(r=>r[0]==='Time saved')[1],'');
 }finally{cleanup();h.remove();}
});

test('activity evidence network failure stays unavailable and retired vehicle responses are discarded',async()=>{
 const h=harness('/decisions');const pending=[];const previous=globalThis.fetch;globalThis.fetch=url=>new Promise(resolve=>pending.push({url:String(url),resolve}));const Component=h.load('fleet-release/components/intelligence/ActivityMetrics.tsx').PeriodActivityMetrics;let ui;
 try{await act(async()=>{ui=render(React.createElement(Component,{start:'2026-12-06',end:'2026-12-06',vehicleId:'fixture-v'}));});await act(async()=>ui.rerender(React.createElement(Component,{start:'2026-12-06',end:'2026-12-06',vehicleId:'other-v'})));assert.equal(pending.length,2);await act(async()=>pending[1].resolve(Response.json({success:false,error:'Evidence request failed'},{status:503})));assert.match(ui.getByRole('alert').textContent,/Evidence request failed/);await act(async()=>pending[0].resolve(Response.json({success:true,data:{metric_evidence:durationFixture()}})));assert.equal(ui.queryByRole('article',{name:'Recorded charging duration'}),null);assert.ok(ui.getByRole('button',{name:'Retry activity evidence'}));
 }finally{cleanup();h.remove();globalThis.fetch=previous;}
});


test('missing charging-plan inputs stay unknown and recommendations do not imply waiting overlap or optimization',async()=>{
 const h=harness('/decisions');h.override('@/lib/api',{fetcher:async()=>({success:true,data:{source:'unavailable',mode:'unavailable',as_of:null,charge:{action:'unavailable',wall_kwh:null,battery_kwh:null,estimated_cost:null}}})});
 try{const result=await h.workspace.read('/intelligence/charging/decision',{method:'POST',body:JSON.stringify({vehicle_id:'fixture-v',order:{distance_km:10}})});assert.equal(result.data.charge_minutes,null);assert.equal(result.data.optimal_charge_minutes,null);assert.equal(result.data.estimated_cost_inr,null);
 const wait=await h.workspace.read('/intelligence/wait-time',{method:'POST',body:JSON.stringify({vehicle_id:'fixture-v',prep_min:30})});assert.equal(wait.data.wait_minutes,30);assert.equal(wait.data.useful_wait_minutes,null);assert.equal(wait.data.charge_during_wait,null);
 }finally{h.remove();}
});


test('daily selection scopes the financial cards, comparison and breakdown without recalculating money',async()=>{
 const h=harness('/impact');const metrics=durationFixture();const rows=[{driver_id:'fixture-v',driver_code:'FIRST',driver_name:'First',headline:'Estimated work',metrics:{operating_contribution_inr:100,charging_purchases_inr:10,estimated_work_allocations:1,distance_km:2},metric_evidence:metrics},{driver_id:'second',driver_code:'SECOND',driver_name:'Second',headline:'Estimated work',metrics:{operating_contribution_inr:400,charging_purchases_inr:40,estimated_work_allocations:4,distance_km:8},metric_evidence:metrics}];
 h.api.intelligence.dailyImpact=async()=>({success:true,data:{headline:'Activity evidence',summary:{operating_contribution_inr:500,charging_purchases_inr:50,estimated_work_allocations:5,distance_km:10},metric_evidence:metrics,driver_reports:rows}});const Page=h.load('fleet-release/app/(dashboard)/impact/page.tsx').default;let ui;
 try{await act(async()=>{ui=render(React.createElement(Page));});const card=ui.getByText('Estimated operating contribution',{exact:true}).closest('article');assert.match(card.textContent,/500.00/);const chart=ui.getByRole('region',{name:'Operating contribution comparison'});assert.match(chart.textContent,/FIRST.*SECOND/);await act(async()=>fireEvent.change(ui.getByLabelText('Impact vehicle or driver'),{target:{value:'fixture-v'}}));assert.match(card.textContent,/100.00/);assert.ok(!chart.textContent.includes('SECOND'));assert.equal(ui.getByRole('region',{name:'Daily vehicle breakdown'}).querySelectorAll('tbody tr').length,1);assert.ok(ui.getByText('Source record coverage',{exact:true}));
 const format=h.load('fleet-release/components/intelligence/ActivityMetrics.tsx').activityValue;assert.equal(format(0,'INR'),'₹0.00');assert.equal(format(null,'INR'),'Unavailable');
 }finally{cleanup();h.remove();}
});


function roadPlanFixture(){
 const route={route_id:'road-one',route_name:'Road option 1',distance_km:8.4565,duration_min:10.46,personalized_eta_min:10.46,ev_kwh_used:.9,soc_start:80,soc_end_pct:71,range_remaining_km:50,is_feasible:null,is_ev_optimal:false,departure:{recommended_departure:'13 Dec 2026, 15:40 IST',buffer_applied_min:10,message:'Arrival deadline minus road ETA minus chosen buffer'},geometry:{type:'LineString',coordinates:[[72.83,21.17],[72.84,21.19],[72.87,21.21]]}};
 return {vehicle_id:'fixture-v',decision_authorized:false,route_source:'OSRM / OpenStreetMap',route_status:'road_preview_ready',selected_route_id:route.route_id,ranked_routes:[route],best_informational_route:route,nudge:route.departure,message:'Road provider geometry; battery estimated; no live traffic',attribution:'OpenStreetMap / OSRM'};
}

function closingFixture(){
 const day={date:'2026-12-06',low:1,medium:0,high:0,unknown:0,closing_kwh:0,opening_kwh:2,known_inventory_vehicles:1,known_opening_vehicles:1,selected_vehicles:1};
 return {period:{start:'2026-12-05',end:'2026-12-06',timezone:'Asia/Kolkata'},rules:'Low <25%; medium 25–<60%; high ≥60%.',closing:day,daily:[{...day,date:'2026-12-05'},day],attribution_note:'Closing SOC does not establish driver fault.'};
}

function categorizedFixture(){
 const categories=[{category:'charging',label:'Stationary during observed charging',count:1,minutes:'30.00',evidence_type:'inferred'},{category:'unknown',label:'Stationary · reason unspecified',count:1,minutes:'20.00',evidence_type:'inferred'},{category:'traffic',label:'Traffic wait · driver reported',count:1,minutes:'10.00',evidence_type:'recorded'}];
 return {count:3,total_minutes:'60.00',average_minutes:'20.00',method:'Exclusive source windows, no waiting purpose inferred from GPS',record_count:3,preview_limited:false,bins:[{band:'<5 min',count:0,minutes:'0.00'},{band:'5–<15 min',count:1,minutes:'10.00'},{band:'15–<30 min',count:1,minutes:'20.00'},{band:'30–<60 min',count:1,minutes:'30.00'},{band:'60+ min',count:0,minutes:'0.00'}],categories,
 records:categories.map((row,index)=>({id:'span-'+index,vehicle:'fixture-source',category:row.category,label:row.label,start:`2026-12-06T0${index+4}:35:00Z`,end:['2026-12-06T05:05:00Z','2026-12-06T05:55:00Z','2026-12-06T06:45:00Z'][index],duration_minutes:row.minutes,source_status:index===2?'driver_reported':'inferred',source_reference:'source-'+index,note:'Original source window; not a recorded business outcome'}))};
}

test('waiting chart groups activity types, shows distinct source windows and exports matching category totals',async()=>{
 const h=harness('/reports');let exported;h.override('@/lib/finance-estimate-csv',{downloadEstimateCsv:(rows,name)=>{exported={rows,name};}});const Chart=h.load('fleet-release/components/intelligence/WaitingTimeChart.tsx').WaitingTimeChart;const data={...waitingFixture,activity:categorizedFixture()};let ui;
 try{await act(async()=>{ui=render(React.createElement(Chart,{data,period:{start:'2026-12-06',end:'2026-12-06'}}));});assert.match(ui.container.textContent,/Classified activity spans3/);assert.equal(ui.getByRole('button',{name:'Total stationary minutes'}).getAttribute('aria-pressed'),'true');assert.deepEqual(JSON.parse(ui.container.querySelector('[data-chart]').dataset.chart).map(r=>r.category),['charging','unknown','traffic']);
 const records=ui.getByRole('region',{name:'Waiting activity records'});assert.equal(records.querySelectorAll('tbody tr').length,3);assert.match(records.textContent,/10:05:00/);assert.match(records.textContent,/12:05:00/);
 await act(async()=>fireEvent.change(ui.getByLabelText('Waiting activity category'),{target:{value:'traffic'}}));assert.equal(records.querySelectorAll('tbody tr').length,1);assert.match(records.textContent,/Traffic wait.*driver reported/);
 await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Activity spans',exact:true})));assert.equal(ui.getByRole('button',{name:'Activity spans',exact:true}).getAttribute('aria-pressed'),'true');
 await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Duration bands'})));assert.equal(JSON.parse(ui.container.querySelector('[data-chart]').dataset.chart).length,5);
 await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Download waiting CSV'})));assert.equal(exported.rows.find(r=>r[0]==='Categorized minutes')[1],'60.00');assert.equal(exported.rows.find(r=>r[0]==='Traffic wait · driver reported')[3],'recorded');assert.ok(exported.rows.some(r=>r.includes('2026-12-06T04:35:00Z')));
 await act(async()=>ui.rerender(React.createElement(Chart,{data:{...data,activity:{...data.activity,categories:data.activity.categories.filter(r=>r.category!=='traffic'),records:data.activity.records.filter(r=>r.category!=='traffic')}}})));assert.equal(ui.getByLabelText('Waiting activity category').value,'');assert.equal(records.querySelectorAll('tbody tr').length,2);
 }finally{cleanup();h.remove();}
});

for(const page of ['reports','decisions'])test(`${page} renders the shared categorized waiting activity`,async()=>{
 const h=harness('/'+page);const read=h.api.intelligence.reportCharts;h.api.intelligence.reportCharts=async(...args)=>{const r=await read(...args);return {...r,data:{...r.data,waiting_time:{...waitingFixture,activity:categorizedFixture()}}};};const Page=h.load(`fleet-release/app/(dashboard)/${page}/page.tsx`).default;let ui;
 try{await act(async()=>{ui=render(React.createElement(Page));});const chart=ui.getByRole('region',{name:'Waiting time and frequency'});assert.match(chart.textContent,/Stationary during observed charging/);assert.match(chart.textContent,/Traffic wait.*driver reported/);assert.equal(within(chart).getByRole('region',{name:'Waiting activity records'}).querySelectorAll('tbody tr').length,3);
 }finally{cleanup();h.remove();}
});

test('history uses movement evidence and period scope while examples have no invented event time',async()=>{
 const h=harness('/reports');let saved;const requests=[];const history=historyFixture();const example=history.groups.find(g=>g.id==='examples').rows[0];example.timestamp=null;example.timestamp_evidence='unavailable';example.planning_date='2026-12-06';history.groups.push({id:'movements',table:'orders',label:'Vehicle movements · not confirmed customer orders',evidence_type:'inferred',available:true,total:1,offset:0,has_more:false,rows:[{id:'movement',label:'Vehicle movement segment',vehicle:'fixture-source',oem:'mahindra',evidence_type:'inferred',timestamp:'2026-12-06T04:35:00Z',end:'2026-12-06T04:58:00Z',duration_minutes:23,distance_km:4.5,source_field:'odometer',note:'Not a confirmed customer order'}]});
 h.override('@/lib/api',{fetcher:async url=>{requests.push(String(url));return {success:true,data:history};}});h.override('@/lib/finance-estimate-csv',{downloadEstimateCsv:(rows,name)=>{saved={rows,name};}});const Component=h.load('fleet-release/components/intelligence/DecisionEvidenceHistory.tsx').DecisionEvidenceHistory;let ui;
 try{await act(async()=>{ui=render(React.createElement(Component,{vehicleId:'fixture-v',period:{start:'2026-12-06',end:'2026-12-06'}}));});assert.match(requests[0],/start=2026-12-06&end=2026-12-06/);assert.match(ui.container.textContent,/Vehicle movement segment/);const exampleRow=ui.getByRole('article',{name:'Example recommendation fixture-source',hidden:true});assert.match(exampleRow.textContent,/No application event time recorded.*2026-12-06/);assert.doesNotMatch(exampleRow.textContent,/18:00|6:00/);
 await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Download visible activity CSV'})));assert.equal(saved.rows.find(r=>r[3]==='Vehicle movement segment')[5],'2026-12-06T04:35:00Z');assert.equal(saved.rows.find(r=>r[3]==='Example recommendation')[5],'');
 }finally{cleanup();h.remove();}
});
function closingRow(){return {date:'2026-12-06',vehicle_id:'fixture-v',vehicle:'fixture-source',oem:'Montra',closing_soc:0,band:'low',closing_kwh:0,opening_kwh:2,classification:'provider_recorded',inventory_classification:'estimated',as_of:'2026-12-06T18:29:00Z',source:'Qualified SOC',reason:'Latest available observation; inventory estimated',driver_id:null,driver_name:null,driver_status:'No attributable driver record',activity_revision:'revision'};}

test('a closing-only report remains chartable when work-ledger or prediction charts are absent',async()=>{
 const h=harness('/reports');h.api.intelligence.reportCharts=async()=>({success:true,data:{closing_battery:closingFixture()}});const Page=h.load('fleet-release/app/(dashboard)/reports/page.tsx').default;let ui;
 try{await act(async()=>{ui=render(React.createElement(Page));});assert.ok(ui.getByRole('button',{name:'Open closing low SOC vehicles'}));assert.doesNotMatch(ui.container.textContent,/No chartable records were found/);assert.equal(ui.queryByText('Daily observations',{exact:true}),null);
 }finally{cleanup();h.remove();}
});

test('closing SOC cards, accessible date controls, vehicle links and CSV use the same scoped source rows',async()=>{
 const h=harness('/reports');const reads=[];let saved;
 h.override('@/lib/api',{fetcher:async url=>{reads.push(String(url));return {success:true,data:{rows:[closingRow()],total:1,has_more:false}};}});
 h.override('@/lib/finance-estimate-csv',{downloadEstimateCsv:(rows,filename)=>{saved={rows,filename};}});
 const Component=h.load('fleet-release/components/intelligence/ClosingSocReport.tsx').ClosingSocReport;let ui;
 try{await act(async()=>{ui=render(React.createElement(Component,{data:closingFixture(),vehicleId:'fixture-v'}));});assert.equal(reads.length,0);
 await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Open closing low SOC vehicles'})));
 assert.match(reads[0],/fleet\/dataset\/closing-battery\?/);assert.match(reads[0],/vehicle_id=fixture-v/);assert.match(reads[0],/band=low/);
 const detail=ui.getByRole('region',{name:'Closing vehicle breakdown'});assert.match(detail.textContent,/0 %/);assert.match(detail.textContent,/Driver not recorded/);assert.match(within(detail).getByRole('link',{name:'Vehicle scorecard'}).getAttribute('href'),/scorecards\?vehicle=fixture-v/);
 await act(async()=>fireEvent.click(within(detail).getByRole('button',{name:'Download closing battery CSV'})));assert.equal(saved.rows[1][3],0);assert.equal(saved.rows[1][6],0);assert.equal(saved.rows[1][7],'provider_recorded');assert.equal(saved.rows[1][8],'estimated');
 await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Open 2026-12-05 high SOC vehicles'})));assert.match(reads.at(-1),/report_date=2026-12-05&band=high/);
 assert.equal(ui.queryByText('Average SOC',{exact:true}),null);
 }finally{cleanup();h.remove();}
});

test('late closing breakdown responses cannot replace another selected date',async()=>{
 const h=harness('/reports');const pending=[];h.override('@/lib/api',{fetcher:url=>new Promise(resolve=>pending.push({url:String(url),resolve}))});
 const Component=h.load('fleet-release/components/intelligence/ClosingSocReport.tsx').ClosingSocReport;let ui;
 try{await act(async()=>{ui=render(React.createElement(Component,{data:closingFixture()}));});await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Open closing low SOC vehicles'})));
 await act(async()=>fireEvent.change(ui.getByLabelText('Closing breakdown date'),{target:{value:'2026-12-05'}}));assert.equal(pending.length,2);
 await act(async()=>pending[1].resolve({success:true,data:{rows:[{...closingRow(),vehicle:'CURRENT-VEHICLE'}],total:1}}));await act(async()=>pending[0].resolve({success:true,data:{rows:[{...closingRow(),vehicle:'OLD-SECRET'}],total:1}}));
 const detail=ui.getByRole('region',{name:'Closing vehicle breakdown'});assert.match(detail.textContent,/CURRENT-VEHICLE/);assert.doesNotMatch(detail.textContent,/OLD-SECRET/);
 }finally{cleanup();h.remove();}
});

test('scorecards retain scroll and sticky labels, mark Harsh red, and display source-backed varying factors',async()=>{
 const h=harness('/scorecards');h.override('@/fleet-release/components/ui/Badge',h.load('fleet-release/components/ui/Badge.tsx'));
 const first={id:'a',driver_code:'A',full_name:'Vehicle A',style_label:'Harsh',demo_only:true,personal_factor:1.12,avg_regen_ratio:.1,avg_throttle_variance:.4,avg_current_30m:5,avg_speed_30m:20,driving_score:{value:50,components:[]},personal_factor_evidence:{classification:'estimated',start:'2026-12-01',end:'2026-12-06',moving_minutes:60,distance_km:20,contributing_records:50,formula:'Matching movement minutes / reference minutes',source:'Accepted source intervals',limitation:'Not a learned driver calibration'}};
 h.api.drivers.list=async()=>({success:true,data:[first,{...first,id:'b',full_name:'Vehicle B',personal_factor:1.45}]});
 const Page=h.load('fleet-release/app/(dashboard)/scorecards/page.tsx').default;let ui;
 try{await act(async()=>{ui=render(React.createElement(Page));});const table=ui.getByRole('region',{name:'Scrollable driver scorecards'});assert.match(table.className,/max-h-\[65vh\]/);assert.equal(table.tabIndex,0);assert.match(table.querySelector('thead').className,/sticky top-0/);assert.match(table.querySelector('.status-badge').className,/text-accent-red/);assert.match(table.textContent,/1.120×/);assert.match(table.textContent,/1.450×/);
 await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Vehicle B'})));assert.match(ui.getAllByText('Personal Factor',{exact:true}).at(-1).parentElement.textContent,/1.450×/);assert.match(ui.getByText('Personal factor calculation').parentElement.textContent,/Accepted source intervals/);
 h.api.drivers.list=async()=>new Promise(()=>{});h.changeSession();await act(async()=>ui.rerender(React.createElement(Page)));assert.doesNotMatch(ui.container.textContent,/Vehicle A|Vehicle B/);
 }finally{cleanup();h.remove();}
});

test('daily coverage explains unavailable outcomes and separates message events from modelled charging',async()=>{
 const h=harness('/impact');const Component=h.load('fleet-release/components/intelligence/ImpactEvidenceSummary.tsx').ImpactEvidenceSummary;let ui;
 try{await act(async()=>{ui=render(React.createElement(Component,{metrics:durationFixture(),scopeLabel:'Selected vehicle',recommendations:{summary:{generated:3,sent:1,acknowledged:0,delivered:null,acted_on:null,example_records:2},period:{start:'2026-12-06',end:'2026-12-06'},classification:'application_action',source:'nudge_events',method:'State dates in IST',limitation:'No acknowledgement does not establish ignored messages'}}));});const region=ui.getByRole('region',{name:'Daily evidence coverage'});assert.match(region.textContent,/Send result records1/);assert.match(region.textContent,/Delivery receiptsUnavailable/);assert.match(region.textContent,/Evidence coverage/);assert.doesNotMatch(region.textContent,/Wait captured|Useful charging|Useful top-ups/);assert.match(region.textContent,/separate from modelled top-ups/);
 }finally{cleanup();h.remove();}
});

test('an unknown scorecard link never selects an unrelated driver',async()=>{
 const h=harness('/scorecards');const previous=window.location.href;window.history.replaceState({},'','/scorecards?driver=not-in-current-fleet');
 h.api.drivers.list=async()=>({success:true,data:[{id:'known',driver_code:'Known',full_name:'Known vehicle',demo_only:true,style_label:'Not scored',personal_factor:null}]});
 const Page=h.load('fleet-release/app/(dashboard)/scorecards/page.tsx').default;let ui;
 try{await act(async()=>{ui=render(React.createElement(Page));});assert.match(ui.container.textContent,/No scorecard matches this link in your current fleet/);assert.equal(ui.queryByText('Personal factor calculation'),null);
 }finally{window.history.replaceState({},'',previous);cleanup();h.remove();}
});

test('changing the dataset driver aligns its vehicle and retires the previous SOC override',async()=>{
 const data=structuredClone(seed);const second=structuredClone(data.vehicles[0]);second.vehicle_id='fixture-second';second.source_vehicle='SECOND';data.vehicles.push(second);
 const h=harness('/routes',data);let request;h.api.routes.roadPlan=async body=>{request=body;return {success:true,data:{...roadPlanFixture(),vehicle_id:body.vehicle_id}};};
 const Page=h.load('fleet-release/app/(dashboard)/routes/page.tsx').default;
 try{let ui;await act(async()=>{ui=render(React.createElement(Page));});fireEvent.change(ui.getByLabelText('SOC Start (%)'),{target:{value:'0'}});await act(async()=>fireEvent.change(ui.getByLabelText('Driver',{exact:true}),{target:{value:'fixture-second'}}));assert.equal(ui.getByLabelText('Vehicle',{exact:true}).value,'fixture-second');await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Score',exact:true})));assert.equal(request.vehicle_id,'fixture-second');assert.equal(request.soc_start,null);
 }finally{cleanup();h.remove();}
});

test('Route Intel sends changed endpoints and arrival inputs to real road endpoint without seed substitution',async()=>{
 const h=harness('/routes');let body;h.api.routes.roadPlan=async request=>{body=request;return {success:true,data:roadPlanFixture()};};
 const Page=h.load('fleet-release/app/(dashboard)/routes/page.tsx').default;let ui;
 try{await act(async()=>{ui=render(React.createElement(Page));});fireEvent.change(ui.getByLabelText('Arrival deadline'),{target:{value:'2026-12-13T16:00'}});fireEvent.change(ui.getByLabelText('Arrival buffer'),{target:{value:'12'}});await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Score',exact:true})));
  assert.equal(body.arrival_at,'2026-12-13T16:00:00+05:30');assert.equal(body.buffer_minutes,12);assert.equal(body.vehicle_id,'fixture-v');assert.ok(body.origin&&body.destination);assert.equal(body.soc_start,null);
  assert.match(ui.container.textContent,/Road option 1/);assert.match(ui.container.textContent,/OSRM/);assert.doesNotMatch(ui.container.textContent,/Scenario start|Estimated work allocations/);
 }finally{cleanup();h.remove();}
});


function alertSeed(){
 const input=structuredClone(seed);input.alerts=[
  {id:'source-low',vehicle_id:'fixture-v',vehicle_code:'fixture-source',oem:'montra',title:'Low battery in latest available observation',alert_type:'low_soc',message:'Battery percentage is 0.00%, below 25.00%.',source_time:'2026-12-06T08:07:49Z',known_at:'2026-12-12T11:39:19Z',time_basis:'source_observation',evidence_type:'provider_recorded',severity:'high',is_resolved:false,created_at:null,resolution_kind:'session_dismissal',metrics:{soc_pct:0,review_below_pct:25},suggested_action:'Obtain a fresh reading before allocating work.',reason:'Latest qualified SOC is below the review threshold.'},
  {id:'source-check',vehicle_id:'other-v',vehicle_code:'other-source',oem:'piaggio',title:'Distance counter reversal',alert_type:'source_quality',message:'Counter reversal excluded from distance.',source_time:'2026-12-06T05:13:21Z',last_observation:'2026-12-06T06:13:21Z',evidence_type:'calculated',severity:'review',is_resolved:false,created_at:null,resolution_kind:'session_dismissal',metrics:{flagged_checks:2},suggested_action:'Review provider counter resets.'},
  {id:'plan',vehicle_id:'fixture-v',vehicle_code:'fixture-source',title:'Estimated closing battery needs a charging plan',alert_type:'battery_plan',message:'Estimated inventory is below the planning threshold.',time_basis:'planning_day',planning_date:'2026-12-06',evidence_type:'estimated',is_resolved:false,created_at:null,resolution_kind:'session_dismissal',metrics:{estimated_soc_pct:12.5}},
  {id:'missing',vehicle_id:'fixture-v',vehicle_code:'fixture-source',title:'Source evidence needs verification',alert_type:'source_coverage',message:'Source data unavailable.',time_basis:'source_period',evidence_type:'unavailable',is_resolved:false,created_at:null,resolution_kind:'session_dismissal',selection_period:{start:'2026-12-05',end:'2026-12-06'},metrics:{}}
 ];return input;
}

test('alerts use source details and distinct IST times; unknown and daily estimates do not become six pm incidents',async()=>{
 const h=harness('/alerts',alertSeed());try{const Page=h.load('fleet-release/app/(dashboard)/alerts/page.tsx').default;let ui;await act(async()=>{ui=render(React.createElement(Page));});
 assert.match(ui.container.textContent,/13:37:49 IST/);assert.match(ui.container.textContent,/10:43:21 IST/);assert.match(ui.container.textContent,/Planning date: 2026-12-06 · no event time recorded/);assert.ok(!ui.container.textContent.includes('18:00:00'));
 assert.ok(ui.getByText('Obtain a fresh reading before allocating work.'));const details=within(ui.getByRole('article',{name:'fixture-source Low battery in latest available observation'}));assert.equal(details.getByText('0').textContent,'0');assert.match(details.getByText(/Evidence processed:/).textContent,/not a new vehicle observation/);
 await act(async()=>fireEvent.change(ui.getByLabelText('Alert vehicle'),{target:{value:'fixture-v'}}));assert.equal(ui.queryByRole('article',{name:/other-source/}),null);
 await act(async()=>fireEvent.change(ui.getByLabelText('Alert evidence'),{target:{value:'estimated'}}));assert.equal(ui.getAllByRole('article').length,1);assert.match(ui.getByRole('article').textContent,/Planning date/);
 await act(async()=>fireEvent.change(ui.getByLabelText('Alert evidence'),{target:{value:'unavailable'}}));assert.match(ui.getByRole('article').textContent,/event time unavailable/);
 }finally{h.remove();}
});

test('dataset alert dismissal stays in session and cannot claim a physical fault resolved',async()=>{
 const h=harness('/alerts',alertSeed());try{const Page=h.load('fleet-release/app/(dashboard)/alerts/page.tsx').default;let ui;await act(async()=>{ui=render(React.createElement(Page));});await act(async()=>fireEvent.click(ui.getAllByRole('button',{name:'Dismiss review for this session'})[0]));assert.equal(ui.getAllByRole('article').length,3);
 await act(async()=>fireEvent.click(ui.getByLabelText('Include dismissed / resolved')));assert.equal(ui.getAllByRole('article').length,4);assert.ok(ui.getByText('Dismissed for this session'));
 const r=await h.api.alerts.list();assert.ok(r.data.find(row=>row.id==='source-low').is_resolved);h.changeSession();assert.equal((await h.api.alerts.list()).status,403);
 }finally{h.remove();}
});

test('missing source alert projection never falls back to one invented warning per vehicle',async()=>{
 const input=structuredClone(seed);delete input.alerts;const h=harness('/alerts',input);try{const reply=await h.api.alerts.list();assert.deepEqual(reply.data,[]);}finally{h.remove();}
});


test('persisted alert controls show failures, prevent duplicate resolution and preserve the actual application status',async()=>{
 const input=alertSeed();input.alerts=[{...input.alerts[0],alert_type:'driver_risk',created_at:'2026-12-06T08:11:01Z'}];delete input.alerts[0].resolution_kind;delete input.alerts[0].source_time;delete input.alerts[0].evidence_type;delete input.alerts[0].severity;
 const h=harness('/alerts',input);try{let count=0,finish;h.api.alerts.resolve=()=>{count++;return count===1?Promise.resolve({success:false,error:'Review update failed'}):new Promise(resolve=>{finish=resolve;});};const Page=h.load('fleet-release/app/(dashboard)/alerts/page.tsx').default;let ui;await act(async()=>{ui=render(React.createElement(Page));});
 assert.match(ui.getByRole('article').textContent,/Application alert created:/);assert.ok(ui.getByText('High — application alert'));
 await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Mark as Resolved'})));assert.match(ui.getByRole('alert').textContent,/Review update failed/);
 await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Mark as Resolved'})));const pending=ui.getByRole('button',{name:'Mark as Resolved'});assert.ok(pending.disabled);await act(async()=>fireEvent.click(pending));assert.equal(count,2);
 await act(async()=>finish({success:true,data:{}}));assert.equal(ui.queryByRole('article'),null);await act(async()=>fireEvent.click(ui.getByLabelText('Include dismissed / resolved')));assert.ok(ui.getByText('Resolved',{exact:true}));
 }finally{h.remove();}
});


test('charging issue mock is red, explicitly separate from faults, follows the vehicle and uses its own nearest station',async()=>{
 const input=alertSeed();input.vehicles.push({...structuredClone(input.vehicles[0]),vehicle_id:'other-v',source_vehicle:'other-source',vehicle_code:'other-source',oem:'piaggio'});
 const context=(vehicle,name,distance)=>({status:'candidate',radius_m:25000,distance_m:distance,reason:'Closest listed candidate',position:{vehicle_id:vehicle,observed_at:'2026-12-06T08:21:03Z',geographic_meaning:'unconfirmed'},station:{id:name,name,source_url:'https://openchargemap.org/site/poi/details/123',connections:[]},catalog:{source:'Test catalogue',checked_on:'2026-12-12'}});
 input.alerts[0].nearest_charger_context=context('fixture-v','West listed station',0);input.alerts[1].nearest_charger_context=context('other-v','East listed station',1725);
 const h=harness('/alerts',input);try{const Page=h.load('fleet-release/app/(dashboard)/alerts/page.tsx').default;let ui;await act(async()=>{ui=render(React.createElement(Page));});
 let mock=ui.getByRole('complementary',{name:'Charging issue example'});assert.match(mock.className,/border-accent-red/);assert.match(mock.textContent,/not a reported fault/);assert.match(mock.textContent,/Charging issue — please check the vehicle immediately/);assert.match(mock.textContent,/West listed station/);assert.match(mock.textContent,/0.00 km/);assert.equal(ui.getAllByRole('article').length,4);assert.ok(ui.getByText(/4 matching alerts/));
 await act(async()=>fireEvent.change(ui.getByLabelText('Alert vehicle'),{target:{value:'other-v'}}));mock=ui.getByRole('complementary',{name:'Charging issue example'});assert.match(mock.textContent,/other-source/);assert.match(mock.textContent,/East listed station/);assert.match(mock.textContent,/1.73 km/);assert.ok(!mock.textContent.includes('West listed station'));
 await act(async()=>fireEvent.click(within(mock).getByRole('button',{name:'Dismiss example'})));assert.equal(ui.queryByRole('complementary',{name:'Charging issue example'}),null);assert.equal(ui.getAllByRole('article').length,1);
 const rows=await h.api.alerts.list();assert.equal(rows.data.length,4);assert.ok(rows.data.every(row=>!row.is_resolved));
 }finally{h.remove();}
});


function providerSignalFixture(value,unit='°C',label='Battery temperature'){
 return {label,unit,value,status:value==null?'needs_verification':'provider_recorded',reason:value==null?'No valid source value was supplied.':'Qualified source entry.',observed_at:'2026-12-06T18:20:01Z',packet_at:'2026-12-06T18:20:02Z',ingested_at:'2026-12-06T18:21:02Z',raw_value:value,source_field:'battery_temperature',source_clock:'measurement_time',qualified_values:value==null?0:10,period_min:value,period_max:value,unit_basis:'Adapter interpretation; provider confirmation required',unit_confidence:'assumed'};
}
function providerQualityFixture(temp){return {status:'available',evidence_cutoff:'2026-12-06T18:30:00Z',known_at:'2026-12-12T11:39:19Z',source_revision:'bound-source',source_samples:10,latest_packet_at:'2026-12-06T18:20:02Z',position:null,signals:{temp_max:providerSignalFixture(temp),soc:providerSignalFixture(0,'%','SOC'),battery_voltage:providerSignalFixture(82.2,'V','Voltage'),current:providerSignalFixture(-1.7,'A','Current'),soh:providerSignalFixture(null,'%','Battery health'),speed:providerSignalFixture(0,'km/h','Speed')}};}

test('Data Quality uses provider values and individual clocks, without reading the planning telemetry adapter',async()=>{
 const input=structuredClone(seed);input.vehicles[0].source_signals=providerQualityFixture(24.8);input.signal_quality_summary={vehicles:1,gps:0,battery:1,soc:1,temperature:1,needs_review:1,low_soc:1,source_samples:10,known_source_samples:10,unknown_sample_vehicles:0};
 const h=harness('/data-quality',input);try{const Page=h.load('fleet-release/app/(dashboard)/data-quality/page.tsx').default;let ui;await act(async()=>{ui=render(React.createElement(Page));});assert.equal(h.calls(),0);assert.match(ui.container.textContent,/24.8 °C/);assert.match(ui.container.textContent,/82.2 V/);assert.match(ui.container.textContent,/-1.7 A/);assert.match(ui.container.textContent,/0 %/);assert.match(ui.container.textContent,/23:50:01 IST/);assert.ok(!/Seeded|seeded|30.0C|95 %|72 V/.test(ui.container.textContent));
 assert.match(ui.getByLabelText('Scrollable provider readings table').className,/overflow-auto/);assert.equal(ui.getByLabelText('Scrollable provider readings table').querySelector('thead').className.includes('sticky'),true);
 await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Open source readings for fixture-source'})));const details=ui.getByRole('region',{name:'Source readings for fixture-source'});assert.equal(document.activeElement,details);assert.match(details.textContent,/battery_temperature/);assert.match(details.textContent,/measurement_time/);assert.match(details.textContent,/Unit confidence: assumed/);assert.match(details.textContent,/Processing time does not refresh/);
 }finally{h.remove();}
});

test('Data Quality keeps missing or rejected source temperatures unknown even when the planning adapter supplies 30',async()=>{
 const input=structuredClone(seed);input.vehicles[0].source_signals=providerQualityFixture(null);input.vehicles[0].source_signals.signals.temp_max.raw_value=34;input.vehicles[0].source_signals.signals.temp_max.reason='The measurement timestamp is stale relative to its packet.';
 const h=harness('/data-quality',input);try{const Page=h.load('fleet-release/app/(dashboard)/data-quality/page.tsx').default;let ui;await act(async()=>{ui=render(React.createElement(Page));});assert.ok(!ui.container.textContent.includes('30.0'));assert.match(ui.container.textContent,/Needs verification/);assert.match(ui.container.textContent,/Raw source value: 34/);
 await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Open source readings for fixture-source'})));const details=ui.getByRole('article',{name:'Temperature source details'});assert.match(details.textContent,/Raw source value \(not a qualified reading\): 34/);assert.match(details.textContent,/timestamp is stale/);
 const Component=h.load('fleet-release/components/fleet/ProviderDataQuality.tsx').ProviderDataQuality;const next=structuredClone(input);next.vehicles[0].source_signals=providerQualityFixture(0);await act(async()=>ui.rerender(React.createElement(Component,{data:next})));assert.match(ui.container.textContent,/0.0 °C/);
 }finally{h.remove();}
});


test('source date-only labels do not acquire an invented observation time',async()=>{
 const h=harness('/data-quality');try{const Component=h.load('components/activity/ActivityEvidence.tsx').SourceDetails;let ui;await act(async()=>{ui=render(React.createElement(Component,{period:{start:'2026-10-25',end:'2026-12-06T18:30:00Z'}}));});assert.match(ui.container.textContent,/25\/10\/2026/);assert.ok(!ui.container.textContent.includes('5:30'));}finally{h.remove();}
});


test('Data Quality odometer coverage labels indexed dates/samples and keeps stuck zero counters separate from GPS distance',async()=>{
 const input=structuredClone(seed);input.vehicles[0].observed_km='76.20';input.vehicles[0].source_signals=providerQualityFixture(24.8);
 input.vehicles[0].source_signals.odometer={status:'review',selected_days:2,days_with_readings:2,day_coverage_pct:100,present_samples:20,indexed_samples:20,reading_coverage_pct:100,flagged_days:2,unknown_index_days:0,counter_min:0,counter_max:0,source_field:'odometer',source_clock:'event_time',raw_unit:'km',unit_basis:'User-authorized km interpretation',unit_confidence:'assumed',issues:['Counter unchanged during movement.'],note:'GPS-derived distance is not odometer evidence.'};
 input.signal_quality_summary={vehicles:1,gps:1,battery:1,soc:1,temperature:1,needs_review:1,low_soc:0,source_samples:20,known_source_samples:20,unknown_sample_vehicles:0,odometer:1,odometer_review:1,odometer_day_coverage_pct:100};
 const h=harness('/data-quality',input);try{const Page=h.load('fleet-release/app/(dashboard)/data-quality/page.tsx').default;let ui;await act(async()=>{ui=render(React.createElement(Page));});assert.ok(ui.getByRole('columnheader',{name:'Odometer coverage'}));const cell=ui.container.querySelector('[data-odometer-coverage]');assert.match(cell.textContent,/100% of dates/);assert.match(cell.textContent,/2 \/ 2 dates/);assert.match(cell.textContent,/20 \/ 20 indexed counter samples/);assert.match(cell.textContent,/2 flagged source dates/);
 await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Open source readings for fixture-source'})));const details=ui.getByRole('article',{name:'Odometer coverage source details'});assert.match(details.textContent,/0–0/);assert.match(details.textContent,/not travel distance/);assert.match(details.textContent,/Counter unchanged during movement/);assert.match(details.textContent,/GPS-derived distance is not odometer evidence/);
 }finally{h.remove();}
});


test('shared Fleet temperatures use dated provider values without filling other days or replacing a recorded zero',async()=>{
 const input=structuredClone(seed);const vehicle=input.vehicles[0];vehicle.source_signals=providerQualityFixture(24.8);
 vehicle.days=[{...structuredClone(vehicle.days.at(-1)),date:'2026-12-05'},{...structuredClone(vehicle.days.at(-1)),date:'2026-12-06'}];
 const before=structuredClone(input);const h=harness('/data-quality',input);
 try{
  const result=await h.workspace.read('/vehicles/fixture-v');assert.equal(result.data.latest_telemetry.temp_max,24.8);assert.equal(result.data.latest_telemetry.temperature_observed_at,'2026-12-06T18:20:01Z');assert.equal(result.data.latest_telemetry.temperature_evidence,'provider_recorded');
  const history=await h.workspace.read('/vehicles/fixture-v/telemetry');assert.equal(history.data.find(r=>r.recorded_at.startsWith('2026-12-05')).temp_max,null);assert.equal(history.data.find(r=>r.recorded_at.startsWith('2026-12-06')).temp_max,24.8);assert.deepEqual(input,before);
 }finally{h.remove();}
 for(const value of [0,null]){const next=structuredClone(input);next.vehicles[0].source_signals=providerQualityFixture(value);const scoped=harness('/data-quality',next);try{const r=await scoped.workspace.read('/vehicles/fixture-v');assert.equal(r.data.latest_telemetry.temp_max,value);}finally{scoped.remove();}}
});

test('Data Quality exposes changing source temperature ranges without modifying current readings',async()=>{
 const input=structuredClone(seed);input.vehicles[0].source_signals=providerQualityFixture(24.8);input.vehicles[0].source_signals.signals.temp_max.period_min=21.2;input.vehicles[0].source_signals.signals.temp_max.period_max=36.7;
 const h=harness('/data-quality',input);try{const Page=h.load('fleet-release/app/(dashboard)/data-quality/page.tsx').default;let ui;await act(async()=>{ui=render(React.createElement(Page));});assert.match(ui.container.textContent,/24.8 °C/);assert.match(ui.container.textContent,/Selected-period range: 21.2–36.7 °C/);assert.match(ui.container.textContent,/23:50:01 IST/);}finally{h.remove();}
});

test('SOH uses a qualified vehicle-specific percentage, including zero', () => {
 const h = harness('/fleet');
 try {
   const {sohLabel} = h.load('fleet-release/components/fleet/FleetBatteryHealth.tsx');
   const signal = {status:'provider_recorded',unit:'%',value:96.82};
   const vehicle = overrides => ({source_signals:{signals:{soh:{...signal,...overrides}}}});
   assert.equal(sohLabel(vehicle({})), '96.82%');
   assert.equal(sohLabel(vehicle({value:0})), '0%');
   assert.equal(sohLabel(vehicle({value:100})), '100%');
   for (const invalid of [{value:null},{value:-1},{value:101},{unit:'V'},{status:'needs_verification'}]) {
     assert.equal(sohLabel(vehicle(invalid)), 'Unavailable');
   }
   assert.equal(sohLabel({latest_telemetry:{soh:95}}), 'Unavailable');
 } finally {h.remove();}
});

test('vehicle alerts keep the latest provider SOH time separate from the alert time', async () => {
 const input=alertSeed();
 const signal=providerSignalFixture(96.82,'%','Battery health');
 input.vehicles[0].source_signals=providerQualityFixture(24.8);
 input.vehicles[0].source_signals.signals.soh=signal;
 const h=harness('/alerts',input);
 try {
   const Page=h.load('fleet-release/app/(dashboard)/alerts/page.tsx').default;
   let ui;
   await act(async()=>{ui=render(React.createElement(Page));});
   const original=ui.getByRole('article',{name:'fixture-source Low battery in latest available observation'});
   assert.match(original.textContent,/Source time: .*13:37:49 IST/);
   assert.match(original.textContent,/Latest provider SOH in selected period 96\.82%/);
   const reading=original.querySelector('time');
   assert.equal(reading.dateTime,signal.observed_at);
   assert.match(reading.textContent,/23:50:01 IST/);
   const other=ui.getByRole('article',{name:'other-source Distance counter reversal'});
   assert.match(other.textContent,/Latest provider SOH in selected period Unavailable/);
   assert.match(other.textContent,/SOH reading time unavailable/);
   assert.equal(other.querySelector('time'),null);
 } finally {h.remove();}
});

test('an alert with a valid zero SOH does not borrow a packet or alert time', async () => {
 const input=alertSeed();
 input.vehicles[0].source_signals=providerQualityFixture(24.8);
 input.vehicles[0].source_signals.signals.soh={...providerSignalFixture(0,'%','Battery health'),observed_at:'invalid'};
 const h=harness('/alerts',input);
 try {
   const Page=h.load('fleet-release/app/(dashboard)/alerts/page.tsx').default;
   let ui;
   await act(async()=>{ui=render(React.createElement(Page));});
   const alert=ui.getByRole('article',{name:'fixture-source Low battery in latest available observation'});
   assert.match(alert.textContent,/Latest provider SOH in selected period 0%/);
   assert.match(alert.textContent,/SOH reading time unavailable/);
   assert.equal(alert.querySelector('time'),null);
 } finally {h.remove();}
});

test('Euler flags open evidence for the selected vehicle and comparison date',async()=>{
 const h=harness('/fleet');
 try {
  const {EulerComparison,reviewSlots}=h.load('fleet-release/components/fleet/EulerComparison.tsx');
  const day=(drop,minutes=45)=>({packets:43,readings:40,areas:[],route_pairs:[],slots:[[9,40,minutes,3,12,drop,3]]});
  assert.equal(reviewSlots(day(6),day(3))[0].flag,true);
  assert.equal(reviewSlots(day(6,5),day(3))[0].comparable,false);
  assert.equal(reviewSlots(day(6),undefined)[0].flag,false);
  const view=render(React.createElement(EulerComparison,{vehicles:[{vehicle_id:'v',source_vehicle:'ckiv000000405',oem:'euler',days:[],history_days:[],euler_comparison:{'2026-12-06':day(6),'2026-11-29':day(3)}}]}));
  const flag=view.getByText(/Higher drain/);
  flag.click();
  assert(flag.parentElement.open);
  assert.match(flag.parentElement.textContent,/SOC drop/);
  assert.match(flag.parentElement.textContent,/Change 1 pp\/km/);
  view.unmount();
 }finally{h.remove();}
});

test('real Euler archive comparison resolves every plotted window to its own source day',()=>{
 const h=harness('/fleet');
 try{
   const {reviewSlots}=h.load('fleet-release/components/fleet/EulerComparison.tsx');
   const data=JSON.parse(readFileSync(path.join(root,'../backend/app/data/euler_comparison_v1.json'),'utf8'));
   let flags=0,checked=0;
   for(const days of Object.values(data.vehicles))for(const [date,day] of Object.entries(days)){
     for(const lookback of [0,1,7]){
       const baseline=new Date(Date.parse(date+'T00:00:00Z')-lookback*86400000).toISOString().slice(0,10);
       const offset=lookback===0?12:0;
       for(const entry of reviewSlots(day,days[baseline],offset)){
         checked++;
         assert.equal(entry.prev,days[baseline]?.slots.find(r=>r[0]===entry.slot[0]-offset));
         if(entry.flag){flags++;assert(entry.now-entry.before>=0.5);assert(entry.slot[2]>=35&&entry.prev[2]>=35);}
       }
     }
   }
   assert(checked>5000 && flags>0);
 }finally{h.remove();}
});
