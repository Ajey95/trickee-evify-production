"use client";
import {useEffect,useState} from "react";
import Link from "next/link";
import {FinanceAttention} from "@/components/finance/FinanceAttention";
import {financeRead} from "@/lib/finance-api";
import {panelClass,useFinance} from "@/components/finance/FinanceWorkspace";
import type {HistoryIssue} from "@/types/finance";
export default function AttentionPage(){
  const {query,revision}=useFinance();const [items,setItems]=useState<HistoryIssue[]>([]),[error,setError]=useState(""),[loading,setLoading]=useState(true);
  useEffect(()=>{const c=new AbortController();setItems([]);setError("");setLoading(true);financeRead<{items:HistoryIssue[]}>(`/finance/attention?${query}`,c.signal).then(data=>{if(!c.signal.aborted)setItems(data.items.filter(item=>!item.id.startsWith("payment:")));}).catch(e=>{if(!c.signal.aborted)setError(e.message);}).finally(()=>{if(!c.signal.aborted)setLoading(false);});return()=>c.abort();},[query,revision]);
  return <div className="space-y-5"><FinanceAttention/><section className={panelClass}><h2 className="text-xl font-semibold">Data and evidence attention</h2><p className="mt-2 text-sm text-text-dim">Evidence requiring review. Acknowledgement does not repair a sensor or clear a safety hold.</p>{error?<p role="alert">{error}</p>:loading?<p role="status" className="mt-4">Checking evidence issues…</p>:items.length?<><p className="mt-3 text-sm">{items.length} evidence items in this window.</p><ul tabIndex={0} aria-label="Data and evidence review items" className="mt-4 max-h-[32rem] space-y-4 overflow-y-auto">{items.map(item=><li key={item.id}><Link className="underline" href={item.href}>{item.message}</Link>{item.basis&&<p className="text-sm text-text-dim">{item.basis}</p>}</li>)}</ul></>:<p className="mt-4">No detected issues in this evidence window.</p>}</section></div>;
}
