"use client";
import {useEffect,useState} from 'react';
import Link from 'next/link';
import {BarChart,Bar,XAxis,YAxis,Tooltip,ResponsiveContainer} from 'recharts';
import {useFinance,panelClass,EmptyChart} from '@/components/finance/FinanceWorkspace';
import {financeApi} from '@/lib/finance-api';
import type {Assessment} from '@/types/finance';
export default function Recommendations(){
  const {partnerId,start,end,revision}=useFinance();const [rows,setRows]=useState<{id:string;label:string;assessment:Assessment}[]>([]),[error,setError]=useState(''),[page,setPage]=useState(1);
  useEffect(()=>{const c=new AbortController();setRows([]);setError('');financeApi.recommendations(partnerId,start,end,page,c.signal).then(setRows).catch(e=>{if(!c.signal.aborted){setRows([]);setError(e.message);}});return()=>c.abort();},[partnerId,start,end,page,revision]);
  const counts=Object.entries(rows.reduce<Record<string,number>>((out,r)=>{out[r.assessment.state]=(out[r.assessment.state]||0)+1;return out;},{})).map(([state,count])=>({state:state.replaceAll('_',' '),count}));
  return <div className="space-y-5">{error&&<p role="alert" className={panelClass}>{error}</p>}<section className={panelClass}><h2 className="font-semibold">Insurance review distribution</h2><p className="mb-5 mt-2 text-xs text-text-dim">Selected company · assets on this page · insurer rules determine directional recommendations</p>{rows.length?<ResponsiveContainer width="100%" height={240}><BarChart data={counts}><XAxis dataKey="state" tick={{fill:'#94a3b8',fontSize:10}}/><YAxis allowDecimals={false} tick={{fill:'#94a3b8'}}/><Tooltip contentStyle={{background:'#101820',borderColor:'#23303a'}}/><Bar dataKey="count" fill="#56d4b1"/></BarChart></ResponsiveContainer>:<EmptyChart message="No finance assets available for review."/>}</section><section className={panelClass}><h2 className="mb-4 font-semibold">Evidence queue</h2>{rows.map(r=><Link key={r.id} href={`/finance/assets/${r.id}`} className="block border-t border-bg-border py-4"><div className="flex justify-between gap-4 text-sm"><span>{r.label||r.id}</span><span className="text-accent-teal">{r.assessment.state.replaceAll('_',' ')}</span></div><p className="mt-2 text-xs text-text-dim">{r.assessment.reasons.join(' · ')}</p></Link>)}<div className="mt-4 flex justify-between text-sm"><button disabled={page===1} onClick={()=>setPage(p=>p-1)}>Previous</button><span>Page {page}</span><button disabled={rows.length<25} onClick={()=>setPage(p=>p+1)}>Next</button></div></section></div>;
}
