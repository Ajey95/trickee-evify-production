import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import React,{act} from 'react';
import * as runtime from 'react/jsx-runtime';
import {JSDOM} from 'jsdom';
import ts from 'typescript';
import {createRequire} from 'node:module';
const dom=new JSDOM('<html><body></body></html>',{url:'https://fleet.example/vehicle/v1'});
globalThis.window=dom.window;globalThis.document=dom.window.document;globalThis.IS_REACT_ACT_ENVIRONMENT=true;
Object.defineProperty(globalThis,'navigator',{value:dom.window.navigator,configurable:true});
const {render,cleanup,fireEvent}=await import('@testing-library/react');
test.afterEach(cleanup);test.after(()=>dom.window.close());
function load(file,modules={}){const out={};const code=ts.transpileModule(readFileSync(new URL('../'+file,import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.ReactJSX,target:ts.ScriptTarget.ES2022,esModuleInterop:true}}).outputText;new Function('exports','require',code)(out,id=>id==='react/jsx-runtime'?runtime:id==='react'?React:modules[id]);return out;}
const start=Date.parse('2026-12-06T00:00:00+05:30');
const point={time:start,soc:0};
function curveModule(charts){return load('fleet-release/components/vehicle/BatteryCurve.tsx',{recharts:charts,'@/lib/chart-window':load('lib/chart-window.ts',{})});}

test('hover contains only time and SOC, including zero, without technical series labels',()=>{
 const {BatteryTooltip}=curveModule({});const view=render(React.createElement(BatteryTooltip,{active:true,label:start,payload:[{payload:point}]}));
 assert.ok(view.getByText('SOC 0.00%'));assert.match(view.container.textContent,/00:00/);
 assert.doesNotMatch(view.container.textContent,/estimate|ensemble|real SOC|recorded SOC/i);
});

test('history keeps solid and dashed curves, recorded/inferred markers and zoom, without bars',()=>{
 const seen={lines:[],bars:0,scatters:[]};let axis;
 const charts=new Proxy({},{get:(_,name)=>name==='Line'?p=>{seen.lines.push(p);return null;}:name==='Bar'?()=>{seen.bars++;return null;}:name==='Scatter'?p=>{seen.scatters.push(p);return null;}:name==='XAxis'?p=>{axis=p;return null;}:({children})=>React.createElement('div',null,children)});
 const {BatteryCurve}=curveModule(charts);const points=Array.from({length:13},(_,i)=>({time:start+i*600000,soc:i,recorded_line:i,connection_line:i}));
 const view=render(React.createElement(BatteryCurve,{points,readings:[{...point,charging:'recorded'},{...point,time:start+1000,charging:'inferred'}],start,end:start+86400000}));
 assert.equal(seen.bars,0);assert.equal(seen.lines.length,2);assert.equal(seen.lines[0].strokeDasharray,'5 5');assert.equal(seen.lines[1].connectNulls,false);
 assert.equal(seen.scatters.length,2,'Empty marker groups must not fall back to chart data');assert.equal(seen.scatters.find(s=>s.name==='Recorded charging').data[0].charging,'recorded');assert.equal(seen.scatters.find(s=>s.name==='Inferred charging').data[0].charging,'inferred');assert.equal(axis.allowDuplicatedCategory,false);
 const original=axis.domain;fireEvent.click(view.getByRole('button',{name:'Zoom in',exact:true}));assert.notDeepEqual(axis.domain,original);
});

test('history empty state never replaces missing observations with inventory values',()=>{
 const History=load('fleet-release/components/vehicle/SocHistoryChart.tsx',{'./BatteryCurve':{BatteryCurve:()=>React.createElement('p',null,'drawn'),batteryTime:String}}).SocHistoryChart;
 const data={date:'2026-12-06',points:[],curve:[],connections:[],recorded_charging:[],inferred_charging:[],charging_supported:false,source:{},excluded:{},method:'Original SOC values'};
 const view=render(React.createElement(History,{data}));assert.ok(view.getByRole('status').textContent.includes('No usable SOC'));assert.equal(view.queryByText('drawn'),null);
 assert.ok(view.getByText('Not mapped'));assert.doesNotMatch(view.container.textContent,/estimated/i);
});

test('next-day controls scope requests, cancel old vehicles and retain dated-source warning',async()=>{
 const requests=[];const Forecast=load('fleet-release/components/vehicle/NextDayForecast.tsx',{'@/lib/api':{fetcher:(path,options)=>new Promise(resolve=>requests.push({path,options,resolve}))},'./BatteryCurve':{BatteryCurve:()=>React.createElement('p',null,'Forecast curve'),batteryTime:String}}).NextDayForecast;
 const props={vehicleId:'v1',start:'2026-10-26',end:'2026-12-06'};const view=render(React.createElement(Forecast,props));
 assert.match(requests[0].path,/vehicle_id=v1/);view.rerender(React.createElement(Forecast,{...props,vehicleId:'v2'}));assert.ok(requests[0].options.signal.aborted);
 assert.match(requests[0].path,/charge_during_breaks=true/);
 const response={issued_at:new Date(start).toISOString(),target_at:new Date(start+86400000).toISOString(),points:[point],reserve_pct:15,minimum_soc:0,closing_soc:0,opening_basis:{type:'provider_recorded',observed_at:'2026-12-06',needs_current_reading:true},reasons:[],method:'Shared planner',activities:[],source:{},charging_breaks:{enabled:true,meal_max_minutes:30,later_gap_max_minutes:20,target_soc:80}};
 await act(async()=>requests[1].resolve({success:true,data:response}));assert.ok(view.getByText('Forecast curve'));assert.match(view.container.textContent,/dated history/);
 assert.match(view.container.textContent,/Charging breaks planned: up to 30 min/);
 fireEvent.change(view.getByLabelText('Forecast starting SOC'),{target:{value:'55'}});await act(async()=>fireEvent.click(view.getByRole('button',{name:'Update forecast'})));
 assert.match(requests[2].path,/opening_soc=55/);assert.match(requests[2].path,/vehicle_id=v2/);
 fireEvent.click(view.getByRole('checkbox',{name:'Charge during work breaks'}));
 await act(async()=>fireEvent.click(view.getByRole('button',{name:'Update forecast'})));
 assert.match(requests[3].path,/charge_during_breaks=false/);assert.ok(requests[2].options.signal.aborted);
 await act(async()=>requests[3].resolve({success:true,data:{...response,charging_breaks:{...response.charging_breaks,enabled:false}}}));
 assert.doesNotMatch(view.container.textContent,/Charging breaks planned/);assert.ok(view.getByText('Forecast curve'));
 await act(async()=>requests[0].resolve({success:true,data:{...response,closing_soc:99}}));assert.equal(view.queryByText('99.0%'),null);
});

test('shared SOC edits retain charger and reserve inputs across forecast views',async()=>{
 const requests=[];const Forecast=load('fleet-release/components/vehicle/NextDayForecast.tsx',{'@/lib/api':{fetcher:(path,options)=>new Promise(resolve=>requests.push({path,options,resolve}))},'./BatteryCurve':{BatteryCurve:()=>null,batteryTime:String}}).NextDayForecast;
 function Shared(){const [soc,setSoc]=React.useState('60');return React.createElement(React.Fragment,null,React.createElement('p',null,'Shared SOC '+soc),React.createElement(Forecast,{vehicleId:'v1',start:'2026-11-01',end:'2026-12-06',sharedOpening:soc,onOpeningChange:setSoc}));}
 const view=render(React.createElement(Shared));
 fireEvent.change(view.getByLabelText('Forecast charger power'),{target:{value:'4.2'}});fireEvent.change(view.getByLabelText('Forecast reserve'),{target:{value:'18'}});fireEvent.change(view.getByLabelText('Forecast starting SOC'),{target:{value:'45'}});
 assert.ok(view.getByText('Shared SOC 45'));assert.equal(view.getByLabelText('Forecast charger power').value,'4.2');assert.equal(view.getByLabelText('Forecast reserve').value,'18');
 await act(async()=>fireEvent.click(view.getByRole('button',{name:'Update forecast'})));
 assert.match(requests.at(-1).path,/opening_soc=45/);assert.match(requests.at(-1).path,/charger_kw=4.2/);assert.match(requests.at(-1).path,/reserve_pct=18/);
});

test('actual Recharts SVG contains exactly the source markers, working hover and no bars',async()=>{
 const width=900;
 dom.window.HTMLElement.prototype.getBoundingClientRect=function(){return {x:0,y:0,width:this.tagName==='SPAN'?(this.textContent||'').length*7:width,height:this.tagName==='SPAN'?16:350,top:0,left:0,right:width,bottom:350,toJSON(){}};};
 Object.defineProperty(dom.window.HTMLElement.prototype,'offsetWidth',{configurable:true,get(){return width;}});
 Object.defineProperty(dom.window.HTMLElement.prototype,'offsetHeight',{configurable:true,get(){return 350;}});
 globalThis.ResizeObserver=class{constructor(callback){this.callback=callback;}observe(target){this.callback([{target,contentRect:target.getBoundingClientRect()}]);}disconnect(){}};
 const realCharts=createRequire(import.meta.url)('recharts');const {BatteryCurve}=curveModule(realCharts);
 const points=[{...point,recorded_line:0,connection_line:0},{time:start+60000,soc:1,recorded_line:1,connection_line:null},{time:start+120000,soc:2,recorded_line:2,connection_line:2}];
 let view;await act(async()=>{view=render(React.createElement(BatteryCurve,{points,readings:[{...point,charging:'recorded'},{...points[2],charging:'inferred'}],start,end:start+120000}));});
 assert.ok(view.container.querySelector('.recharts-line-curve'));
 assert.equal(view.container.querySelectorAll('.recharts-symbols').length,2,'No phantom markers from empty groups');
 assert.equal(view.container.querySelectorAll('.recharts-bar').length,0);
 const wrapper=view.container.querySelector('.recharts-wrapper');
 await act(async()=>{fireEvent.mouseMove(wrapper,{clientX:400,clientY:150});await new Promise(resolve=>setTimeout(resolve,60));});
 assert.match(view.container.querySelector('.recharts-tooltip-wrapper').textContent,/SOC [0-9]+\.[0-9]{2}%/);
});
