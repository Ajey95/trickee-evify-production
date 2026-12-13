"use client";
import { SelectablePlot } from "@/components/charts/SelectablePlot";
import { useEffect,useState,useRef } from "react";
import Link from "next/link";
import { BarChart,Bar,XAxis,YAxis,CartesianGrid,Tooltip} from "recharts";
import { Download,ArrowUpRight,Car,Activity,ShieldCheck } from "lucide-react";
import { useFinance,panelClass,EmptyChart } from "@/components/finance/FinanceWorkspace";
import { financeApi } from "@/lib/finance-api";
import type { FinancePortfolio } from "@/types/finance";

export default function LegacyPortfolio(){
  const scope=useFinance();
  return <PortfolioRows key={JSON.stringify([scope.partnerId,scope.start,scope.end])} {...scope}/>;
}
function PortfolioRows({partnerId,start,end,revision,query}:{partnerId:string;start:string;end:string;revision:number;query:string}){
  const live=useRef(true);useEffect(()=>{live.current=true;return()=>{live.current=false;};},[]);
  const [data,setData]=useState<FinancePortfolio|null>(null),[error,setError]=useState(''),[page,setPage]=useState(1);
  const [loading,setLoading]=useState(true),[more,setMore]=useState(true),[retry,setRetry]=useState(0);
  const busy=useRef(true),loadedRevision=useRef(revision);
  useEffect(()=>{
    const c=new AbortController();busy.current=true;setLoading(true);setError('');
    const refresh=loadedRevision.current!==revision;
    const read=async()=>{
      const assets:FinancePortfolio['assets']=[];let result:FinancePortfolio|null=null;
      for(let next=refresh?1:page;next<=page;next++){
        result=await financeApi.portfolio(partnerId,start,end,next,c.signal);
        if(c.signal.aborted)return;
        assets.push(...result.assets);
        if(result.assets.length<result.page_size)break;
      }
      if(result&&!c.signal.aborted){
        const last=result;
        setData(old=>({...last,assets:[...new Map([...(refresh?[]:old?.assets||[]),...assets].map(a=>[a.id,a])).values()]}));
        setMore(last.page*last.page_size<last.total&&last.assets.length===last.page_size);
        loadedRevision.current=revision;
      }
    };
    read().catch(e=>{if(!c.signal.aborted)setError(e.message);}).finally(()=>{if(!c.signal.aborted){busy.current=false;setLoading(false);}});
    return()=>c.abort();
  },[partnerId,start,end,revision,page,retry]);
  const failure=error?<div role="alert" className={panelClass}>{error}<button type="button" className="f-button" onClick={()=>setRetry(n=>n+1)}>Retry loading assets</button></div>:null;
  if(!data)return failure||<div role="status" className={panelClass+" animate-pulse text-text-dim"}>Loading permitted finance records…</div>;
  const distribution=Object.entries(data.assets.reduce<Record<string,number>>((out,a)=>{out[a.archetype.display_name]=(out[a.archetype.display_name]||0)+1;return out;},{})).map(([name,count])=>({name,count}));
  const usage=data.assets.map(a=>({name:a.label||a.external_asset_id,km:a.metrics.monthly_km?.value as number|null}));
  return <div className="space-y-6">{failure}
    <div className="grid gap-4 sm:grid-cols-3">{[{label:"Financed assets",value:data.total,Icon:Car},{label:"Assets with observations among loaded assets",value:data.assets.filter(a=>a.quality.sample_count>0).length,Icon:Activity},{label:"Verified driver links among loaded assets",value:data.assets.filter(a=>a.driver_verified).length,Icon:ShieldCheck}].map(({label,value,Icon})=><div className={panelClass} key={label}><div className="flex justify-between text-sm text-text-dim">{label}<Icon size={18} className="text-accent-teal"/></div><p className="mt-4 text-3xl font-semibold tabular-nums">{value}</p></div>)}</div>
    <div className="rounded-xl border border-accent-amber/25 bg-accent-amber/5 p-4 text-sm"><span className="font-medium text-accent-amber">Earnings source pending</span><p className="mt-1 text-text-dim">{data.source_blocker}. Recorded ride amounts will appear separately from estimates.</p></div>
    <div className="grid gap-5 lg:grid-cols-2">
      <section className={panelClass}><h2 className="font-semibold">Month-to-date observed distance</h2><p className="mb-5 mt-1 text-xs text-text-dim">Assets among loaded assets · incomplete coverage is labelled in the detail view</p>{usage.some(x=>x.km!==null)?<SelectablePlot x="Vehicle" y="Distance (km)" width="100%" height={250}><BarChart data={usage}><CartesianGrid stroke="#23303a" vertical={false}/><XAxis dataKey="name" tick={{fill:"#94a3b8",fontSize:11}}/><YAxis tick={{fill:"#94a3b8",fontSize:11}}/><Tooltip contentStyle={{background:"#101820",borderColor:"#23303a"}}/><Bar dataKey="km" fill="#56d4b1" radius={[4,4,0,0]}/></BarChart></SelectablePlot>:<EmptyChart/>}</section>
      <section className={panelClass}><h2 className="font-semibold">Archetype distribution</h2><p className="mb-5 mt-1 text-xs text-text-dim">Current evidence among loaded assets · unknown profiles remain visible</p>{distribution.length?<SelectablePlot x="Vehicles (count)" y="Archetype" width="100%" height={250}><BarChart data={distribution} layout="vertical"><XAxis type="number" allowDecimals={false} tick={{fill:"#94a3b8"}}/><YAxis type="category" dataKey="name" width={130} tick={{fill:"#94a3b8",fontSize:11}}/><Tooltip contentStyle={{background:"#101820",borderColor:"#23303a"}}/><Bar dataKey="count" fill="#7fa8ed" radius={[0,4,4,0]}/></BarChart></SelectablePlot>:<EmptyChart/>}</section>
    </div>
    <section className={panelClass}><div className="mb-5 flex flex-wrap items-center justify-between gap-3"><div><h2 className="font-semibold">Your financed portfolio</h2><p className="mt-1 text-xs text-text-dim">20 metric slots per asset · finance records only</p></div><button className="flex items-center gap-2 rounded-lg border border-bg-border px-3 py-2 text-sm" onClick={()=>financeApi.export(partnerId,start,end,()=>live.current).catch(e=>setError(e.message))}><Download size={16}/>Export</button></div>
      {!data.assets.length?<EmptyChart message="No finance data imported yet. Your administrator can preview and import the new source data."/>:<div className="f-table-scroll" tabIndex={0} role="region" aria-label="Financed portfolio assets" onScroll={e=>{const el=e.currentTarget;if(more&&!error&&!busy.current&&el.scrollHeight-el.scrollTop-el.clientHeight<64){busy.current=true;setLoading(true);setPage(n=>n+1);}}}><table className="w-full text-left text-sm"><thead className="border-b border-bg-border text-xs text-text-dim"><tr>{["Asset","Source","Archetype","Latest reading","Attribution",""].map(x=><th className="pb-3 pr-4 font-medium" key={x}>{x}</th>)}</tr></thead><tbody>{data.assets.map(a=><tr className="border-b border-bg-border/60" key={a.id}><td className="py-4 pr-4 font-medium">{a.label||a.external_asset_id}</td><td className="pr-4 text-text-dim">{a.source}</td><td className="pr-4">{a.archetype.display_name}</td><td className="pr-4 text-text-dim">{a.quality.last_reading?new Date(a.quality.last_reading).toLocaleString():"No observations"}{a.quality.stale&&<span className="ml-2 text-accent-amber">Stale</span>}</td><td className="pr-4 text-text-dim">{a.driver_verified?"Verified driver":"Asset profile"}</td><td><Link aria-label={`View ${a.label||a.external_asset_id}`} href={`/finance/assets/${a.id}?${query}`}><ArrowUpRight size={18} className="text-accent-teal"/></Link></td></tr>)}</tbody></table></div>}
      <p role="status" className="mt-4 text-sm text-text-dim">{loading?'Loading assets…':`${data.assets.length} of ${data.total} assets loaded${more?' · scroll down for more':''}`}</p>
    </section>
  </div>;
}
