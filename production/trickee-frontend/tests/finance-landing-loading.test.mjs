import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import ts from 'typescript';
let failure='';
const account={asset_id:'owned-account',status:'overdue',customer:'Account owner',balance:'10.00',account_ref:'ACCOUNT',due_date:'2026-12-05'};
const data={accounts:[account],currency:'INR',month:'2026-12-01',summary:{overdue:'10.00',due_today:'0.00',due_soon:'0.00',collected:'0.00'},summary_counts:{overdue:1},has_statement:true};
const dealer={useDealer:()=>({data,error:''}),Metric:({label,value})=>React.createElement('p',null,label,': ',value),amount:v=>v??'Unknown',day:v=>v,companyName:v=>v,Status:()=>null,ExportButton:()=>React.createElement('button',null,'Download CSV')};
const finance={useFinance:()=>({partner:{id:'dealer-finance-demo'},revision:0,query:'partner_id=dealer-finance-demo'})};
const mods={react:React,'next/link':{__esModule:true,default:({children,...props})=>React.createElement('a',props,children)},'./dealer':dealer,'./FinanceWorkspace':finance,'@/hooks/useFinanceRead':{useFinanceRead:()=>({data:null,error:failure})}};
const js=ts.transpileModule(readFileSync(new URL('../components/finance/DealerPage.tsx',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.React,target:ts.ScriptTarget.ES2022,esModuleInterop:true}}).outputText;
const exports={};new Function('require','exports','React',js)(name=>mods[name]||{},exports,React);
test('urgent collections and export remain usable while independent OEM history is pending',()=>{
 const html=renderToStaticMarkup(React.createElement(exports.DealerPage));assert.match(html,/Recorded overdue/);assert.match(html,/Account owner/);assert.match(html,/Download CSV/);assert.match(html,/Financial accounts above are ready/);assert.doesNotMatch(html,/Loading portfolio…/);
});
test('history failure is explicit and retryable without hiding available financial accounts',()=>{
 failure='Provider history timed out';const html=renderToStaticMarkup(React.createElement(exports.DealerPage));assert.match(html,/Account owner/);assert.match(html,/Provider history timed out/);assert.match(html,/Retry vehicle history/);failure='';
});
