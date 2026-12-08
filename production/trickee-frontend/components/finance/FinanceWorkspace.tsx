"use client";
import React, { createContext, useContext, useEffect, useState } from "react";
import Link from "next/link";
import { useAuth } from "@/components/AuthProvider";
import { financeApi } from "@/lib/finance-api";
import type { FinancePartner } from "@/types/finance";
import { RefreshCw, ShieldCheck } from "lucide-react";

export const inputClass = "w-full rounded-lg border border-bg-border bg-bg-primary px-3 py-2.5 text-sm text-text-primary outline-none focus:border-accent-teal";
export const panelClass = "rounded-2xl border border-bg-border bg-bg-card p-5 sm:p-6";
type Workspace = { partnerId: string; partner: FinancePartner | undefined; start: string; end: string; revision: number };
const Context = createContext<Workspace>({partnerId:"",partner:undefined,start:"",end:"",revision:0});
export const useFinance = () => useContext(Context);
export function FinanceWorkspace({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  const [partners,setPartners]=useState<FinancePartner[]>([]);
  const [partnerId,setPartnerId]=useState("");
  const [error,setError]=useState("");
  const [revision,setRevision]=useState(0);
  const [days,setDays]=useState(30);
  const [end,setEnd]=useState(() => new Date().toISOString());
  useEffect(() => {
    const c=new AbortController();
    financeApi.partners(c.signal).then(list => {
      setPartners(list);
      setPartnerId(current => list.some(p=>p.id===current) ? current : list.find(p=>p.is_active)?.id || "");
      setError("");
    }).catch(e=>{if(!c.signal.aborted){setPartners([]);setPartnerId("");setError(e.message);}});
    return ()=>c.abort();
  },[user?.id,revision]);
  useEffect(()=>{const t=setInterval(()=>{if(document.visibilityState==="visible"){setEnd(new Date().toISOString());setRevision(n=>n+1);}},60_000);return ()=>clearInterval(t);},[]);
  const start=new Date(new Date(end).getTime()-days*86400000).toISOString();
  const partner=partners.find(p=>p.id===partnerId);
  return <Context.Provider value={{partnerId,partner,start,end,revision}}>
    <div className="space-y-6">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div><div className="mb-2 flex items-center gap-2 text-sm text-accent-teal"><ShieldCheck size={16}/>Finance</div><h1 className="text-3xl font-semibold tracking-tight">Finance intelligence</h1><p className="mt-2 text-sm text-text-dim">Portfolio activity, driving evidence and insurance insights.</p></div>
        <button aria-label="Refresh finance data" onClick={()=>{setEnd(new Date().toISOString());setRevision(n=>n+1);}} className="rounded-lg border border-bg-border p-3"><RefreshCw size={18}/></button>
      </header>
      <div className="flex flex-wrap gap-3">
        <label className="min-w-52 flex-1 text-xs text-text-dim">Finance company<select className={inputClass+" mt-1"} value={partnerId} onChange={e=>setPartnerId(e.target.value)}><option value="">Select company</option>{partners.map(p=><option key={p.id} value={p.id} disabled={!p.is_active}>{p.name}{!p.is_active?" (disabled)":""}</option>)}</select></label>
        <label className="text-xs text-text-dim">Period<select className={inputClass+" mt-1"} value={days} onChange={e=>setDays(Number(e.target.value))}>{[7,30,90].map(d=><option key={d} value={d}>Last {d} days</option>)}</select></label>
      </div>
      <nav className="flex flex-wrap gap-5 border-b border-bg-border pb-3 text-sm"><Link href="/finance">Portfolio</Link><Link href="/finance/shared">Driver-shared summaries</Link><Link href="/finance/earnings">Daily earnings</Link><Link href="/finance/recommendations">Insurance reviews</Link>{user?.role==="trickee_admin"&&<Link href="/admin#finance-management">Manage finance</Link>}</nav>
      {error?<div role="alert" className={panelClass+" text-accent-amber"}>{error}</div>:!partnerId?<div className={panelClass}><h2 className="font-medium">No active finance portfolio</h2><p className="mt-2 text-sm text-text-dim">An administrator must approve your access and assign your finance company.</p></div>:<React.Fragment key={`${user?.id}:${partnerId}`}>{children}</React.Fragment>}
    </div>
  </Context.Provider>;
}

export function EmptyChart({message="No observations for this period"}:{message?:string}){return <div className="grid h-56 place-items-center rounded-xl border border-dashed border-bg-border px-6 text-center text-sm text-text-dim">{message}</div>;}
