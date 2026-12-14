import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import React,{act} from 'react';
import * as jsxRuntime from 'react/jsx-runtime';
import {JSDOM} from 'jsdom';
import ts from 'typescript';
const dom=new JSDOM('<html><body></body></html>',{url:'https://fleet.example/vehicle/v1'});
globalThis.window=dom.window;globalThis.document=dom.window.document;globalThis.IS_REACT_ACT_ENVIRONMENT=true;
Object.defineProperty(globalThis,'navigator',{value:dom.window.navigator,configurable:true});
const {render,cleanup,fireEvent}=await import('@testing-library/react');
test.afterEach(cleanup);test.after(()=>dom.window.close());
function load(name,modules){const out={};const source=ts.transpileModule(readFileSync(new URL('../'+name,import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.ReactJSX,target:ts.ScriptTarget.ES2022,esModuleInterop:true}}).outputText;new Function('exports','require',source)(out,id=>id==='react/jsx-runtime'?jsxRuntime:modules[id]);return out;}
function planner(path){let destination;const vehicles=[{vehicle_id:'v1',vehicle_code:'ONE'},{vehicle_id:'v2',vehicle_code:'TWO'}];const props=[];const modules={react:React,'next/navigation':{usePathname:()=>path,useRouter:()=>({push:value=>destination=value})},'@/fleet-release/components/FleetAuthBridge':{useAuth:()=>({user:{role:'trickee_admin'}})},'../vehicle/NextDayForecast':{NextDayForecast:p=>React.createElement('p',null,'Next day for '+p.vehicleId)},'./FleetWorkspaceBoundary':{useFleetWorkspace:()=>({data:{vehicles,end:'2026-12-06'}})},'@/components/finance/SocEnergyPlanning':{SocEnergyPlanning:p=>{props.push(p);return React.createElement('p',null,'Trip budget '+p.vehicleId);}},'@/components/finance/SocForecast':{SocForecastCard:p=>React.createElement('p',null,'Model for '+p.vehicleId)}};const Component=load('fleet-release/components/fleet/FleetEnergyPlanning.tsx',modules).FleetEnergyPlanning;return {Component,props,destination:()=>destination};}
test('Fleet forecast selection navigates the vehicle route and keeps the entered trip distance',()=>{const h=planner('/vehicle/v1');const view=render(React.createElement(h.Component));fireEvent.change(view.getByLabelText('Trip distance (km)'),{target:{value:'25'}});fireEvent.change(view.getByRole('combobox'),{target:{value:'v2'}});assert.equal(h.destination(),'/vehicle/v2');assert.equal(h.props.at(-1).routeKm,25);});
test('Fleet route comparisons change selection locally and render the same selected model',()=>{const h=planner('/routes');const view=render(React.createElement(h.Component));fireEvent.change(view.getByRole('combobox'),{target:{value:'v2'}});assert.equal(h.destination(),undefined);assert.equal(h.props.at(-1).vehicleId,'v2');});
test('Fleet vehicle forecast mounts the model reader alongside the dated trip budget',()=>{const h=planner('/vehicle/v1');const view=render(React.createElement(h.Component));assert.ok(view.getByText('Model for v1'));assert.ok(view.getByText('Trip budget v1'));assert.ok(view.getByText('Next day for v1'));});

function analysisCard(showAnalysis,evaluation){
 const requests=[],downloads=[];
 const policy={status:'ok',predicted_soc:60,consumption_pp:1,model_version:'model',checksum:'checksum'};
 const forecast={forecasts:[{forecast_id:'original',mode:'archived_replay',issued_at:'2026-11-29T10:00:00Z',target_at:'2026-11-29T10:05:00Z',observed_start_soc:61,lead:policy,shadow:{...policy,predicted_soc:59},profile:{}}],measurements:[]};
 const metrics={fleet_weighted:{n:1},oem_macro:{},rows:[],timeline:[],uncertainty:{},denominators:{},retrospective_or_synthetic:true};
 const modules={react:React,'@/hooks/useFinanceRead':{useFinanceRead:path=>{requests.push(path);return {data:path.includes('/metrics?')?(evaluation||metrics):forecast};}},'./FinanceWorkspace':{useFinance:()=>({partnerId:'',revision:0})},'./dealer':{Metric:({label,value})=>React.createElement('p',null,label+' '+value),Disclosure:({title,children})=>React.createElement('section',{'aria-label':title},children),DataChart:()=>React.createElement('p',null,'Forecast chart')},'@/lib/finance-estimate-csv':{downloadEstimateCsv:rows=>downloads.push(rows)}};
 const Card=load('components/finance/SocForecast.tsx',modules).SocForecastCard;
 const view=render(React.createElement(Card,{vehicleId:'v1',showAnalysis}));
 return {view,requests,downloads,Card};
}

test('Fleet retains authorized comparison, workspace evaluation and comparison CSV',()=>{
 const {view,requests,downloads}=analysisCard(true);
 assert.ok(requests.includes('/soc5/vehicles/v1/metrics?mode=archived_replay'));
 assert.match(view.getByText(/Evaluation covers this vehicle/).textContent,/not only the selected vehicle/);
 fireEvent.click(view.getByRole('checkbox',{name:'Show pilot comparison'}));
 assert.ok(requests.includes('/soc5/vehicles/v1?comparison=true'));
 assert.ok(view.getByRole('region',{name:'Comparator model evidence'}));
 fireEvent.click(view.getByRole('button',{name:'Download forecast CSV'}));
 assert.ok(downloads[0].some(row=>row.includes('Guarded target SOC')));
});

test('ordinary Fleet reads do not expose admin comparison or evaluation',()=>{
 const {view,requests}=analysisCard(false);
 assert.equal(view.queryByRole('checkbox',{name:'Show pilot comparison'}),null);
 assert.ok(requests.every(path=>!path.includes('/metrics?')));
 assert.ok(requests.includes('/soc5/vehicles/v1?comparison=false'));
});

test('withdrawing analysis permission stops comparison reads and hides its values',()=>{
 const {view,requests,Card}=analysisCard(true);
 fireEvent.click(view.getByRole('checkbox',{name:'Show pilot comparison'}));
 view.rerender(React.createElement(Card,{vehicleId:'v1',showAnalysis:false}));
 assert.equal(requests.at(-1),'/soc5/vehicles/v1?comparison=false');
 assert.equal(view.queryByText('Guarded pilot comparison'),null);
 assert.equal(view.queryByRole('checkbox',{name:'Show pilot comparison'}),null);
});
test('Fleet model card reads the authorized model endpoint and never disguises a fallback as ML',()=>{let path;const data={forecasts:[],measurements:[],reason:'Piaggio has no supported SOC model'};const modules={react:React,'./SocEnergyPlanning':{},'@/hooks/useFinanceRead':{useFinanceRead:p=>{path=p;return {data};}},'./FinanceWorkspace':{useFinance:()=>({partnerId:'',revision:0})},'./dealer':{},'@/lib/finance-estimate-csv':{}};const Card=load('components/finance/SocForecast.tsx',modules).SocForecastCard;const view=render(React.createElement(Card,{vehicleId:'v1'}));assert.match(path,/^\/soc5\/vehicles\/v1\?/);assert.ok(view.getByText('Piaggio has no supported SOC model'));assert.equal(view.queryByText('Forecast available'),null);});
test('model reads reach the real API while the ledger adapter owns other Fleet reads',()=>{let reads=0;const user={id:'u',role:'fleet_operator',fleet_id:'f'};const session=load('fleet-release/lib/fleet-workspace-session.ts',{'./fleet-insights':{},'@/lib/auth-storage':{readAuthSessionVersion:()=>1}});const remove=session.installFleetWorkspace({user,version:1,workspace:{read:()=>{reads++;return {success:true};}}});try{assert.equal(session.fleetWorkspaceRequest('/soc5/vehicles/v1?comparison=false',{},user),null);assert.equal(reads,0);session.fleetWorkspaceRequest('/vehicles/v1',{},user);assert.equal(reads,1);}finally{remove();}});

test('unavailable evaluation remains readable without inventing metrics',()=>{
 const {view}=analysisCard(true,{status:'disabled',reason:'Experimental forecasting is off'});
 assert.ok(view.getByText('Experimental forecasting is off'));
 assert.equal(view.queryByText('Scored forecasts undefined'),null);
});
