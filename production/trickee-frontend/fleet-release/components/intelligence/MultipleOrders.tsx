"use client";
import React,{useEffect,useRef,useState} from 'react';
import {Button} from '@/fleet-release/components/ui/Button';
import {api} from '@/lib/api';
import {activeFleetWorkspace} from '@/fleet-release/lib/fleet-workspace-session';
import {createDecisionRunCache,runCachedDecisionSteps} from '@/fleet-release/lib/decision-run-cache.mjs';
import {decisionContext,orderDecisionSteps,parseSelectedOrders,MAX_SELECTED_ORDERS,type OrderEntry,type OrderInput} from '@/fleet-release/lib/decision-orders';
import {useOperationalResult} from '@/fleet-release/hooks/useOperationalResult';
import {subscribeOperationalWithdrawals} from '@/fleet-release/lib/supervisor-state';
import {operationalMono} from '@/fleet-release/lib/operational-evidence';
import {AUTH_SESSION_EVENT,isAuthSessionEvent} from '@/lib/auth-storage';
import type {Driver,Vehicle} from '@/fleet-release/types';

function OrderPreview({scope,vehicleId,responses,timing,drivers}:{scope:string;vehicleId?:string;responses:any;timing:{wall:number;mono:number};drivers:Driver[]}){
 const {begin:beginWait,receive:receiveWait,data:waitData,error:waitError}=useOperationalResult<any>(scope+'/wait',vehicleId);
 const {begin:beginOrder,receive:receiveOrder,data:orderData,error:orderError}=useOperationalResult<any>(scope+'/order',null,true);
 const {begin:beginCharging,receive:receiveCharging,data:chargingData,error:chargingError}=useOperationalResult<any>(scope+'/charging',vehicleId,true);
 useEffect(()=>{
  if(!responses)return;
  // Keep network elapsed time in the existing evidence checks; rendering must not restart its lifetime.
  receiveWait({...beginWait(),...timing},responses.wait.result);
  receiveOrder({...beginOrder(),...timing},responses.order.result);
  receiveCharging({...beginCharging(),...timing},responses.charging.result);
 },[responses,timing,beginWait,receiveWait,beginOrder,receiveOrder,beginCharging,receiveCharging]);
 const driver=drivers.find(row=>row.id===orderData?.assigned_driver_id);
 return <div className="mt-3 space-y-2 text-sm">
  <p className="text-xs text-text-dim">Request receipt: {Object.values(responses||{}).filter((r:any)=>r.result?.success).length} of 3 requests completed. Guidance is checked separately below.</p>
  <dl className="grid gap-3 sm:grid-cols-3"><div><dt className="text-xs text-text-dim">Wait</dt><dd>{waitData?`${waitData.estimated_wait_min??waitData.wait_min??'Needs verification'} min`:'Needs fresh evidence'}</dd></div><div><dt className="text-xs text-text-dim">Assignment candidate</dt><dd>{driver?.full_name||driver?.driver_code||'Needs review'}</dd></div><div><dt className="text-xs text-text-dim">Charging</dt><dd>{chargingData?.message||'Needs fresh evidence'}</dd></div></dl>
  {(waitError||orderError||chargingError)&&<p role="status" className="text-xs text-text-dim">{waitError||orderError||chargingError}</p>}
 </div>;
}

export function MultipleOrders({input,onEdit,drivers,vehicles,fleetLive,liveMap,driverId,accountScope,enabled,blocked,onRunningChange,refreshHistory}:{input:OrderInput;onEdit:(input:OrderInput)=>void;drivers:Driver[];vehicles:Vehicle[];fleetLive:any;liveMap:any;driverId:string;accountScope:string;enabled:boolean;blocked:boolean;onRunningChange:(value:boolean)=>void;refreshHistory:()=>Promise<boolean>}){
 const [entries,setEntries]=useState<OrderEntry[]>([]);const nextKey=useRef(1);
 const [running,setRunning]=useState(false);const busy=useRef(false);const mounted=useRef(false);const stop=useRef(false);const generation=useRef(0);
 const caches=useRef(new Map<string,ReturnType<typeof createDecisionRunCache>>());
 let context:ReturnType<typeof decisionContext>|null=null;
 try{context=decisionContext(drivers,vehicles,fleetLive,liveMap,driverId);}catch{}
 const contextKey=JSON.stringify([accountScope,enabled,context]);const currentKey=useRef(contextKey);currentKey.current=contextKey;
 const [receipt,setReceipt]=useState<{scope:string;responses:Record<string,{inputKey:string;outcomes:any;timing:{wall:number;mono:number}}>;message:string;error:string}|null>(null);
 const visible=receipt?.scope===contextKey?receipt:null;
 const update=(patch:Partial<NonNullable<typeof receipt>>)=>setReceipt(current=>({...{scope:contextKey,responses:{},message:'',error:''},...(current?.scope===contextKey?current:{}),...patch}));
 const currentId=input.orderId.trim();const existing=entries.find(entry=>entry.input.orderId.trim()===currentId);const locked=running||blocked;
 const clearCaches=React.useCallback(()=>{for(const cache of caches.current.values())cache.clear();caches.current.clear();},[]);
 const retire=React.useCallback(()=>{generation.current++;clearCaches();},[clearCaches]);
 const vehicleId=context?.vehicleId;
 useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;retire();onRunningChange(false);};},[onRunningChange,retire]);
 useEffect(()=>{retire();},[contextKey,retire]);
 useEffect(()=>subscribeOperationalWithdrawals((reason,fault,subject)=>{
  if(reason==='current_snapshot'||(subject&&vehicleId&&subject!==vehicleId)||(fault?.vehicle_id&&vehicleId&&fault.vehicle_id!==vehicleId))return;
  retire();
 }),[vehicleId,retire]);
 useEffect(()=>{
  const inactive=()=>{if(document.visibilityState!=='visible'||navigator.onLine===false)retire();};
  const sessionChanged=(event:Event)=>{if(isAuthSessionEvent(event))retire();};
  document.addEventListener('visibilitychange',inactive);window.addEventListener('offline',inactive);window.addEventListener(AUTH_SESSION_EVENT,sessionChanged);window.addEventListener('storage',sessionChanged);
  return()=>{document.removeEventListener('visibilitychange',inactive);window.removeEventListener('offline',inactive);window.removeEventListener(AUTH_SESSION_EVENT,sessionChanged);window.removeEventListener('storage',sessionChanged);};
 },[retire]);

 const addOrder=()=>{
  try{
   parseSelectedOrders([{key:'draft',input,selected:true}]);
   if(!existing&&entries.length>=MAX_SELECTED_ORDERS)throw new Error(`Keep at most ${MAX_SELECTED_ORDERS} orders in this selection.`);
   const copy={...input,orderId:currentId};
   if(existing){caches.current.get(existing.key)?.clear();setEntries(rows=>rows.map(row=>row.key===existing.key?{...row,input:copy}:row));}
   else setEntries(rows=>[...rows,{key:String(nextKey.current++),input:copy,selected:true}]);
   update({error:'',message:existing?`Updated ${currentId}.`:`Added ${currentId}.`});
  }catch(error){update({error:error instanceof Error?error.message:'Enter valid order details.'});}
 };
 const evaluate=async()=>{
  if(busy.current||blocked||!enabled)return;
  let selected:ReturnType<typeof parseSelectedOrders>;
  try{selected=parseSelectedOrders(entries);if(!context)throw new Error('Select a mapped vehicle with valid evidence before evaluating orders.');}
  catch(error){update({error:error instanceof Error?error.message:'Check the selected orders.'});return;}
  const requested=contextKey;const run=generation.current;const selectedContext=context!;busy.current=true;stop.current=false;setRunning(true);onRunningChange(true);update({error:'',message:`Evaluating ${selected.length} selected orders…`});let completed=0;let newResponses=false;
  try{
   for(const entry of selected){
    if(stop.current||!mounted.current||run!==generation.current||requested!==currentKey.current||document.visibilityState!=='visible'||navigator.onLine===false)break;
    let cache=caches.current.get(entry.key);if(!cache){cache=createDecisionRunCache();caches.current.set(entry.key,cache);}
    const steps=orderDecisionSteps(api,selectedContext,entry.payload,Boolean(activeFleetWorkspace()));
    const timing={wall:Date.now(),mono:operationalMono()};
    const outcomes=await runCachedDecisionSteps(cache,steps);
    if(!mounted.current||run!==generation.current||requested!==currentKey.current)return;
    completed++;newResponses ||= steps.some(step=>outcomes[step.id].result?.success&&!outcomes[step.id].cached);
    setReceipt(current=>({scope:requested,message:`Evaluated ${completed} of ${selected.length} selected orders.`,error:'',responses:{...(current?.scope===requested?current.responses:{}),[entry.key]:{inputKey:JSON.stringify(entry.input),outcomes,timing}}}));
   }
   if(mounted.current&&run===generation.current&&requested===currentKey.current){
    const refreshed=newResponses?await refreshHistory():true;
    if(mounted.current&&run===generation.current&&requested===currentKey.current)update({message:stop.current?`Stopped after ${completed} orders. Remaining orders were not evaluated.`:`Evaluated ${completed} orders. Review each request receipt and checked guidance below.`,error:refreshed?'':'Decision history could not be refreshed.'});
   }
  }catch(error){if(mounted.current&&requested===currentKey.current)update({error:error instanceof Error?error.message:'Unable to evaluate selected orders.'});}
  finally{busy.current=false;if(mounted.current){setRunning(false);onRunningChange(false);}}
 };

 return <section aria-label="Multiple order selection" className="mt-5 space-y-4 border-t border-bg-border pt-4">
  <p className="text-sm text-text-dim">Add orders from the editor, then choose which to evaluate. Each is evaluated independently, up to 10 per run. Results do not reserve a driver or approve a combined route or shared battery budget.</p>
  <div className="flex flex-wrap items-center gap-3"><Button type="button" variant="outline" disabled={locked||(!existing&&entries.length>=MAX_SELECTED_ORDERS)} onClick={addOrder}>{existing?'Update order':'Add order'}</Button><Button type="button" disabled={locked||!entries.some(row=>row.selected)} onClick={()=>void evaluate()}>Evaluate selected orders ({entries.filter(row=>row.selected).length})</Button>{running&&<Button type="button" variant="outline" onClick={()=>{stop.current=true;update({message:'Stopping after the current order…'});}}>Stop evaluation</Button>}</div>
  {visible?.error&&<p role="alert" className="text-sm text-accent-red">{visible.error}</p>}{visible?.message&&<p role="status" className="text-sm text-text-dim">{visible.message}</p>}
  {!entries.length?<p className="text-sm text-text-dim">No orders added. Complete the editor and choose Add order.</p>:<>
   <label className="flex items-center gap-2 text-sm"><input type="checkbox" aria-label="Select all orders" disabled={locked} checked={entries.every(row=>row.selected)} onChange={event=>setEntries(rows=>rows.map(row=>({...row,selected:event.target.checked})))}/>Select all orders</label>
   <div className="space-y-3">{entries.map(entry=>{const result=visible?.responses[entry.key];const outcomes=result?.inputKey===JSON.stringify(entry.input)?result.outcomes:null;return <article key={entry.key} aria-label={`Order ${entry.input.orderId}`} className="rounded-lg border border-bg-border p-3">
    <div className="flex flex-wrap items-center justify-between gap-3"><label className="flex items-center gap-2 font-semibold"><input type="checkbox" aria-label={`Select order ${entry.input.orderId}`} disabled={locked} checked={entry.selected} onChange={event=>setEntries(rows=>rows.map(row=>row.key===entry.key?{...row,selected:event.target.checked}:row))}/>{entry.input.orderId}</label><div className="flex gap-2"><Button type="button" size="sm" variant="outline" disabled={locked} onClick={()=>onEdit({...entry.input})}>Edit</Button><Button type="button" size="sm" variant="ghost" disabled={locked} onClick={()=>{caches.current.get(entry.key)?.clear();caches.current.delete(entry.key);setEntries(rows=>rows.filter(row=>row.key!==entry.key));}}>Remove</Button></div></div>
    <p className="mt-2 text-xs text-text-dim">{entry.input.distanceKm} km · Preparation {entry.input.waitMinutes} min · Required range {entry.input.requiredRangeKm} km</p>
    {outcomes&&<OrderPreview scope={contextKey+entry.key+JSON.stringify(entry.input)} vehicleId={context?.vehicleId} responses={outcomes} timing={result!.timing} drivers={drivers}/>}
   </article>;})}</div>
  </>}
 </section>;
}
