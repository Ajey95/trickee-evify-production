import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {createRequire} from 'node:module';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import ts from 'typescript';
const require=createRequire(import.meta.url);
function load(name,modules={},extra=''){
 const out={};const code=ts.transpileModule(fs.readFileSync(new URL(`../components/finance/${name}.tsx`,import.meta.url),'utf8')+extra,{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022,jsx:ts.JsxEmit.ReactJSX}}).outputText;
 new Function('exports','require',code)(out,id=>Object.hasOwn(modules,id)?modules[id]:id==='react'||id.startsWith('react/')?require(id):new Proxy({},{get:()=>()=>null}));return out;
}
const dealer=load('dealer');
test('known zero is currency zero; missing payment amount explicitly needs verification',()=>{
 assert.equal(dealer.amount('0.00'),'₹0');assert.equal(dealer.amount(0),'₹0');assert.equal(dealer.amount(null),'Needs verification');assert.equal(dealer.amount(undefined),'Needs verification');
});
test('account schedule identifies synthetic recorded history, exact balances and receipt provenance',()=>{
 const {Payments}=load('DealerPage',{'./dealer':dealer},'\nexport { Payments };');
 const account={currency:'INR',demo:true,repayment_scenario:{kind:'never_paid',label:'Synthetic demo payments',description:'No payments in the recorded schedule',reporting_date:'2026-12-11'},payments:[{instalment_ref:'oct',due_date:'2026-10-12',scheduled_amount:'8268.40',confirmed_paid:'0.00',outstanding:'8268.40',kind:'overdue',receipt_ref:'SYNTHETIC-DEMO-ZERO-oct'},{instalment_ref:'unknown',due_date:'2027-01-12',scheduled_amount:'8268.40',confirmed_paid:null,outstanding:null,kind:'verification',receipt_ref:''}]};
 const html=renderToStaticMarkup(React.createElement(Payments,{account}));
 assert.match(html,/No payments in the recorded schedule/);assert.match(html,/Synthetic demo payments/);assert.match(html,/Outstanding/);assert.match(html,/SYNTHETIC-DEMO-ZERO-oct/);assert.match(html,/Needs verification/);assert.match(html,/₹0/);
});
