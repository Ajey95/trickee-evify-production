import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {createRequire} from 'node:module';
import ts from 'typescript';
import React,{act} from 'react';
import {JSDOM} from 'jsdom';

test('reopening a failed tariff catalogue shows a recovered source rather than its old error',async()=>{
  const dom=new JSDOM('<html><body></body></html>',{url:'https://finance.example.test'});
  globalThis.window=dom.window;globalThis.document=dom.window.document;
  Object.defineProperty(globalThis,'navigator',{configurable:true,value:dom.window.navigator});globalThis.IS_REACT_ACT_ENVIRONMENT=true;
  const {render,fireEvent,cleanup}=await import('@testing-library/react');
  const require=createRequire(import.meta.url),exports={};let calls=0;
  const code=ts.transpileModule(fs.readFileSync(new URL('../components/charging/PriceCatalogue.tsx',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.ReactJSX}}).outputText;
  new Function('exports','require',code)(exports,id=>id==='@/lib/finance-api'?{financeRead:async()=>{if(++calls===1)throw Error('Temporary network failure');return {operator:'ANERT',currency:'INR',areas:[],rates:{AC:{solar:'8',non_solar:'13'}},source_url:'https://www.anert.gov.in/',solar_hours:'09–16',source_published_on:'2025-05-28',source_checked_on:'2026-12-10',note:'Reviewed retail reference'};}}:require(id));
  try{
    let view;await act(async()=>{view=render(React.createElement(exports.PriceCatalogue));});
    const details=view.container.querySelector('details');
    const toggle=async open=>act(async()=>{details.open=open;fireEvent(details,new window.Event('toggle'));});
    await toggle(true);assert.match(view.getByRole('alert').textContent,/Temporary network failure/);
    await toggle(false);await toggle(true);
    assert.equal(view.queryByRole('alert')===null,true);
    assert.match(view.getByRole('table').textContent,/ANERT published retail references/);
  }finally{cleanup();dom.window.close();}
});
