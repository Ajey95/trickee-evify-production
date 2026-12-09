"use client";
import {ReportSettings} from "./ReportSettings";
import React, { createContext, useContext, useEffect, useState } from "react";
import Link from "next/link";
import {usePathname} from "next/navigation";
import {FinanceAttention} from "./FinanceAttention";
import { useAuth } from "@/components/AuthProvider";
import { financeApi } from "@/lib/finance-api";
import type { FinancePartner } from "@/types/finance";
import { RefreshCw, ShieldCheck } from "lucide-react";
import { NotificationBell } from "@/components/layout/NotificationBell";
import { ReplayControls } from "./ReplayControls";

export const inputClass = "w-full rounded-lg border border-bg-border bg-bg-primary px-3 py-2.5 text-sm text-text-primary outline-none focus:border-accent-teal";
export const panelClass = "rounded-2xl border border-bg-border bg-bg-card p-5 sm:p-6";
type Selection = {partnerId:string; start:string; end:string};
type Workspace = Selection & {partner: FinancePartner|undefined; revision:number; query:string;asOf?:string};
const Context = createContext<Workspace>({partnerId:"",partner:undefined,start:"",end:"",revision:0,query:""});
export const useFinance = () => useContext(Context);
export function FinanceWorkspace({children}:{children:React.ReactNode}) {
  const {user, reauthorizing} = useAuth();
  const pathname=usePathname();
  const [partners,setPartners] = useState<FinancePartner[]>([]);
  const [selection,select] = useState<Selection>({partnerId:"",start:"",end:""});
  const [error,setError] = useState("");
  const [revision,refresh] = useState(0);
  const [replayClock,setReplayClock]=useState<{partnerId:string;cutoff?:string}|null>(null);
  const {partnerId,start,end} = selection;
  const partner = partners.find(p=>p.id===partnerId);
  const query = new URLSearchParams({partner_id:partnerId,start,end}).toString();
  const choose = (next:Selection) => {
    select(next);
    const url = new URL(window.location.href);
    for (const [key,value] of Object.entries({partner_id:next.partnerId,start:next.start,end:next.end})) {
      if(value) url.searchParams.set(key,value); else url.searchParams.delete(key);
    }
    window.history.replaceState(window.history.state,"",url);
  };
  useEffect(()=>{
    const c = new AbortController();
    setPartners([]); select({partnerId:"",start:"",end:""});
    financeApi.partners(c.signal).then(list=>{
      if(c.signal.aborted) return;
      setPartners(list); setError("");
      const params = new URLSearchParams(window.location.search);
      const chosen = list.find(p=>p.id===params.get("partner_id")&&p.is_active)||list.find(p=>p.is_active&&p.history)||list.find(p=>p.is_active);
      select({partnerId:chosen?.id||"",start:params.get("start")||chosen?.history?.start||"",end:params.get("end")||chosen?.history?.end||""});
    }).catch(e=>{if(!c.signal.aborted)setError(e.message);});
    return ()=>c.abort();
  },[user?.id, reauthorizing]);
  useEffect(()=>{
    const back = ()=>{
      const params = new URLSearchParams(window.location.search);
      const chosen=partners.find(p=>p.id===params.get("partner_id")&&p.is_active)||partners.find(p=>p.is_active&&p.history)||partners.find(p=>p.is_active);
      select({partnerId:chosen?.id||"",start:params.get("start")||chosen?.history?.start||"",end:params.get("end")||chosen?.history?.end||""});
    };
    window.addEventListener("popstate",back);
    return ()=>window.removeEventListener("popstate",back);
  },[partners]);
  useEffect(()=>{
    const timer=setInterval(()=>{if(document.visibilityState==="visible"&&navigator.onLine)refresh(n=>n+1);},60_000);
    const updated=()=>refresh(n=>n+1);window.addEventListener("trickee:finance-refresh",updated);
    return ()=>{clearInterval(timer);window.removeEventListener("trickee:finance-refresh",updated);};
  },[]);
  return <Context.Provider value={{...selection,partner,revision,query,asOf:replayClock?.partnerId===partnerId?replayClock.cutoff:undefined}}><div className="space-y-6">
    <header className="flex flex-wrap items-start justify-between gap-4">
      <div><div className="mb-2 flex items-center gap-2 text-sm text-accent-teal"><ShieldCheck size={16}/>Finance</div><h1 className="text-3xl font-semibold tracking-tight">Finance intelligence</h1><p className="mt-2 text-sm text-text-dim">OEM portfolio, evidence and permitted financial summaries.</p></div>
      <div className="flex gap-2">{partnerId&&!reauthorizing&&<NotificationBell key={`${user?.id}:${partnerId}`} partnerId={partnerId}/>}<button aria-label="Refresh finance data" onClick={()=>refresh(n=>n+1)} className="rounded-lg border border-bg-border p-3"><RefreshCw size={18}/></button></div>
    </header>
    <div className="flex flex-wrap gap-3">
      <label className="min-w-52 flex-1 text-xs text-text-dim">Finance company<select className={inputClass+" mt-1"} value={partnerId} onChange={e=>{const p=partners.find(p=>p.id===e.target.value);choose({partnerId:e.target.value,start:p?.history?.start||"",end:p?.history?.end||""});}}><option value="">Select company</option>{partners.map(p=><option key={p.id} value={p.id} disabled={!p.is_active}>{p.name}{!p.is_active?" (disabled)":""}</option>)}</select></label>
      <label className="text-xs text-text-dim">From date<input type="date" className={inputClass+" mt-1"} value={start.slice(0,10)} onChange={e=>choose({...selection,start:e.target.value})}/></label>
      <label className="text-xs text-text-dim">Through date<input type="date" className={inputClass+" mt-1"} value={end.slice(0,10)} onChange={e=>choose({...selection,end:e.target.value})}/></label>
    </div>
    <p className="text-xs text-text-dim">Reporting timezone: {partner?.timezone||"Select a company"}. {partner?.history?"Historical provider data · imported period selected by default. This is not live driving guidance.":"No historical import selected."}</p>
    {partnerId&&!reauthorizing&&<ReplayControls key={`replay:${user?.id}:${partnerId}`} partnerId={partnerId} controller={user?.role==='trickee_admin'&&user.access_mode!=='read_only'} changed={state=>{setReplayClock({partnerId,cutoff:state?.cutoff});refresh(n=>n+1);}}/>}
    <nav className="flex flex-wrap gap-5 border-b border-bg-border pb-3 text-sm">{[["/finance","Portfolio"],["/finance/attention","Needs attention"],["/finance/shared","Driver-shared summaries"],["/finance/earnings","Daily earnings"],["/finance/recommendations","Insurance reviews"]].map(([path,label])=><Link key={path} href={`${path}?${query}`}>{label}</Link>)}{user?.role==="trickee_admin"&&<Link href="/admin#finance-management">Manage finance</Link>}</nav>
    {pathname==="/finance"&&partnerId&&!reauthorizing&&<FinanceAttention key={`payments:${user?.id}:${partnerId}`} compact/>}
    {error?<div role="alert" className={panelClass}>{error}</div>:!partnerId||reauthorizing?<div className={panelClass}>Select an active, assigned finance company.</div>:<React.Fragment key={`${user?.id}:${partnerId}`}>{children}</React.Fragment>}
    {partnerId&&!reauthorizing&&(user?.role==="finance_partner"||user?.role==="trickee_admin")&&<ReportSettings key={`email:${user.id}:${partnerId}`}/>}
  </div></Context.Provider>;
}
export function EmptyChart({message="No observations for this period"}:{message?:string}) {return <div className="grid min-h-40 place-items-center rounded-xl border border-dashed border-bg-border p-6 text-center text-sm text-text-dim">{message}</div>;}
