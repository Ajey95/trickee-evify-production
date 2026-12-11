"use client";
import { useEffect,useState,useRef } from "react";
import Link from "next/link";
import { BarChart,Bar,XAxis,YAxis,CartesianGrid,Tooltip,ResponsiveContainer } from "recharts";
import { Download,ArrowUpRight,Car,Activity,ShieldCheck } from "lucide-react";
import { useFinance,panelClass,EmptyChart } from "@/components/finance/FinanceWorkspace";
import { financeApi } from "@/lib/finance-api";
import type { FinancePortfolio } from "@/types/finance";

export default function LegacyPortfolio(){
  const {partnerId,start,end,revision,query}=useFinance();
  const live=useRef(true),activeScope=useRef("");const scopeKey=JSON.stringify([partnerId,start,end]);activeScope.current=scopeKey;useEffect(()=>{live.current=true;return()=>{live.current=false;};},[]);
  const [data,setData]=useState<FinancePortfolio|null>(null),[error,setError]=useState(""),[page,setPage]=useState(1);
  useEffect(()=>{setPage(1);},[partnerId,start]);
  useEffect(()=>{const c=new AbortController();setData(null);setError("");financeApi.portfolio(partnerId,start,end,page,c.signal).then(setData).catch(e=>{if(!c.signal.aborted){setData(null);setError(e.message);}});return()=>c.abort();},[partnerId,start,end,page,revision]);
  if(error)return <div role="alert" className={panelClass}>{error}</div>;
  if(!data)return <div className={panelClass+" animate-pulse text-text-dim"}>Loading permitted finance records…</div>;
  const distribution=Object.entries(data.assets.reduce<Record<string,number>>((out,a)=>{out[a.archetype.display_name]=(out[a.archetype.display_name]||0)+1;return out;},{})).map(([name,count])=>({name,count}));
  const usage=data.assets.map(a=>({name:a.label||a.external_asset_id,km:a.metrics.monthly_km?.value as number|null}));
  return <div className="space-y-6">
    <div className="grid gap-4 sm:grid-cols-3">{[{label:"Financed assets",value:data.total,Icon:Car},{label:"Assets with observations on this page",value:data.assets.filter(a=>a.quality.sample_count>0).length,Icon:Activity},{label:"Verified driver links on this page",value:data.assets.filter(a=>a.driver_verified).length,Icon:ShieldCheck}].map(({label,value,Icon})=><div className={panelClass} key={label}><div className="flex justify-between text-sm text-text-dim">{label}<Icon size={18} className="text-accent-teal"/></div><p className="mt-4 text-3xl font-semibold tabular-nums">{value}</p></div>)}</div>
    <div className="rounded-xl border border-accent-amber/25 bg-accent-amber/5 p-4 text-sm"><span className="font-medium text-accent-amber">Earnings source pending</span><p className="mt-1 text-text-dim">{data.source_blocker}. Recorded ride amounts will appear separately from estimates.</p></div>
    <div className="grid gap-5 lg:grid-cols-2">
      <section className={panelClass}><h2 className="font-semibold">Month-to-date observed distance</h2><p className="mb-5 mt-1 text-xs text-text-dim">Assets on this page · incomplete coverage is labelled in the detail view</p>{usage.some(x=>x.km!==null)?<ResponsiveContainer width="100%" height={250}><BarChart data={usage}><CartesianGrid stroke="#23303a" vertical={false}/><XAxis dataKey="name" tick={{fill:"#94a3b8",fontSize:11}}/><YAxis tick={{fill:"#94a3b8",fontSize:11}}/><Tooltip contentStyle={{background:"#101820",borderColor:"#23303a"}}/><Bar dataKey="km" fill="#56d4b1" radius={[4,4,0,0]}/></BarChart></ResponsiveContainer>:<EmptyChart/>}</section>
      <section className={panelClass}><h2 className="font-semibold">Archetype distribution</h2><p className="mb-5 mt-1 text-xs text-text-dim">Current evidence on this page · unknown profiles remain visible</p>{distribution.length?<ResponsiveContainer width="100%" height={250}><BarChart data={distribution} layout="vertical"><XAxis type="number" allowDecimals={false} tick={{fill:"#94a3b8"}}/><YAxis type="category" dataKey="name" width={130} tick={{fill:"#94a3b8",fontSize:11}}/><Tooltip contentStyle={{background:"#101820",borderColor:"#23303a"}}/><Bar dataKey="count" fill="#7fa8ed" radius={[0,4,4,0]}/></BarChart></ResponsiveContainer>:<EmptyChart/>}</section>
    </div>
    <section className={panelClass}><div className="mb-5 flex flex-wrap items-center justify-between gap-3"><div><h2 className="font-semibold">Your financed portfolio</h2><p className="mt-1 text-xs text-text-dim">20 metric slots per asset · finance records only</p></div><button className="flex items-center gap-2 rounded-lg border border-bg-border px-3 py-2 text-sm" onClick={()=>financeApi.export(partnerId,start,end,()=>live.current&&activeScope.current===scopeKey).catch(e=>setError(e.message))}><Download size={16}/>Export</button></div>
      {!data.assets.length?<EmptyChart message="No finance data imported yet. Your administrator can preview and import the new source data."/>:<div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead className="border-b border-bg-border text-xs text-text-dim"><tr>{["Asset","Source","Archetype","Latest reading","Attribution",""].map(x=><th className="pb-3 pr-4 font-medium" key={x}>{x}</th>)}</tr></thead><tbody>{data.assets.map(a=><tr className="border-b border-bg-border/60" key={a.id}><td className="py-4 pr-4 font-medium">{a.label||a.external_asset_id}</td><td className="pr-4 text-text-dim">{a.source}</td><td className="pr-4">{a.archetype.display_name}</td><td className="pr-4 text-text-dim">{a.quality.last_reading?new Date(a.quality.last_reading).toLocaleString():"No observations"}{a.quality.stale&&<span className="ml-2 text-accent-amber">Stale</span>}</td><td className="pr-4 text-text-dim">{a.driver_verified?"Verified driver":"Asset profile"}</td><td><Link aria-label={`View ${a.label||a.external_asset_id}`} href={`/finance/assets/${a.id}?${query}`}><ArrowUpRight size={18} className="text-accent-teal"/></Link></td></tr>)}</tbody></table></div>}
      <div className="mt-5 flex items-center justify-between text-sm text-text-dim"><button disabled={page===1} onClick={()=>setPage(p=>p-1)} className="disabled:opacity-30">Previous</button><span>Page {page} · {data.total} assets</span><button disabled={page*data.page_size>=data.total} onClick={()=>setPage(p=>p+1)} className="disabled:opacity-30">Next</button></div>
    </section>
  </div>;
}
