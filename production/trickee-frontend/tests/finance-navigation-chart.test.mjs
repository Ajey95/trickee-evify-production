// Authored while automated test execution is paused at the user's request.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {createRequire} from 'node:module';
import React,{act} from 'react';
import ts from 'typescript';
import {JSDOM} from 'jsdom';

const require=createRequire(import.meta.url);
function load(file,modules={}) {
  const exports={};
  const code=ts.transpileModule(fs.readFileSync(new URL(`../${file}`,import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022,jsx:ts.JsxEmit.ReactJSX}}).outputText;
  new Function('exports','require',code)(exports,id=>Object.hasOwn(modules,id)?modules[id]:require(id));
  return exports;
}

test('cost refresh retains the selected vehicle and chart state until scope changes',async()=>{
  const dom=new JSDOM('<html><body></body></html>',{url:'https://finance.example.test/finance/costs'});
  globalThis.window=dom.window;globalThis.document=dom.window.document;
  Object.defineProperty(globalThis,'navigator',{configurable:true,value:dom.window.navigator});globalThis.IS_REACT_ACT_ENVIRONMENT=true;
  const {render,fireEvent,cleanup}=await import('@testing-library/react');
  const requests=[];let revision=0;
  const {useFinanceRead}=load('hooks/useFinanceRead.ts',{'@/lib/finance-api':{financeRead:()=>new Promise((resolve,reject)=>requests.push({resolve,reject}))}});
  const empty=()=>null;
  function Chart(){const [zoom,setZoom]=React.useState(1);return React.createElement('button',{'aria-label':'Cost chart zoom',onClick:()=>setZoom(2)},String(zoom));}
  const {FinanceChargingCosts}=load('components/charging/ChargingCosts.tsx',{
    '@/components/AuthProvider':{useAuth:()=>({})},'@/components/layout/RoleGuard':{RoleGuard:empty},'@/lib/api':{},
    '@/components/finance/FinanceWorkspace':{useFinance:()=>({partnerId:'company-a',revision,asOf:''})},
    '@/hooks/useFinanceRead':{useFinanceRead},
    '@/components/finance/dealer':{amount:String,DataChart:Chart,ExportButton:empty,Metric:empty,Pagination:empty,useDealer:()=>({data:{accounts:[{asset_id:'car',oem:'Bajaj',customer:'Demo',vehicle_ref:'V1'}]},error:''})},
    './CostExplanation':{CostCard:empty},'./DriverCostEntry':{DriverCostEntry:empty},'./PriceCatalogue':{PriceCatalogue:empty},'@/components/finance/finance-product.css':{},
  });
  const reports={items:[{session_id:'stop',local_date:'2026-12-11',location:{station_name:'Station'},costing:{source_kind:'driver_reported',amount:'20',wall_kwh:'2'}}],total:1};
  try {
    let view;await act(async()=>{view=render(React.createElement(FinanceChargingCosts));});
    await act(async()=>requests[0].resolve(reports));
    await act(async()=>fireEvent.change(view.getByRole('combobox',{name:'Vehicle'}),{target:{value:'car'}}));
    await act(async()=>requests[1].resolve(reports));
    fireEvent.click(view.getByRole('button',{name:'Cost chart zoom'}));
    revision=1;await act(async()=>view.rerender(React.createElement(FinanceChargingCosts)));
    assert.equal(view.getByRole('combobox',{name:'Vehicle'}).value,'car');
    assert.equal(view.getByRole('button',{name:'Cost chart zoom'}).textContent,'2');
    await act(async()=>requests[2].resolve(reports));
    assert.equal(view.getByRole('button',{name:'Cost chart zoom'}).textContent,'2');
  } finally {cleanup();dom.window.close();}
});

test('chart zoom centres a smaller window, zooms back out and clamps shortened data',()=>{
  const {chartBounds,zoomChart}=load('lib/chart-window.ts');
  const window=zoomChart(21,null,'in');
  assert.deepEqual(window,{start:5,end:15});
  assert.equal(chartBounds(21,window).count,11);
  assert.equal(zoomChart(21,window,'out'),null);
  assert.deepEqual(chartBounds(4,{start:15,end:30}),{start:3,end:3,count:1});
  assert.equal(zoomChart(1,null,'in',2),null);
  assert.equal(chartBounds(0,null).count,0);
  assert.equal(chartBounds(22,null).count,22);
});

test('refresh retains a mounted editor; changed scope and denied access withdraw old facts',async()=>{
  const dom=new JSDOM('<html><body></body></html>',{url:'https://finance.example.test/'});
  globalThis.window=dom.window;globalThis.document=dom.window.document;
  Object.defineProperty(globalThis,'navigator',{configurable:true,value:dom.window.navigator});
  globalThis.IS_REACT_ACT_ENVIRONMENT=true;
  const {render,fireEvent,cleanup}=await import('@testing-library/react');
  const requests=[];
  const {useFinanceRead}=load('hooks/useFinanceRead.ts',{'@/lib/finance-api':{financeRead:(path)=>new Promise((resolve,reject)=>requests.push({path,resolve,reject}))}});
  function Editor({data}) {return React.createElement('div',null,data.name,React.createElement('input',{'aria-label':'Draft',defaultValue:''}));}
  function Probe({path,revision,scope=''}) {
    const {data,error}=useFinanceRead(path,revision,scope);
    return error?React.createElement('p',{role:'alert'},error):data?React.createElement(Editor,{data}):React.createElement('p',null,'Loading');
  }
  try {
    let view;await act(async()=>{view=render(React.createElement(Probe,{path:'/company-a',revision:0}));});
    await act(async()=>requests[0].resolve({name:'Company A'}));
    fireEvent.change(view.getByLabelText('Draft'),{target:{value:'Keep this draft'}});
    await act(async()=>view.rerender(React.createElement(Probe,{path:'/company-a',revision:1})));
    assert.equal(view.getByLabelText('Draft').value,'Keep this draft');
    await act(async()=>requests[1].resolve({name:'Updated company A'}));
    assert.equal(view.getByLabelText('Draft').value,'Keep this draft');
    await act(async()=>view.rerender(React.createElement(Probe,{path:'/company-b',revision:1})));
    assert.equal(view.queryByLabelText('Draft'),null);
    assert.equal(view.queryByText('Updated company A'),null);
    await act(async()=>requests[2].resolve({name:'Company B'}));
    await act(async()=>view.rerender(React.createElement(Probe,{path:'/company-b',revision:2})));
    await act(async()=>requests[3].reject(new Error('Access removed')));
    assert.equal(view.queryByLabelText('Draft'),null);
    assert.equal(view.getByRole('alert').textContent,'Access removed');
  } finally {cleanup();dom.window.close();}
});

test('finance view selection survives reload through the URL without losing company filters',async()=>{
  const dom=new JSDOM('<html><body></body></html>',{url:'https://finance.example.test/finance/assets/a?partner_id=company-a&start=2026-12-01&tab=insurance'});
  globalThis.window=dom.window;globalThis.document=dom.window.document;
  let search=window.location.search;
  const listeners=new Set();
  const nativeReplace=window.history.replaceState.bind(window.history);
  nativeReplace({__NA:true},'',window.location.href);
  // Match Next's native-history boundary: passing __NA bypasses search-store updates.
  window.history.replaceState=(state,title,url)=>{
    nativeReplace({...state,__NA:true},title,url);
    if (!state?.__NA) {search=window.location.search;for (const listener of listeners) listener();}
  };
  const {useFinanceView}=load('hooks/useFinanceView.ts',{'next/navigation':{useSearchParams:()=>new URLSearchParams(React.useSyncExternalStore(listener=>{listeners.add(listener);return()=>listeners.delete(listener);},()=>search,()=>search))}});
  const {render,fireEvent,cleanup}=await import('@testing-library/react');
  function Probe(){const [tab,select]=useFinanceView('tab',{finance:'Finance',insurance:'Insurance'},'Finance');return React.createElement('button',{onClick:()=>select('Finance')},tab);}
  try {
    const view=render(React.createElement(Probe));
    assert.equal(view.getByRole('button').textContent,'Insurance');
    fireEvent.click(view.getByRole('button'));
    assert.equal(view.getByRole('button').textContent,'Finance');
    assert.equal(new URLSearchParams(window.location.search).get('partner_id'),'company-a');
    assert.equal(new URLSearchParams(window.location.search).get('tab'),'finance');
    await act(async()=>window.history.replaceState(null,'','?tab=__proto__'));
    assert.equal(view.getByRole('button').textContent,'Finance');
  } finally {cleanup();dom.window.close();}
});
