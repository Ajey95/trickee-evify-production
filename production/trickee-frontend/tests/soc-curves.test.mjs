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
function curveModule(charts){return load('fleet-release/components/vehicle/BatteryCurve.tsx',{recharts:charts,'@/lib/chart-window':load('lib/chart-window.ts',{}),'@/lib/battery-activity':load('lib/battery-activity.ts',{})});}

test('hover contains only time and SOC, including zero, without technical series labels',()=>{
 const {BatteryTooltip}=curveModule({});const view=render(React.createElement(BatteryTooltip,{active:true,label:start,payload:[{payload:point}]}));
 assert.ok(view.getByText('SOC 0.00%'));assert.match(view.container.textContent,/00:00/);
 assert.doesNotMatch(view.container.textContent,/estimate|ensemble|real SOC|recorded SOC/i);
});

test('a history gap connector never presents its interpolated level as a recorded SOC reading',()=>{
 const {BatteryTooltip}=curveModule({});const view=render(React.createElement(BatteryTooltip,{active:true,label:start,payload:[{payload:{...point,soc:50,evidence_status:'interpolated'}}]}));
 assert.ok(view.getByText('No recorded SOC at this time'));assert.doesNotMatch(view.container.textContent,/50\.00%/);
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

test('activity intervals retain midnight, clip boundaries and expose conflicts and gaps',()=>{
 const {activityBands,activityStops}=load('lib/battery-activity.ts');
 const at=min=>new Date(start+min*60000).toISOString();
 const rows=[{kind:'driving',start:at(-10),end:at(30)},{kind:'charging',start:at(30),end:at(60)}];
 assert.deepEqual(activityBands([...rows,rows[0]],start,start+90*60000).map(b=>b.category),['driving','charging','unknown']);
 const midnight=activityBands([{kind:'parked',start:at(-30),end:at(30)}],start-60000,start+60000);
 assert.equal(midnight.length,1);assert.equal(midnight[0].end-midnight[0].start,120000);
 const conflict=activityBands([...rows,{kind:'waiting',start:at(20),end:at(40)}],start,start+60*60000);
 assert.deepEqual(conflict.map(b=>b.category),['driving','unknown','charging']);
 assert.deepEqual(activityBands([{kind:'charging',start:'bad',end:at(60)}],start,start),[]);
 const bands=activityBands(rows,start,start+60*60000),stops=activityStops(bands,start,start+60*60000,900);
 assert.equal(stops[0].offset,50/900*100);assert.equal(stops.at(-1).offset,882/900*100);
 assert.equal(stops[1].offset,stops[2].offset,'Colour boundary must share the same time/pixel');
 const zoom=activityBands(rows,start+15*60000,start+45*60000);
 assert.equal(activityStops(zoom,start+15*60000,start+45*60000,390)[1].offset,(50+161)/390*100);
});

test('actual forecast SVG has one activity-coloured line and exactly aligned rails, including mobile',async()=>{
 const fixture=JSON.parse(readFileSync(new URL('./fixtures/activity-forecast.json',import.meta.url),'utf8'));
 const charts=createRequire(import.meta.url)('recharts');const {BatteryCurve}=curveModule(charts);
 for(const width of [1100,390]){
  dom.window.HTMLElement.prototype.getBoundingClientRect=function(){return {x:0,y:0,width:this.tagName==='SPAN'?30:width,height:350,top:0,left:0,right:width,bottom:350,toJSON(){}};};
  const props={points:fixture.points,activities:fixture.activities,start:Date.parse(fixture.issued_at),end:Date.parse(fixture.target_at),forecast:true,reserve:15};
  let view;await act(async()=>{view=render(React.createElement('div',null,React.createElement(BatteryCurve,props),React.createElement(BatteryCurve,props)));});
  const gradients=[...view.container.querySelectorAll('linearGradient')];assert.equal(gradients.length,2);assert.notEqual(gradients[0].id,gradients[1].id);
  assert.equal(view.container.querySelectorAll('.recharts-line-curve').length,2);
  assert.equal(view.container.querySelectorAll('.recharts-bar,.recharts-reference-area').length,0);
  const rail=view.getAllByRole('img',{name:/Activity timeline aligned/})[0];
  assert.equal(rail.style.marginLeft,'50px');assert.equal(rail.style.marginRight,'18px');
  assert.deepEqual(new Set([...rail.querySelectorAll('rect')].map(r=>r.dataset.activity)),new Set(['driving','charging','waiting','parking']));
  assert.ok([...gradients[0].querySelectorAll('stop')].some(s=>s.getAttribute('stop-color')==='#90ef70'));
  const before=rail.querySelector('rect').getAttribute('width');fireEvent.click(view.getAllByRole('button',{name:'Zoom in',exact:true})[0]);
  assert.notEqual(rail.querySelector('rect').getAttribute('width'),before,'Rail must follow zoom');
  view.unmount();
 }
});

test('comparison is lazy, preserves primary curve and downloads the API rows as an actual CSV',async()=>{
 const fixture=JSON.parse(readFileSync(new URL('./fixtures/activity-forecast.json',import.meta.url),'utf8'));
 const requests=[];const csv=load('lib/finance-estimate-csv.ts');
 const Forecast=load('fleet-release/components/vehicle/NextDayForecast.tsx',{'@/lib/api':{fetcher:(path,options)=>new Promise(resolve=>requests.push({path,options,resolve}))},'@/lib/finance-estimate-csv':csv,'./BatteryCurve':{BatteryCurve:p=>React.createElement('p',{'data-point-count':p.points.length},'Forecast curve'),batteryTime:String}}).NextDayForecast;
 const view=render(React.createElement(Forecast,{vehicleId:fixture.vehicle.id,start:'2026-10-26',end:'2026-12-06'}));
 assert.match(requests[0].path,/compare_archetypes=false/);
 const {comparisons,...primary}=fixture;await act(async()=>requests[0].resolve({success:true,data:primary}));
 const disclosure=view.getByText('Compare Smooth, Mixed and Harsh archetypes').parentElement;
 await act(async()=>{disclosure.open=true;fireEvent(disclosure,new dom.window.Event('toggle'));});
 assert.match(requests.at(-1).path,/compare_archetypes=true/);assert.equal(view.getAllByText('Forecast curve').length,1);
 await act(async()=>requests.at(-1).resolve({success:false,error:'Comparison request failed'}));assert.equal(view.getAllByText('Forecast curve').length,1);assert.match(view.getByRole('alert').textContent,/Comparison request failed/);
 await act(async()=>fireEvent.click(view.getByRole('button',{name:'Update forecast'})));
 await act(async()=>requests.at(-1).resolve({success:true,data:fixture}));assert.equal(view.getAllByText('Forecast curve').length,4);
 let blob,filename;const originalCreate=URL.createObjectURL,originalRevoke=URL.revokeObjectURL,click=dom.window.HTMLAnchorElement.prototype.click;
 URL.createObjectURL=value=>{blob=value;return 'blob:forecast';};URL.revokeObjectURL=()=>{};
 dom.window.HTMLAnchorElement.prototype.click=function(){filename=this.download;};
 try{
  fireEvent.click(view.getByRole('button',{name:'Download activity forecast CSV'}));
  assert.equal(filename,`trickee-activity-forecast-${fixture.vehicle.id}.csv`);
  const text=(await blob.text()).replace(/^\uFEFF/,'');
  const rows=text.split('\r\n').map(line=>[...line.matchAll(/"((?:[^"]|"")*)"(?:,|$)/g)].map(m=>m[1].replaceAll('""','"')));
  assert.deepEqual(rows.find(r=>r[0]==='Vehicle ID'),['Vehicle ID',fixture.vehicle.id]);
  const startIndex=rows.findIndex(r=>r[0]==='Time ISO')+1,endIndex=rows.findIndex(r=>r[0]==='Activity');
  assert.deepEqual(rows.slice(startIndex,endIndex).map(r=>[Date.parse(r[0]),Number(r[1])]),fixture.points.map(p=>[p.time,p.soc]));
  const events=rows.slice(endIndex+1);assert.equal(events.length,fixture.activities.length);
  for(const [i,row] of events.entries()){const a=fixture.activities[i];assert.deepEqual(row.slice(1,4),[a.start,a.end,'estimated']);assert.equal(Number(row[5]),Number(a.used_kwh));assert.equal(Number(row[6]),Number(a.added_kwh));}
  assert.equal(rows.find(r=>r[0]==='Closing SOC %')[1],String(fixture.closing_soc));
 }finally{URL.createObjectURL=originalCreate;URL.revokeObjectURL=originalRevoke;dom.window.HTMLAnchorElement.prototype.click=click;}
});

test('presentation aliases do not mutate raw score or financial values',()=>{
 const {archetypeLabel}=load('lib/archetype-label.ts');const score={style:'Normal',value:71.2,premium:'1240.50'};const before=JSON.stringify(score);
 assert.equal(archetypeLabel(score.style),'Mixed');assert.equal(archetypeLabel('Harsh'),'Harsh');assert.equal(JSON.stringify(score),before);
});

test('history reuses the activity-aware chart without converting gaps or inferences into recorded SOC',async()=>{
 const history=JSON.parse(readFileSync(new URL('./fixtures/trip-activity-history.json',import.meta.url),'utf8'));
 const charts=createRequire(import.meta.url)('recharts');const {BatteryCurve}=curveModule(charts);
 let view;await act(async()=>{view=render(React.createElement(BatteryCurve,{points:history.curve,readings:history.points,activities:history.intervals,start:history.start_time,end:history.end_time}));});
 assert.equal(view.container.querySelectorAll('.recharts-line-curve').length,2,'Recorded curve and dashed gap links remain separate');
 assert.equal(view.container.querySelectorAll('.recharts-symbols').length,history.points.length);
 assert.ok(view.getByLabelText('Historical activity legend'));assert.ok(view.container.querySelector('linearGradient'));
 assert.equal(view.container.querySelectorAll('.recharts-bar').length,0);
 assert.ok(view.getByText('Activity unobserved / conflicting'));
});
