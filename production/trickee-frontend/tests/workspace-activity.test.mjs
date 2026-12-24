import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import React, {act} from 'react';
import * as runtime from 'react/jsx-runtime';
import {JSDOM} from 'jsdom';
import ts from 'typescript';

const dom = new JSDOM('<html><body></body></html>', {url:'http://localhost/fleet'});
globalThis.window=dom.window; globalThis.document=dom.window.document;
globalThis.IS_REACT_ACT_ENVIRONMENT=true;
Object.defineProperty(globalThis,'navigator',{value:dom.window.navigator,configurable:true});
const {render,cleanup,fireEvent,waitFor}=await import('@testing-library/react');
test.afterEach(cleanup); test.after(()=>dom.window.close());
function load(file,modules) {
  const out={};
  const code=ts.transpileModule(readFileSync(new URL('../components/'+file,import.meta.url),'utf8'),{
    compilerOptions:{module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.ReactJSX,target:ts.ScriptTarget.ES2022,esModuleInterop:true},
  }).outputText;
  new Function('exports','require',code)(out,id=>id==='react'?React:id==='react/jsx-runtime'?runtime:modules[id]);
  return out;
}
const routes=[{href:'/fleet',label:'Fleet Overview'},{href:'/map',label:'Live Map'}];

test('admin tools are hidden from the sidebar and retain admin-only route permissions',()=>{
  const roles=load('../lib/roles.ts');
  const hidden=['/observability','/gps-pilot','/model-drift','/admin'];
  const visible=roles.routesForRole('trickee_admin').map(route=>route.href);
  const fleet=roles.routesForRole('fleet_operator').map(route=>route.href);
  assert.deepEqual(visible,fleet);
  for(const href of hidden) {
    assert(!visible.includes(href));
    const route=roles.ROLE_ROUTES.find(route=>route.href===href);
    assert(route);
    assert(roles.canAccess('trickee_admin',route.roles));
    assert(!roles.canAccess('fleet_operator',route.roles));
  }
  for(const href of ['/finance','/fleet','/map','/trips','/data-quality']) {
    assert(visible.includes(href));
  }
});

test('focused usage pauses when hidden, follows navigation and ignores another cached account',async()=>{
  let path='/fleet',visible='visible',focused=true,profile={id:'u'};
  const calls=[], intervals=new Map(); let timerId=0;
  const oldSet=window.setInterval,oldClear=window.clearInterval;
  window.setInterval=fn=>{intervals.set(++timerId,fn);return timerId;};
  window.clearInterval=id=>intervals.delete(id);
  Object.defineProperty(document,'visibilityState',{configurable:true,get:()=>visible});
  document.hasFocus=()=>focused;
  const {WorkspaceActivity}=load('WorkspaceActivity.tsx',{
    'next/navigation':{usePathname:()=>path},'@/lib/roles':{ROLE_ROUTES:routes},
    '@/lib/auth-storage':{readCachedProfile:()=>profile,readAuthSessionVersion:()=>1,isAuthSessionEvent:()=>false},
    '@/lib/api':{fetcher:async(url,options)=>{calls.push({url,...JSON.parse(options.body)});return {success:true};}},
  });
  const view=render(React.createElement(WorkspaceActivity,{userId:'u'}));
  try {
    await waitFor(()=>assert.equal(calls.length,1));
    assert.deepEqual(calls[0],{url:'/auth/activity',dashboard:'fleet',leaving:false});
    visible='hidden'; fireEvent(document,new window.Event('visibilitychange'));
    await waitFor(()=>assert.equal(calls.at(-1).leaving,true));
    const paused=calls.length; for(const tick of intervals.values())tick();
    assert.equal(calls.length,paused);
    visible='visible'; focused=true; fireEvent(window,new window.Event('focus'));
    await waitFor(()=>assert.equal(calls.at(-1).leaving,false));
    path='/map'; view.rerender(React.createElement(WorkspaceActivity,{userId:'u'}));
    await waitFor(()=>assert.equal(calls.at(-1).dashboard,'map'));
    assert(calls.some(c=>c.dashboard==='fleet' && c.leaving));
    profile={id:'other'}; const before=calls.length;
    for(const tick of intervals.values())tick();
    assert.equal(calls.length,before);
    view.unmount(); assert.equal(intervals.size,0);
  } finally {view.unmount();window.setInterval=oldSet;window.clearInterval=oldClear;}
});

test('same-template page changes serialize leave and enter, and queued old sessions are discarded',async()=>{
  let path='/vehicle/first',version=1;
  const calls=[];
  Object.defineProperty(document,'visibilityState',{configurable:true,value:'visible'});
  document.hasFocus=()=>true;
  const {WorkspaceActivity}=load('WorkspaceActivity.tsx',{
    'next/navigation':{usePathname:()=>path},'@/lib/roles':{ROLE_ROUTES:[{href:'/vehicle',label:'Vehicle'}]},
    '@/lib/auth-storage':{readCachedProfile:()=>({id:'u'}),readAuthSessionVersion:()=>version,isAuthSessionEvent:()=>false},
    '@/lib/api':{fetcher:(url,options)=>new Promise(resolve=>calls.push({url,...JSON.parse(options.body),resolve}))},
  });
  const view=render(React.createElement(WorkspaceActivity,{userId:'u'}));
  await waitFor(()=>assert.equal(calls.length,1));
  path='/vehicle/second'; view.rerender(React.createElement(WorkspaceActivity,{userId:'u'}));
  await act(async()=>new Promise(resolve=>setTimeout(resolve,15)));
  assert.equal(calls.length,1,'new page must wait for the outstanding heartbeat');
  await act(async()=>calls[0].resolve({success:true}));
  await waitFor(()=>assert.equal(calls.length,2));
  assert.equal(calls[1].leaving,true);
  assert.equal(calls[1].dashboard,'vehicle/detail');
  await act(async()=>calls[1].resolve({success:true}));
  await waitFor(()=>assert.equal(calls.length,3));
  assert.equal(calls[2].leaving,false);
  assert.equal(calls[2].dashboard,'vehicle/detail');
  assert(!JSON.stringify(calls).includes('/first') && !JSON.stringify(calls).includes('/second'));
  path='/vehicle/third'; view.rerender(React.createElement(WorkspaceActivity,{userId:'u'}));
  await act(async()=>new Promise(resolve=>setTimeout(resolve,15)));
  version=2;
  await act(async()=>calls[2].resolve({success:true}));
  await act(async()=>new Promise(resolve=>setTimeout(resolve,15)));
  assert.equal(calls.length,3,'queued pings must not bind to a new login of the same user');
  view.unmount();
});

test('activity dialog shows server totals and IST, supports close and retries failures',async()=>{
  window.HTMLDialogElement.prototype.showModal=function(){this.setAttribute('open','');};
  window.HTMLDialogElement.prototype.close=function(){this.removeAttribute('open');this.dispatchEvent(new window.Event('close'));};
  const result={online:true,last_login:'2026-12-17T07:00:00Z',last_active:'2026-12-17T07:00:30Z',
    active_seconds:30,dashboards:{fleet:{visits:2,seconds:30}},sessions:[]};
  let fail=true; const requests=[];
  const {UserActivity}=load('UserActivity.tsx',{
    'lucide-react':{Activity:()=>null,X:()=>null},'@/lib/roles':{ROLE_ROUTES:routes},
    '@/lib/api':{fetcher:async(url,options)=>{requests.push({url,options});return fail?{success:false,error:'Connection failed'}:{success:true,data:result};}},
  });
  const view=render(React.createElement(UserActivity,{id:'user-1',email:'user@example.com'}));
  fireEvent.click(view.getByRole('button',{name:'View activity for user@example.com'}));
  await waitFor(()=>assert.match(view.getByRole('alert').textContent,/Connection failed/));
  fail=false; fireEvent.click(view.getByRole('button',{name:'Retry'}));
  await waitFor(()=>assert(view.getByText('Fleet Overview')));
  assert(view.getByText('2 visits')); assert.match(view.container.textContent,/12:30/);
  assert.equal(requests[0].url,'/admin/users/user-1/activity');
  assert.equal(requests[0].options.cache,'no-store');
  assert.equal(requests[0].options.cacheTtlMs,0);
  await act(async()=>fireEvent.click(view.getByRole('button',{name:'Close activity'})));
  assert.equal(view.container.querySelector('dialog').hasAttribute('open'),false);
  assert.equal(requests.at(-1).options.signal.aborted,true);
});

test('live roster refreshes status and current page without navigation and filters by email',async()=>{
  const original=window.setTimeout;
  let refresh,online=false;
  window.setTimeout=(fn,ms,...args)=>{
    if(ms===3000){refresh=fn;return 123456;}
    return original(fn,ms,...args);
  };
  const {LiveActivity}=load('UserActivity.tsx',{
    'lucide-react':{Activity:()=>null,X:()=>null},'@/lib/roles':{ROLE_ROUTES:routes},
    '@/lib/api':{fetcher:async(url,options)=>{
      assert.equal(url,'/admin/activity');
      assert.equal(options.cache,'no-store');
      return {success:true,data:[
        {id:'a',email:'a@example.com',sessions:[]},
        {id:'b',email:'b@example.com',sessions:[{login:'2026-12-17T07:00:00Z',duration:3661,
          state:online?'online':'idle',dashboard:online?'finance/reports':null}]},
      ]};
    }},
  });
  try {
    const view=render(React.createElement(LiveActivity));
    await waitFor(()=>assert(view.getByText('Never')));
    assert.equal(view.getAllByText('Offline').length,2);
    online=true;
    await act(async()=>refresh());
    assert(view.getByText('Finance / Reports'));
    assert(view.getByText('01:01:01'));
    fireEvent.change(view.getByRole('searchbox'),{target:{value:'b@'}});
    assert.equal(view.queryByText('a@example.com'),null);
    online=false;
    await act(async()=>refresh());
    assert(view.getByText('Offline'));
    assert.equal(view.queryByText('Finance / Reports'),null);
  } finally {window.setTimeout=original;}
});
