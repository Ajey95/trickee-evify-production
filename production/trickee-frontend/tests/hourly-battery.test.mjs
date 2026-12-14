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
function load(file,modules){const out={};const code=ts.transpileModule(readFileSync(new URL('../'+file,import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.ReactJSX,target:ts.ScriptTarget.ES2022,esModuleInterop:true}}).outputText;new Function('exports','require',code)(out,id=>id==='react/jsx-runtime'?jsxRuntime:modules[id]);return out;}
const hours=Array.from({length:25},(_,i)=>({time:Date.parse('2026-12-01T00:00:00+05:30')+i*3600000,at:'date',hour:i===24?'24:00':`${String(i).padStart(2,'0')}:00`,estimated_soc:0,change_pp:i?0:null,used_kwh:i?0:null,added_kwh:i?0:null,recorded_samples:0}));
const data={date:'2026-12-01',timezone:'Asia/Kolkata',status:'estimated',hours,recorded:[],issues:[],method:'Net trip energy includes regen once.',closing_difference_kwh:0};
test('battery line preserves sub-hour points, zero, 24:00 and zoom without bars',()=>{
 let domain,ticks,tooltip,tickFormatter,line;let bars=[];
 const charts=new Proxy({},{get:(_,name)=>name==='XAxis'?props=>{domain=props.domain;ticks=props.ticks;tickFormatter=props.tickFormatter;return null;}:name==='Tooltip'?props=>{tooltip=props;return null;}:name==='Line'?props=>{line=props;return null;}:name==='Bar'?props=>{bars.push(props);return null;}:({children})=>React.createElement('div',null,children)});
 const Chart=load('fleet-release/components/vehicle/HourlyBatteryChart.tsx',{react:React,recharts:charts,'@/lib/chart-window':load('lib/chart-window.ts',{})}).HourlyBatteryChart;
 const fixture={...data,hours:hours.map(h=>({...h,used_change_pp:h.change_pp,added_change_pp:h.change_pp})),timeline:hours};
 const view=render(React.createElement(Chart,{data:fixture}));
 assert.ok(view.getByText('Battery level and hourly change'));assert.ok(view.getByText('24:00'));assert.ok(view.getAllByText('0%').length);assert.ok(view.getByText(/No retained provider SOC/));
 assert.equal(ticks.length,25);assert.equal(tickFormatter(hours[24].time),'24:00');assert.equal(tickFormatter(hours[0].time),'00:00');
 assert.deepEqual(tooltip.formatter(hours[0].time,'time'),['00:00 IST','Time']);assert.equal(tooltip.labelFormatter(undefined),'Provider SOC sample');
 assert.equal(bars.length,0,'Battery variation must be in the line, not bars');assert.equal(line.data,fixture.timeline);assert.equal(line.connectNulls,false);
 const original=[...domain];fireEvent.click(view.getByRole('button',{name:'Zoom in',exact:true}));assert.notDeepEqual(domain,original);assert.equal(ticks.length,13);
 const zoom=[...domain];view.rerender(React.createElement(Chart,{data:{...fixture}}));assert.deepEqual(domain,zoom);fireEvent.click(view.getByRole('button',{name:'Reset',exact:true}));assert.deepEqual(domain,original);
});
test('sub-hour activity boundaries, source uncertainty and overlaps remain visible',()=>{
 let line;const areas=[];
 const charts=new Proxy({},{get:(_,name)=>name==='Line'?props=>{line=props;return null;}:name==='ReferenceArea'?props=>{areas.push(props);return null;}:({children})=>React.createElement('div',null,children)});
 const Chart=load('fleet-release/components/vehicle/HourlyBatteryChart.tsx',{react:React,recharts:charts,'@/lib/chart-window':load('lib/chart-window.ts',{})}).HourlyBatteryChart;
 const start=hours[6].time,end=start+20*60000;
 const fixture={...data,timeline:[...hours.slice(0,7),{time:end,estimated_soc:60},...hours.slice(7)],timing_note:'Estimated times overlap; needs review.',intervals:[{start_time:start,end_time:end,kind:'charging',activity:'Estimated charging',evidence_status:'estimated',duration_minutes:20,used_kwh:0,added_kwh:1,references:['charge-1']},{start_time:end,end_time:hours[24].time,kind:'unallocated',activity:'No timed energy activity',evidence_status:'unknown',duration_minutes:1060,used_kwh:0,added_kwh:0,references:[]}]};
 const view=render(React.createElement(Chart,{data:fixture}));
 assert.equal(line.data.length,26);assert.equal(areas.length,0,'No vertical activity bars obscure the battery line');
 assert.ok(view.getByText(/Flat sections mean no timed energy entry/));assert.ok(view.getByText('Activity unknown'));assert.ok(view.getByRole('region',{name:'Battery activity periods'}));assert.ok(view.getByText(/06:00\u201306:20/));assert.ok(view.getByRole('alert').textContent.includes('overlap'));
});
test('changing activity date cannot show a late previous-day battery result',async()=>{const requests=[];const modules={react:React,'@/lib/api':{fetcher:(path,options)=>new Promise(resolve=>requests.push({path,options,resolve}))},'@/fleet-release/lib/fleet-workspace-session':{activeFleetWorkspace:()=>({data:{start:'2026-12-01',end:'2026-12-02'}})},'@/components/activity/ActivityEvidence':{ActivityEvidence:()=>null},'./HourlyBatteryChart':{HourlyBatteryChart:({data})=>React.createElement('p',null,'Battery '+data.date)}};const Activity=load('fleet-release/components/vehicle/VehicleActivity.tsx',modules).VehicleActivity;const view=render(React.createElement(Activity,{vehicleId:'v1'}));await act(async()=>fireEvent.change(view.getByLabelText('Vehicle activity date'),{target:{value:'2026-12-01'}}));assert.ok(requests[0].options.signal.aborted);await act(async()=>requests[1].resolve({success:true,data:{day:{},hourly_battery:data}}));assert.ok(view.getByText('Battery 2026-12-01'));await act(async()=>requests[0].resolve({success:true,data:{day:{},hourly_battery:{...data,date:'2026-12-02'}}}));assert.equal(view.queryByText('Battery 2026-12-02'),null);assert.match(requests[1].path,/report_date=2026-12-01/);});
