import assert from 'node:assert/strict';
import test from 'node:test';
import {createRequire} from 'node:module';
import {readFileSync} from 'node:fs';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import ts from 'typescript';
const require=createRequire(import.meta.url);
test('estimated inventory purchases are visible separately from reported and location charges',()=>{
  const source=ts.transpileModule(readFileSync(new URL('../components/charging/ChargingCosts.tsx',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022,jsx:ts.JsxEmit.ReactJSX}}).outputText;
  const exports={};
  new Function('require','exports',source)(name=>name.startsWith('react')?require(name):name.endsWith('/dealer')?{amount:value=>'₹'+value.toFixed(2),Metric:({label,value})=>React.createElement('div',null,label+' '+value),DataChart:({data})=>React.createElement('pre',null,JSON.stringify(data))}:{},exports);
  const items=[{costing:{source_kind:'planning_assumption',amount:'12.35',wall_kwh:'1'}},{costing:{source_kind:'planning_assumption',amount:'14.40',wall_kwh:'2'}},{costing:{source_kind:'driver_reported',amount:'5.00',wall_kwh:'1'}}];
  const html=renderToStaticMarkup(React.createElement(exports.ChargingCostTotals,{items}));
  assert.match(html,/Estimated charging purchases ₹26\.75/);
  assert.match(html,/Driver-reported charges ₹5\.00/);
  assert.match(html,/Location estimates ₹0\.00/);
  assert.match(html,/Charging energy 4\.00 kWh/);
});
