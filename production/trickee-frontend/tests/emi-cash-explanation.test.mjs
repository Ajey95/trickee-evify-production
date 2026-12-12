import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createRequire} from 'node:module';
import ts from 'typescript';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
const require=createRequire(import.meta.url);const exports={};
const code=ts.transpileModule(readFileSync(new URL('../components/finance/EmiCashExplanation.tsx',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.ReactJSX,target:ts.ScriptTarget.ES2022}}).outputText;
new Function('exports','require',code)(exports,require);
const {EmiCashTable,cashAmount}=exports;
const fixture=JSON.parse(readFileSync(new URL('./fixtures/emi-cash-explanation.json',import.meta.url),'utf8'));

test('the table presents all thirteen server rows and exact two-decimal INR values',()=>{
 const html=renderToStaticMarkup(React.createElement(EmiCashTable,{result:fixture}));
 assert.equal((html.match(/data-cash-row=/g)||[]).length,13);
 assert.match(html,/₹1,000\.00/);assert.match(html,/₹350\.00/);assert.match(html,/-₹650\.00/);
 assert.match(html,/Calculated/);assert.match(html,/Estimated/);assert.match(html,/Estimated work receipts settling strictly before the deadline/);
 assert.match(html,/Consumed battery energy/);assert.match(html,/Confirmed-paid obligations are not deducted again/);
 assert.match(html,/planning figures, not verified bank funds/);
});

test('unavailable amounts remain distinct from recorded or calculated zero',()=>{
 assert.equal(cashAmount(null),'Unavailable');assert.equal(cashAmount(undefined),'Unavailable');assert.equal(cashAmount('0'),'₹0.00');assert.equal(cashAmount('1234.5'),'₹1,234.50');
 const result=structuredClone(fixture);result.cash_explanation.rows[0].value=null;result.cash_explanation.rows[1].value='0.00';
 const html=renderToStaticMarkup(React.createElement(EmiCashTable,{result}));assert.match(html,/Unavailable/);assert.match(html,/₹0\.00/);
 assert.match(html,/Late charges: Unavailable/);
});

test('updated vehicle, selected day, target and planning values replace the previous explanation',()=>{
 const result=structuredClone(fixture);Object.assign(result.cash_explanation,{vehicle:'SECOND-VEHICLE',due_date:'2027-01-12',reference_day:{date:'2026-12-05',summary:null,complete_day:false,provenance:'Estimated'}});
 result.cash_explanation.rows[7].value='1234.56';result.cash_explanation.rows[7].provenance='User-entered';
 const html=renderToStaticMarkup(React.createElement(EmiCashTable,{result}));assert.match(html,/SECOND-VEHICLE/);assert.match(html,/2027-01-12/);assert.match(html,/2026-12-05/);assert.match(html,/₹1,234\.56/);assert.match(html,/User-entered/);
 assert.match(html,/excluded from the complete-day forecast baseline/);
});
