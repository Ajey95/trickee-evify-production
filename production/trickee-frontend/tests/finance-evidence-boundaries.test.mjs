import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {createRequire} from 'node:module';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import ts from 'typescript';
const require=createRequire(import.meta.url);
const out={};const code=ts.transpileModule(fs.readFileSync(new URL('../components/finance/dealer.tsx',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022,jsx:ts.JsxEmit.ReactJSX}}).outputText;
new Function('exports','require',code)(out,id=>id==='react'||id.startsWith('react/')?require(id):new Proxy({},{get:()=>()=>null}));
test('synthetic forecast states are qualified at every shared status badge',()=>{
 for(const state of ['on_track','tight','projected_gap']){
  const demo=renderToStaticMarkup(React.createElement(out.Status,{value:state,provenance:'declared_scenario'}));assert.match(demo,/Demo:/);
  const real=renderToStaticMarkup(React.createElement(out.Status,{value:state,provenance:'lender_statement'}));assert.doesNotMatch(real,/Demo:/);
 }
 assert.doesNotMatch(renderToStaticMarkup(React.createElement(out.Status,{value:'overdue',provenance:'declared_scenario'})),/Demo:/);
});
test('dataset distance quality keeps suspect zero distinct from known zero',()=>{
 assert.equal(out.historyDistance({distance_km:null,distance_status:'needs_verification'}),'Needs verification');
 assert.equal(out.historyDistance({distance_km:0,distance_status:'observed'}),'0 km');
 assert.equal(out.historyDistance({distance_km:20,distance_status:'partial'}),'20 km · partial');
});

test('a wholly unverified dataset does not become six zero-valued histogram bins',()=>{
 const charts={};const compiled=ts.transpileModule(fs.readFileSync(new URL('../components/finance/DealerAnalytics.tsx',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022,jsx:ts.JsxEmit.ReactJSX}}).outputText;
 const mods={'./dealer':{...out,DataChart:({title,data})=>React.createElement('p',null,`${title}:${data.length}`),Pagination:()=>null,Disclosure:({children})=>children},'./FinanceWorkspace':{useFinance:()=>({query:'partner_id=demo'})}};
 new Function('exports','require',compiled)(charts,id=>Object.hasOwn(mods,id)?mods[id]:id==='react'||id.startsWith('react/')?require(id):new Proxy({},{get:()=>()=>null}));
 const history={assets:[{id:'a',external_asset_id:'masked',distance_km:null,distance_status:'needs_verification',daily:[{date:'2026-12-01',distance_km:null}]}],window_start:'2026-12-01',window_end:'2026-12-01'};
 const html=renderToStaticMarkup(React.createElement(charts.ActivityCharts,{history}));assert.match(html,/Daily-distance distribution:0/);assert.match(html,/Needs verification/);assert.match(html,/Synthetic work kilometres are excluded/);
});
