import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {createRequire} from 'node:module';
import ts from 'typescript';
import React,{act} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {JSDOM} from 'jsdom';
const require=createRequire(import.meta.url);
const load=(name,modules)=>{
  const exports={};
  const code=ts.transpileModule(fs.readFileSync(new URL(`../components/finance/${name}.tsx`,import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.ReactJSX}}).outputText;
  new Function('exports','require',code)(exports,id=>id in modules?modules[id]:require(id));
  return exports;
};

test('workday charts qualify discharge windows and put charging on the same chronological battery axis',()=>{
  const charts=[];
  const {WorkdayCharts}=load('WorkdayCharts',{'@/lib/finance-api':{},'./FinanceWorkspace':{},'./dealer':{day:d=>d,Disclosure:({children})=>children,DataChart:p=>{charts.push(p);return null;}}});
  const trip=(time,km,kwh)=>({time,km,starting_battery_kwh:8,ending_battery_kwh:8-kwh,energy:{net_battery_kwh:kwh,wall_equivalent_kwh:kwh/0.9,inputs:{duration_minutes:30}}});
  const html=renderToStaticMarkup(React.createElement(WorkdayCharts,{data:{date:'2026-12-09',battery_ledger:{usable_kwh:10},trips:[trip('10:00',10,1),trip('08:00',4,0.8),trip('12:00',10,0.4)],charging:[{time:'09:00',duration_minutes:30,starting_battery_kwh:4,ending_battery_kwh:8,costing:{inputs:{charger_type:'AC'}}}]}}));
  assert.match(html,/Declared trip scenario/);
  assert.equal(charts[0].data.length,1);
  assert.equal(charts[0].data[0].battery,100);
  assert.equal(charts[1].data[0].label,'Trip 2 start');
  assert.equal(charts[1].data[2].label,'Charging start');
  assert.equal(charts[1].data[2].value,40);
  assert.equal(charts[2].data[0].value,30);
});

test('an email preview resolving after a company switch cannot appear in the new company',async()=>{
  const dom=new JSDOM('<html><body></body></html>',{url:'https://finance.example.test/'});
  globalThis.window=dom.window;globalThis.document=dom.window.document;
  Object.defineProperty(globalThis,'navigator',{configurable:true,value:dom.window.navigator});
  globalThis.IS_REACT_ACT_ENVIRONMENT=true;
  const {render,fireEvent,cleanup}=await import('@testing-library/react');
  let partnerId='company-a',release;
  const pending=new Promise(resolve=>{release=resolve;});
  const {ReportSettings}=load('ReportSettings',{'@/components/AuthProvider':{useAuth:()=>({user:{id:'member',role:'finance_partner'},reauthorizing:false})},'@/lib/api':{},'@/lib/finance-api':{financeRead:async url=>url.includes('/preview?')?pending:{enabled:false,cadence:'daily',provider_configured:false,recipient:'member@example.test'}},'./FinanceWorkspace':{useFinance:()=>({partnerId})},'./dealer':{day:d=>d}});
  try{
    let view;await act(async()=>{view=render(React.createElement(ReportSettings));});
    await act(async()=>fireEvent.click(view.getByText('Preview email')));
    partnerId='company-b';await act(async()=>view.rerender(React.createElement(ReportSettings)));
    await act(async()=>release({subject:'Company A private preview',text:'Private account',period_start:'2026-12-08',period_end:'2026-12-08',preview_only:true}));
    assert.equal(view.queryByText('Company A private preview'),null);
    assert.match(view.container.textContent,/Automatic sending status is not confirmed/);
  }finally{cleanup();dom.window.close();}
});
