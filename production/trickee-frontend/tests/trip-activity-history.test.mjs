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
const fixture=JSON.parse(readFileSync(new URL('./fixtures/trip-activity-history.json',import.meta.url)));
function load(file,modules={}){const out={};const code=ts.transpileModule(readFileSync(new URL('../'+file,import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.ReactJSX,target:ts.ScriptTarget.ES2022,esModuleInterop:true}}).outputText;new Function('exports','require',code)(out,id=>id==='react'?React:id==='react/jsx-runtime'?runtime:modules[id]);return out;}
function harness(){
 const calls=[];let auth={status:'authenticated',user:{id:'u',role:'fleet_operator',fleet_id:'f'}};
 const modules={'@/lib/api':{fetcher:(url,options)=>new Promise(resolve=>calls.push({url,options,resolve}))},'../FleetAuthBridge':{useAuth:()=>auth},'@/lib/finance-estimate-csv':load('lib/finance-estimate-csv.ts'),'./BatteryCurve':{batteryTime:at=>new Date(at).toISOString(),BatteryCurve:p=>React.createElement('div',{role:'img','aria-label':p.label,'data-points':JSON.stringify(p.points),'data-activities':p.activities.length})}};
 const {TripActivityHistory}=load('fleet-release/components/vehicle/TripActivityHistory.tsx',modules);
 const props={vehicleId:'v1',tripId:'trip-1',day:fixture.date};const view=render(React.createElement(TripActivityHistory,props));
 return {view,calls,props,rerender:extra=>view.rerender(React.createElement(TripActivityHistory,{...props,...extra})),withdraw(){auth={status:'anonymous',user:null};view.rerender(React.createElement(TripActivityHistory,props));}};
}

test('historical window uses server SOC/activity and changing trip/day/fleet retires old reads',async()=>{
 const h=harness();assert.match(h.calls[0].url,/scope=trip/);assert.match(h.calls[0].url,/trip_id=trip-1/);
 await act(async()=>h.calls[0].resolve({success:true,data:fixture}));
 assert.deepEqual(JSON.parse(h.view.getByRole('img').getAttribute('data-points')),fixture.curve);
 assert.match(h.view.container.textContent,/No forecast schedule/);
 fireEvent.click(h.view.getByRole('button',{name:'Full day',exact:true}));assert.ok(h.calls[0].options.signal.aborted);assert.match(h.calls[1].url,/scope=day/);assert.equal(h.view.queryByRole('img'),null);
 h.rerender({vehicleId:'v2',tripId:'trip-2'});assert.ok(h.calls[1].options.signal.aborted);
 await act(async()=>h.calls[1].resolve({success:true,data:fixture}));assert.equal(h.view.queryByRole('img'),null);
 h.withdraw();assert.ok(h.calls.at(-1).options.signal.aborted);assert.equal(h.view.queryByRole('region'),null);
});

test('no historical SOC stays unknown, while an actual recorded zero is shown',async()=>{
 const h=harness();await act(async()=>h.calls[0].resolve({success:true,data:{...fixture,points:[],curve:[],first_soc:null,last_soc:null,soc_change_pp:null}}));
 assert.ok(h.view.getByText(/No qualified SOC readings/));assert.equal(JSON.parse(h.view.getByRole('img').getAttribute('data-points')).length,0);
 fireEvent.click(h.view.getByRole('button',{name:'Refresh history'}));
 await act(async()=>h.calls.at(-1).resolve({success:true,data:{...fixture,first_soc:0,last_soc:0,soc_change_pp:0}}));
 assert.equal(h.view.getAllByText('0.00%').length,2);assert.ok(h.view.getByText('0.00 pp'));
 fireEvent.click(h.view.getByRole('button',{name:'Refresh history'}));
 await act(async()=>h.calls.at(-1).resolve({success:false,error:'Source binding needs verification'}));assert.ok(h.view.getByRole('img'));assert.match(h.view.getByRole('alert').textContent,/binding/);
});

test('actual CSV download preserves original observations, evidence, dates and vehicle scope',async()=>{
 const h=harness();await act(async()=>h.calls[0].resolve({success:true,data:fixture}));
 let blob,filename;const create=URL.createObjectURL,revoke=URL.revokeObjectURL,click=dom.window.HTMLAnchorElement.prototype.click;
 URL.createObjectURL=v=>{blob=v;return 'blob:history';};URL.revokeObjectURL=()=>{};dom.window.HTMLAnchorElement.prototype.click=function(){filename=this.download;};
 try{
  fireEvent.click(h.view.getByRole('button',{name:'Download historical activity CSV'}));
  const rows=(await blob.text()).replace(/^\uFEFF/,'').split('\r\n').map(line=>[...line.matchAll(/"((?:[^"]|"")*)"(?:,|$)/g)].map(m=>m[1].replaceAll('""','"')));
  assert.match(filename,/ckiv000000405/);assert.equal(rows.find(r=>r[0]==='Vehicle')[5],fixture.vehicle_id);
  const begin=rows.findIndex(r=>r[0]==='Time ISO')+1,end=rows.findIndex(r=>r[0]==='Activity');
  assert.deepEqual(rows.slice(begin,end).map(r=>[r[0],Number(r[1]),r[2]]),fixture.points.map(p=>[p.observed_at,p.soc,'Recorded']));
  const events=rows.slice(end+1,-1);assert.equal(events.length,fixture.intervals.length);
  for(const [i,row] of events.entries()){const event=fixture.intervals[i];assert.equal(row[1],event.start);assert.equal(Number(row[3]),event.duration_minutes);assert.equal(row[4].toLowerCase(),event.evidence_status);assert.equal(row[7],'No');}
 }finally{URL.createObjectURL=create;URL.revokeObjectURL=revoke;dom.window.HTMLAnchorElement.prototype.click=click;}
});

test('vehicle day history remains available without inventing a trip allocation',async()=>{
 const h=harness();h.rerender({tripId:''});assert.match(h.calls.at(-1).url,/scope=day/);assert.doesNotMatch(h.calls.at(-1).url,/trip_id=/);
 await act(async()=>h.calls.at(-1).resolve({success:true,data:{...fixture,trip_id:null,charging_supported:false}}));
 assert.equal(h.view.queryByRole('button',{name:'Selected trip window'}),null);
 assert.match(h.view.container.textContent,/OEM charging mapping unsupported/);
});
