import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import React,{act} from 'react';
import {JSDOM} from 'jsdom';
import ts from 'typescript';
const dom=new JSDOM('<html><body></body></html>',{url:'https://fleet.example/fleet'});
globalThis.window=dom.window;globalThis.document=dom.window.document;globalThis.IS_REACT_ACT_ENVIRONMENT=true;
Object.defineProperty(globalThis,'navigator',{value:dom.window.navigator,configurable:true});
const {render,cleanup,fireEvent}=await import('@testing-library/react');
test.afterEach(cleanup);test.after(()=>dom.window.close());
test('failed fleet load stops loading, offers a retry, and recovers using the same scope',async()=>{
  const requests=[];const user={id:'existing-fleet-user',role:'fleet_operator',fleet_id:'existing-fleet'};
  const modules={'@/components/activity/ActivityEvidence':{SourceDetails:()=>null},react:React,'next/navigation':{usePathname:()=>'/fleet'},'@/fleet-release/components/FleetAuthBridge':{useAuth:()=>({user,status:'authenticated',reauthorizing:false})},
    '@/lib/api':{api:{fleet:{dataset:(...args)=>new Promise(resolve=>requests.push({args,resolve}))}}},
    '@/fleet-release/lib/fleet-workspace':{createFleetWorkspace:()=>({})},'@/fleet-release/lib/fleet-workspace-session':{installFleetWorkspace:()=>()=>{}},'@/lib/auth-storage':{readAuthSessionVersion:()=>1,AUTH_SESSION_EVENT:'qa:auth-session'}};
  const source=ts.transpileModule(readFileSync(new URL('../fleet-release/components/fleet/FleetWorkspaceBoundary.tsx',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.React,target:ts.ScriptTarget.ES2022,esModuleInterop:true}}).outputText;
  const exports={};new Function('require','exports',source)(name=>{assert.ok(modules[name],name);return modules[name];},exports);
  const ui=render(React.createElement(exports.FleetWorkspaceBoundary,null,React.createElement('p',null,'Fleet cards rendered')));
  await act(async()=>requests[0].resolve({success:false,data:null,error:'Request timed out'}));
  assert.equal(Boolean(ui.queryByText('Loading the shared Finance fleet dataset…')),false);
  assert.equal(Boolean(ui.queryByText('Fleet cards rendered')),false);
  fireEvent.click(ui.getByRole('button',{name:'Retry loading fleet'}));
  assert.equal(requests.length,2);assert.deepEqual(requests[1].args,requests[0].args);
  await act(async()=>requests[1].resolve({success:true,data:{vehicles:[],totals:{}}}));
  assert.ok(ui.getByText('Fleet cards rendered'));
  assert.equal(Boolean(ui.queryByRole('alert')),false);
});


test('a fleet without dataset-linked accounts keeps its application dashboard and installs no example workspace',async()=>{
 const user={id:'application-user',role:'fleet_operator',fleet_id:'application-fleet'};
 const modules={'@/components/activity/ActivityEvidence':{SourceDetails:()=>null},react:React,'next/navigation':{usePathname:()=>'/impact'},'@/fleet-release/components/FleetAuthBridge':{useAuth:()=>({user,status:'authenticated',reauthorizing:false})},'@/lib/api':{api:{fleet:{dataset:async()=>({success:true,data:{vehicles:[],totals:{}}})}}},'@/fleet-release/lib/fleet-workspace':{createFleetWorkspace:()=>{throw Error('Empty dataset must not replace application records')}},'@/fleet-release/lib/fleet-workspace-session':{installFleetWorkspace:()=>{throw Error('No workspace may be installed')}},'@/lib/auth-storage':{readAuthSessionVersion:()=>1,AUTH_SESSION_EVENT:'qa:auth-session'}};
 const source=ts.transpileModule(readFileSync(new URL('../fleet-release/components/fleet/FleetWorkspaceBoundary.tsx',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.React,target:ts.ScriptTarget.ES2022,esModuleInterop:true}}).outputText;
 const exports={};new Function('require','exports',source)(name=>{assert.ok(modules[name],name);return modules[name];},exports);let ui;
 await act(async()=>{ui=render(React.createElement(exports.FleetWorkspaceBoundary,null,React.createElement('p',null,'Existing application activity preserved')));});assert.ok(ui.getByText('Existing application activity preserved'));assert.equal(ui.queryByLabelText('Fleet data source'),null);
});
