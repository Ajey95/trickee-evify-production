import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {createRequire} from 'node:module';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import ts from 'typescript';
const require=createRequire(import.meta.url);
function load(file,mods={}){const out={};const code=ts.transpileModule(fs.readFileSync(new URL('../'+file,import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022,jsx:ts.JsxEmit.ReactJSX}}).outputText;new Function('exports','require',code)(out,id=>mods[id]||require(id));return out;}
test('Finance navigation belongs to Fleet and Finance roles, never Driver',()=>{const roles=load('lib/roles.ts');assert(roles.routesForRole('fleet_operator').some(r=>r.href==='/finance'));assert(!roles.routesForRole('driver').some(r=>r.href==='/finance'));assert.equal(roles.ROLE_ROUTES.find(r=>r.href==='/finance').activePrefix,'/finance');});
const plan={status:'available',source:'soc_ensemble',mode:'archived_replay',as_of:'2026-12-06T05:05:00Z',planning_soc:'58',range_km:'52.34',arrival_soc:'49',fallback_used:false,reasons:[],formula:'Range = battery energy / consumption',capacity_kwh:'8.4',consumption_wh_per_km:'60',energy_margin_pct:'15',reserve_pct:'10',context:{consumption_source:'Estimated work ledger',consumption_start:'2026-11-22',consumption_end:'2026-12-05'},charge:{action:'enough_for_trip',wall_kwh:'0',estimated_cost:'0.00'}};
function render(data){let path;const page=load('components/finance/SocEnergyPlanning.tsx',{'./FinanceWorkspace':{useFinance:()=>({partnerId:'p',end:'2026-12-06',revision:1})},'@/hooks/useFinanceRead':{useFinanceRead:p=>(path=p,{data})},'./dealer':{amount:x=>'INR '+x,day:x=>x||'Unknown',Disclosure:({children})=>React.createElement('div',null,children)}});return {path:()=>path,html:renderToStaticMarkup(React.createElement(page.SocEnergyPlanning,{assetId:'a',routeKm:10}))};}
test('SOC and charging use one scoped request and explicitly show archived time and model source',()=>{const r=render(plan);assert.match(r.path(),/partner_id=p/);assert.match(r.path(),/asset_id=a/);assert.match(r.path(),/route_km=10/);assert.match(r.html,/SOC ensemble/);assert.match(r.html,/Archived replay/);assert.match(r.html,/52.34 km/);assert.match(r.html,/Enough estimated charge/);assert.match(r.html,/does not approve a route/);});
test('fallback source is visible and known battery zero does not become missing',()=>{const r=render({...plan,source:'seeded_inventory',mode:'estimated_scenario',planning_soc:'0',range_km:'0',arrival_soc:'0',fallback_used:true,charge:{action:'charge_before_trip',target_soc:'35',wall_kwh:'3',estimated_cost:null}});assert.match(r.html,/Estimated battery inventory/);assert.match(r.html,/Fallback used/);assert.match(r.html,/0%/);assert.match(r.html,/0 km/);assert.match(r.html,/Tariff needs verification/);});
test('unknown SOC and range remain unknown rather than invented zero',()=>{const r=render({...plan,status:'unavailable',source:null,planning_soc:null,range_km:null,arrival_soc:null,charge:{action:'unavailable',estimated_cost:null}});assert.match(r.html,/Needs verification/);assert.doesNotMatch(r.html,/>0 km</);});

test('no-wait arrival and optional waiting example are separate',()=>{
 const r=render({...plan,route_km:'4.51',planning_soc:'15.62',arrival_soc:'11.11'});
 assert.match(r.path(),/reserve_pct=10/);
 for(const text of ['11.11%', '17.57%', '13.06%', 'Optional 10-minute wait'])assert.ok(r.html.includes(text));
 assert.doesNotMatch(r.html,/Charge to|Charging energy|Range =/);
});

test('a low arrival needs a charge and has no optional wait or formula',()=>{
 const r=render({...plan,route_km:'4.51',planning_soc:'14.50',arrival_soc:'9.99',charge:{action:'charge_before_trip',target_soc:'14.51'}});
 assert.match(r.html,/Arrival below 10%. Charge to 14.51%/);
 assert.doesNotMatch(r.html,/Optional 10-minute wait|Range =/);
});
