import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {createRequire} from 'node:module';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import ts from 'typescript';
const require=createRequire(import.meta.url);
function load(name,mods={},extra=''){
 const out={};const code=ts.transpileModule(fs.readFileSync(new URL(`../components/finance/${name}.tsx`,import.meta.url),'utf8')+extra,{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022,jsx:ts.JsxEmit.ReactJSX}}).outputText;
 new Function('exports','require',code)(out,id=>Object.hasOwn(mods,id)?mods[id]:id==='react'||id.startsWith('react/')?require(id):new Proxy({},{get:()=>()=>null}));return out;
}
test('work API follows the exact selected dataset period',()=>{
 let path;const loadedDealer=load('dealer',{'./FinanceWorkspace':{useFinance:()=>({partnerId:'dealer-finance-demo',start:'2026-10-26',end:'2026-12-06',revision:2})},'@/hooks/useFinanceRead':{useFinanceRead:p=>(path=p,{})}});
 loadedDealer.useDealer('vehicle','montra');const parsed=new URL(path,'http://localhost');assert.equal(parsed.searchParams.get('start'),'2026-10-26');assert.equal(parsed.searchParams.get('end'),'2026-12-06');assert.equal(parsed.searchParams.get('asset_id'),'vehicle');
});
test('work distance equation does not present missing dataset evidence as a known zero',()=>{
 const dealer=load('dealer');const page=load('DealerPage',{'./dealer':dealer,'@/hooks/useFinanceView':{useFinanceView:()=>['Daily earnings',()=>{}]},'./DailyEarnings':{DailyEarnings:()=>React.createElement('p',null,'Estimated trips')}},'\nexport {WorkDetails};');
 const html=renderToStaticMarkup(React.createElement(page.WorkDetails,{account:{days:[{detail_available:true}],alignment:{start:'2026-10-26',end:'2026-12-06',observed_days:0,observed_km:'0.00',estimated_km:'100.00',total_km:'100.00'}}}));
 assert.match(html,/not available \(no anchored km\)/);assert.match(html,/estimated gaps 100 km/);assert.doesNotMatch(html,/Dataset 0 km/);
});

test('charging totals and download use the same selected work dates',()=>{
 const paths=[];const dealer=load('dealer');const costs=load('../charging/ChargingCosts',{'@/components/finance/FinanceWorkspace':{useFinance:()=>({partnerId:'dealer-finance-demo',start:'2026-10-26',end:'2026-12-06'})},'@/hooks/useFinanceRead':{useFinanceRead:p=>(paths.push(p),{data:{items:[]}})},'@/components/finance/dealer':{...dealer,useDealer:()=>({data:{accounts:[]}}),DataChart:()=>null,ExportButton:({path})=>React.createElement('button',{'data-export':path},'csv')}});
 const html=renderToStaticMarkup(React.createElement(costs.FinanceChargingCosts));assert.match(paths[0],/start=2026-10-26/);assert.match(paths[0],/end=2026-12-06/);assert.match(html,/cost-reports.csv/);assert.match(html,/start=2026-10-26/);assert.doesNotMatch(html,/Current month/);
});
