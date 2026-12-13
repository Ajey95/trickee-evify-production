"use client";
import React,{createContext,useContext,useEffect,useLayoutEffect,useMemo,useState} from 'react';
import {usePathname} from 'next/navigation';
import {useAuth} from '@/fleet-release/components/FleetAuthBridge';
import {api} from '@/lib/api';
import {createFleetWorkspace} from '@/fleet-release/lib/fleet-workspace';
import {installFleetWorkspace} from '@/fleet-release/lib/fleet-workspace-session';
import {readAuthSessionVersion,AUTH_SESSION_EVENT} from '@/lib/auth-storage';
import type {FleetDataset} from '@/fleet-release/types/fleet-dataset';
import {SourceDetails} from '@/components/activity/ActivityEvidence';
const routes=['/fleet','/vehicle','/trips','/map','/ai','/decisions','/routes','/schedule','/impact','/scorecards','/reports','/alerts','/data-quality'];
const Context=createContext<{data:FleetDataset;setWindow:(start:string,end:string)=>void;refresh?:()=>void;period?:{start:string;end:string}}|null>(null);
export const useFleetWorkspace=()=>useContext(Context);

export function FleetWorkspaceBoundary({children}:{children:React.ReactNode}){
 const {user,status,reauthorizing}=useAuth();const path=usePathname();
 const selected=(user?.role==='fleet_operator'||user?.role==='trickee_admin')&&routes.some(r=>path===r||path.startsWith(r+'/'));
 const lightweight=path==='/schedule';
 const enabled=selected&&status==='authenticated'&&!reauthorizing;
 const [epoch,changeEpoch]=useState(0);
 useEffect(()=>{const update=()=>changeEpoch(n=>n+1);window.addEventListener(AUTH_SESSION_EVENT,update);window.addEventListener('storage',update);return()=>{window.removeEventListener(AUTH_SESSION_EVENT,update);window.removeEventListener('storage',update);};},[]);
 const [range,setRange]=useState({start:'2026-10-26',end:'2026-12-06'});
 const [draft,setDraft]=useState(range);const [retry,setRetry]=useState(0);
 const scope=JSON.stringify([lightweight,enabled,user?.id,user?.role,user?.fleet_id,readAuthSessionVersion(),epoch,range,retry]);
 const [loaded,setLoaded]=useState<{scope:string;data:FleetDataset|null;error:string}|null>(null);
 const [installed,setInstalled]=useState('');
 useEffect(()=>{if(!enabled)return;let active=true;(lightweight?api.fleet.weekCatalog(range.start,range.end):api.fleet.dataset(range.start,range.end)).then(r=>{if(active)setLoaded({scope,data:r.success?r.data:null,error:r.success?'':r.error||'Unable to load the Finance dataset'});}).catch(()=>{if(active)setLoaded({scope,data:null,error:'Unable to load the Finance dataset. Retry this period.'});});return()=>{active=false;};},[enabled,scope,range,lightweight]);
 const data=loaded?.scope===scope?loaded.data:null;
 const error=loaded?.scope===scope?loaded.error:'';
 const adapter=useMemo(()=>data?.vehicles.length?createFleetWorkspace(data,scope):null,[data,scope]);
 useLayoutEffect(()=>{if(!enabled||!adapter||!user)return;const remove=installFleetWorkspace({workspace:adapter,user,version:readAuthSessionVersion()});setInstalled(scope);return remove;},[enabled,adapter,user,scope]);
 if(!selected)return children;
 if(enabled&&data&&data.vehicles.length===0)return children;
 if(!enabled)return <p role="status" className="p-6">Checking fleet access…</p>;
 const update=(start:string,end:string)=>{setDraft({start,end});setRange({start,end});};
 return <div>
  {!lightweight&&<aside className="border-b border-bg-border bg-bg-card px-4 pb-3 pt-[80px] text-xs text-text-dim md:pl-[256px] 2xl:pr-[280px]" aria-label="Fleet data source">
   <p><strong>Shared vehicle activity ledger.</strong> Provider-recorded observations, inferred movement and estimated work use the same financial and battery records.</p>
   {data?.vehicles[0]&&<SourceDetails period={data.signal_quality_summary?.source_period?.end?data.signal_quality_summary.source_period:data.provider_period||data.vehicles[0].provider_period} revision={data.vehicles[0].source_signals?.source_revision||data.vehicles[0].activity_revision} reportingAt={data.vehicles[0].reporting_at} note="Each vehicle retains its own source period and quality checks. Provider readings and planning assumptions are labelled separately in their source explanations. Geographic meaning remains unconfirmed; these records do not authorise vehicle commands."/>}
   <form className="mt-2 flex flex-wrap items-end gap-2" onSubmit={e=>{e.preventDefault();update(draft.start,draft.end);}}>
    <label>Fleet period from <input aria-label="Fleet period start" type="date" required value={draft.start} max={draft.end} onChange={e=>setDraft({...draft,start:e.target.value})} className="rounded border border-bg-border bg-bg-primary p-1"/></label>
    <label>to <input aria-label="Fleet period end" type="date" required value={draft.end} min={draft.start} onChange={e=>setDraft({...draft,end:e.target.value})} className="rounded border border-bg-border bg-bg-primary p-1"/></label>
    <button className="rounded border border-bg-border p-1" type="submit">Apply across fleet screens</button>
    <button className="rounded border border-bg-border p-1" type="button" onClick={()=>setRetry(n=>n+1)}>Refresh dataset</button>
   </form>
   {loaded?.scope===scope&&loaded.error&&<p role="alert">{loaded.error} · Older fleet records remain excluded.</p>}
  </aside>}
  {data&&adapter&&installed===scope?<Context.Provider value={{data,setWindow:update,period:range,refresh:()=>setRetry(n=>n+1)}}><React.Fragment key={scope}>{children}</React.Fragment></Context.Provider>:error?<section className="space-y-3 p-6" aria-label="Fleet load failed">
   <h1 className="text-xl font-semibold">Fleet data could not load</h1>
   <p className="text-sm text-text-dim">Your saved fleet data is unchanged. Retry the request to load the dashboard.</p>
   <button type="button" className="rounded border border-bg-border px-3 py-2" onClick={()=>setRetry(n=>n+1)}>Retry loading fleet</button>
  </section>:<p role="status" className="p-6">{lightweight?'Loading vehicle planning context…':'Loading the shared Finance fleet dataset…'}</p>}
 </div>;
}
