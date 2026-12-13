import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import React,{act} from 'react';
import * as jsxRuntime from 'react/jsx-runtime';
import {JSDOM} from 'jsdom';
import ts from 'typescript';

const dom=new JSDOM('<html><body></body></html>',{url:'http://localhost/login'});
globalThis.window=dom.window;globalThis.document=dom.window.document;globalThis.IS_REACT_ACT_ENVIRONMENT=true;
Object.defineProperty(globalThis,'navigator',{value:dom.window.navigator,configurable:true});
const {render,fireEvent,cleanup}=await import('@testing-library/react');
test.afterEach(cleanup);test.after(()=>dom.window.close());

const session={access_token:'isolated-fixture-access',refresh_token:'isolated-fixture-refresh',user:{role:'fleet_operator',access_mode:'read_only'}};
const issued=(id='challenge',expires=600)=>({success:true,data:{challenge_id:id,expires_in_seconds:expires,resend_after_seconds:0,message:'If approved, a code will arrive.'}});
function harness({send=async()=>issued(),verify=async()=>({success:true,data:session}),disabled=false}={}){
 const requests=[],verifications=[],accepted=[],busy=[];
 const modules={react:React,'react/jsx-runtime':jsxRuntime,'@/lib/api':{api:{auth:{requestEmailOtp:(...args)=>{requests.push(args);return send(...args);},verifyEmailOtp:(...args)=>{verifications.push(args);return verify(...args);}}}},'@/components/ui/Button':{Button:props=>React.createElement('button',props)}};
 const exports={};const source=ts.transpileModule(readFileSync(new URL('../components/EmailOtpLogin.tsx',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.ReactJSX,target:ts.ScriptTarget.ES2022,esModuleInterop:true}}).outputText;
 new Function('exports','require',source)(exports,id=>modules[id]);
 const view=render(React.createElement(exports.EmailOtpLogin,{disabled,onSession:async data=>accepted.push(data),onBusyChange:value=>busy.push(value)}));
 return {view,requests,verifications,accepted,busy};
}
async function sendCode(h,email='VIEWER@EXAMPLE.COM'){
 fireEvent.change(h.view.getByLabelText('Work email'),{target:{value:email}});
 await act(async()=>fireEvent.click(h.view.getByRole('button',{name:'Send sign-in code'})));
}

test('email code is keyboard/autofill ready and successful verification preserves the supplied session',async()=>{
 const h=harness();await sendCode(h);
 assert.equal(h.requests[0][0],'viewer@example.com');
 const input=h.view.getByLabelText('6-digit sign-in code');
 assert.equal(document.activeElement,input);assert.equal(input.autocomplete,'one-time-code');
 assert.equal(h.view.getByRole('button',{name:'Verify and sign in'}).disabled,true);
 fireEvent.change(input,{target:{value:'000007'}});
 await act(async()=>fireEvent.click(h.view.getByRole('button',{name:'Verify and sign in'})));
 assert.deepEqual(h.verifications[0].slice(0,3),['viewer@example.com','challenge','000007']);
 assert.equal(h.accepted[0],session);assert.equal(h.view.getByRole('button',{name:'Verify and sign in'}).disabled,true);
 assert.equal(h.busy.at(-1),false);
});

test('invalid or expired code errors do not create a session',async()=>{
 const h=harness({verify:async()=>({success:false,error:'That code is invalid or expired.'})});await sendCode(h);
 fireEvent.change(h.view.getByLabelText('6-digit sign-in code'),{target:{value:'123456'}});
 await act(async()=>fireEvent.click(h.view.getByRole('button',{name:'Verify and sign in'})));
 assert.match(h.view.getByRole('alert').textContent,/invalid or expired/);assert.equal(h.accepted.length,0);
});

test('resending clears the old input and verifies only against the latest challenge',async()=>{
 let n=0;const h=harness({send:async()=>issued('challenge-'+(++n))});await sendCode(h);
 fireEvent.change(h.view.getByLabelText('6-digit sign-in code'),{target:{value:'123456'}});
 await act(async()=>fireEvent.click(h.view.getByRole('button',{name:'Resend code'})));
 assert.equal(h.view.getByLabelText('6-digit sign-in code').value,'');
 fireEvent.change(h.view.getByLabelText('6-digit sign-in code'),{target:{value:'000007'}});
 await act(async()=>fireEvent.click(h.view.getByRole('button',{name:'Verify and sign in'})));
 assert.equal(h.verifications[0][1],'challenge-2');
});

test('changing email cancels a pending resend and ignores its late response',async()=>{
 let finish,n=0;const h=harness({send:()=>++n===1?Promise.resolve(issued()):new Promise(resolve=>finish=resolve)});await sendCode(h);
 await act(async()=>fireEvent.click(h.view.getByRole('button',{name:'Resend code'})));
 fireEvent.click(h.view.getByRole('button',{name:'Use a different email'}));
 assert.equal(h.requests[1][1].aborted,true);
 await act(async()=>finish(issued('retired')));
 assert.ok(h.view.getByLabelText('Work email'));assert.equal(h.view.queryByLabelText('6-digit sign-in code'),null);
});

test('unmount cancels verification without authenticating from a late result',async()=>{
 let finish;const h=harness({verify:()=>new Promise(resolve=>finish=resolve)});await sendCode(h);
 fireEvent.change(h.view.getByLabelText('6-digit sign-in code'),{target:{value:'000007'}});
 await act(async()=>fireEvent.click(h.view.getByRole('button',{name:'Verify and sign in'})));
 h.view.unmount();assert.equal(h.verifications[0][3].aborted,true);
 await act(async()=>finish({success:true,data:session}));assert.equal(h.accepted.length,0);
});

test('Google-in-progress disables email actions and expired codes require resend',async()=>{
 const disabled=harness({disabled:true});assert.equal(disabled.view.getByRole('button',{name:'Send sign-in code'}).disabled,true);cleanup();
 const expired=harness({send:async()=>issued('expired',0)});await sendCode(expired);
 assert.match(expired.view.getByText('Code expired. Request a new code.').textContent,/expired/);
 assert.equal(expired.view.getByRole('button',{name:'Verify and sign in'}).disabled,true);
});

test('mail service failure remains readable and keeps the email form usable',async()=>{
 const h=harness({send:async()=>({success:false,error:'Email sign-in is temporarily unavailable. Google sign-in is still available.'})});await sendCode(h);
 assert.match(h.view.getByRole('alert').textContent,/Google sign-in is still available/);
 assert.equal(h.view.getByRole('button',{name:'Send sign-in code'}).disabled,false);assert.equal(h.accepted.length,0);
});
