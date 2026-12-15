import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync,mkdtempSync} from 'node:fs';
import {tmpdir} from 'node:os';
import path from 'node:path';
import React,{act} from 'react';
import * as runtime from 'react/jsx-runtime';
import {JSDOM} from 'jsdom';
import ts from 'typescript';
const dom=new JSDOM('<html><body></body></html>',{url:'https://fleet.example/vehicle/v0'});
globalThis.window=dom.window;globalThis.document=dom.window.document;globalThis.IS_REACT_ACT_ENVIRONMENT=true;
Object.defineProperty(globalThis,'navigator',{value:dom.window.navigator,configurable:true});
const {render,cleanup,fireEvent}=await import('@testing-library/react');
const fixture=JSON.parse(readFileSync(new URL('./fixtures/journey-forecast.json',import.meta.url)));
test.afterEach(cleanup);test.after(()=>dom.window.close());
function load(file,modules={}){const out={};const code=ts.transpileModule(readFileSync(new URL('../'+file,import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.ReactJSX,target:ts.ScriptTarget.ES2022,esModuleInterop:true}}).outputText;new Function('exports','require',code)(out,id=>id==='react/jsx-runtime'?runtime:id==='react'?React:modules[id]);return out;}
function harness(){
 const requests=[];let auth={status:'authenticated',reauthorizing:false,user:{id:'u',role:'fleet_operator',fleet_id:'f'}};
 const csv=load('lib/finance-estimate-csv.ts');
 const modules={'@/lib/api':{fetcher:(url,options)=>new Promise(resolve=>requests.push({url,options,resolve}))},'../FleetAuthBridge':{useAuth:()=>auth},'@/lib/finance-estimate-csv':csv,
 '../intelligence/MapPicker':{MapPicker:props=>React.createElement('div',null,React.createElement('p',null,'Map and editable endpoints'),React.createElement('button',{onClick:()=>props.onDestinationChange({lat:21.22,lng:72.88,label:'Chosen destination'})},'Move destination'))},
 './BatteryCurve':{BatteryCurve:props=>React.createElement('div',{role:'img','aria-label':props.label,'data-points':JSON.stringify(props.points)}),batteryTime:at=>new Date(at).toISOString()}};
 const {JourneyForecast,journeyCsv}=load('fleet-release/components/vehicle/JourneyForecast.tsx',modules);
 function Wrapper({vehicleId='v0'}){const [opening,setOpening]=React.useState('');const [style,setStyle]=React.useState('history');return React.createElement(JourneyForecast,{vehicleId,start:'2026-11-01',end:'2026-12-06',planning:{opening,style,setOpening,setStyle}});}
 const view=render(React.createElement(Wrapper));
 return {view,requests,Wrapper,journeyCsv,withdraw(){auth={...auth,status:'anonymous',user:null};view.rerender(React.createElement(Wrapper));}};
}
async function ready(h){await act(async()=>h.requests[0].resolve({success:true,data:fixture.context}));await act(async()=>h.requests[1].resolve({success:true,data:fixture.preview}));}

test('journey starts with dataset context, meaningful estimated cards and one shared curve',async()=>{
 const h=harness();assert.match(h.requests[0].url,/journey\/context\?vehicle_id=v0/);await ready(h);
 assert.ok(h.view.getByRole('img',{name:'Journey SOC and arrival forecast'}));assert.ok(h.view.getByLabelText('Journey forecast summary'));
 assert.ok(h.view.getByText('Map and editable endpoints'));assert.match(h.view.container.textContent,/Estimated/);assert.doesNotMatch(h.view.container.textContent,/Unavailable|ensemble not available/i);
 const plotted=JSON.parse(h.view.getByRole('img').getAttribute('data-points'));assert.equal(plotted.at(-1).soc,fixture.preview.arrival_soc);
 assert.equal(h.view.getAllByRole('combobox').length,1,'Only driving-style selection lives inside this vehicle-scoped form');
});

test('changing inputs waits for Calculate and new scope cannot show a late old response',async()=>{
 const h=harness();await ready(h);
 fireEvent.change(h.view.getByLabelText('Journey starting SOC'),{target:{value:'0'}});assert.equal(h.requests.length,2);assert.equal(h.view.queryByRole('img'),null);
 await act(async()=>fireEvent.click(h.view.getByRole('button',{name:'Calculate journey'})));
 assert.match(h.requests[2].url,/opening_soc=0/);
 await act(async()=>h.requests[2].resolve({success:true,data:fixture.zero}));assert.equal(JSON.parse(h.view.getByRole('img').getAttribute('data-points')).at(-1).soc,0);
 fireEvent.click(h.view.getByRole('button',{name:'Move destination'}));await act(async()=>fireEvent.click(h.view.getByRole('button',{name:'Calculate journey'})));
 assert.match(h.requests[3].url,/destination_lat=21.22/);
 h.view.rerender(React.createElement(h.Wrapper,{vehicleId:'v1'}));assert.ok(h.requests[3].options.signal.aborted);
 await act(async()=>h.requests[3].resolve({success:true,data:fixture.preview}));assert.equal(h.view.queryByRole('img'),null);
});

test('planning controls pass driver style, IST departure and charging without frontend energy arithmetic',async()=>{
 const h=harness();await ready(h);fireEvent.change(h.view.getByLabelText('Journey driving style'),{target:{value:'harsh'}});
 fireEvent.change(h.view.getByLabelText('Journey departure time'),{target:{value:'2026-12-15T13:30'}});
 fireEvent.click(h.view.getByRole('checkbox',{name:'Include required charging before driving'}));
 await act(async()=>fireEvent.click(h.view.getByRole('button',{name:'Calculate journey'})));
 const query=new URL(h.requests[2].url,'https://fleet.example').searchParams;
 assert.equal(query.get('style'),'harsh');assert.equal(query.get('departure_at'),'2026-12-15T08:00:00.000Z');assert.equal(query.get('include_charging'),'true');
 await act(async()=>h.requests[2].resolve({success:true,data:fixture.charged}));assert.match(h.view.container.textContent,/63 minutes of charging/);
 assert.equal(JSON.parse(h.view.getByRole('img').getAttribute('data-points')).at(-1).soc,fixture.charged.arrival_soc);
});

test('permission withdrawal clears results and network failures are not replaced by fabricated values',async()=>{
 const h=harness();await ready(h);h.withdraw();assert.equal(h.view.queryByRole('img'),null);assert.equal(h.view.queryByLabelText('Journey forecast summary'),null);
 const other=harness();await act(async()=>other.requests[0].resolve({success:false,error:'Fleet access denied',status:403}));
 assert.ok(other.view.getByRole('alert').textContent.includes('Fleet access denied'));assert.equal(other.requests.length,1);
});

function parseCsv(text){const rows=[];let row=[],cell='',quoted=false;text=text.replace(/^\uFEFF/,'');for(let i=0;i<text.length;i++){const c=text[i];if(c==='"'){if(quoted&&text[i+1]==='"'){cell+='"';i++;}else quoted=!quoted;}else if(c===','&&!quoted){row.push(cell);cell='';}else if(c==='\n'&&!quoted){row.push(cell.replace(/\r$/,''));rows.push(row);row=[];cell='';}else cell+=c;}row.push(cell);rows.push(row);return rows;}
test('actual downloaded CSV parses and matches API amounts, ISO dates, SOC points and vehicle scope',async()=>{
 const h=harness();await ready(h);let blob,filename;
 const create=URL.createObjectURL,revoke=URL.revokeObjectURL,click=dom.window.HTMLAnchorElement.prototype.click;
 URL.createObjectURL=value=>{blob=value;return 'blob:journey-csv';};URL.revokeObjectURL=()=>{};dom.window.HTMLAnchorElement.prototype.click=function(){filename=this.download;};
 try{fireEvent.click(h.view.getByRole('button',{name:'Download journey CSV'}));const text=await blob.text();const file=path.join(mkdtempSync(path.join(tmpdir(),'journey-csv-')),filename);writeFileSync(file,text);const rows=parseCsv(readFileSync(file,'utf8'));const find=name=>rows.find(row=>row[0]===name)?.[1];
 assert.equal(filename,'trickee-journey-v0.csv');assert.equal(Number(find('Arrival SOC %')),fixture.preview.arrival_soc);assert.equal(find('Arrival ISO'),fixture.preview.arrival_at);
 assert.equal(Number(find('Charging wall kWh')),fixture.preview.charging.wall_kwh);assert.equal(find('Required battery kWh'),fixture.preview.energy_plan.journey_energy_kwh);
 assert.equal(find('Vehicle'),fixture.preview.vehicle.label);assert.equal(rows.at(-1)[0],new Date(fixture.preview.points.at(-1).time).toISOString());assert.equal(Number(rows.at(-1)[1]),fixture.preview.arrival_soc);
 assert.equal(find('Evidence'),'Estimated');assert.ok(rows.some(row=>row[0]==='opening_soc'&&row[2]==='estimated'));assert.equal(find('Vehicle ID'),'v0');assert.equal(rows.filter(row=>row[0]==='Vehicle ID').length,1);
 }finally{URL.createObjectURL=create;URL.revokeObjectURL=revoke;dom.window.HTMLAnchorElement.prototype.click=click;}
});
