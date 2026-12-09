"use client";
import {useEffect,useRef,useState} from "react";
import Link from "next/link";
import {useAuth} from "@/components/AuthProvider";
import {downloadAuthenticated,fetcher} from "@/lib/api";
import {financeRead} from "@/lib/finance-api";
import {inputClass,panelClass,useFinance} from "./FinanceWorkspace";

type Payment={id:string;source_ref?:string;account_ref:string;instalment_ref:string;vehicle:string;due_date:string;currency:string;scheduled_amount:string;confirmed_paid:string|null;outstanding:string|null;kind:string;reason:string;suggestion:string;days_past_due:number|null;days_past_due_as_of:string;owner:string;follow_up_date:string|null;follow_up_overdue:boolean;source_as_of:string;receipt_ref:string;verification:string;steps:string[];href:string};
type Attention={revision:string|null;input_hash?:string;source_ref:string|null;source_as_of:string|null;recorded_at?:string;provenance:string|null;revision_note?:string;as_of:string;reporting_date:string;timezone:string;rule_version:string;covered_assets:number;total_assets:number;attention_accounts?:number;items:Payment[];counts:Record<string,number>;totals_by_currency:Record<string,string>;explanation:string};
const money=(value:string|null,currency:string)=>value!==null&&Number.isFinite(Number(value))?new Intl.NumberFormat("en-IN",{style:"currency",currency,maximumFractionDigits:2}).format(Number(value)):"Not established";
const labels:Record<string,string>={overdue:"Recorded overdue",due_today:"Due today",verification:"Needs verification",due_soon:"Due within 7 days"};

function ImportStatement({revision,saved}:{revision:string|null;saved:()=>void}){
  const {partnerId,asOf}=useFinance();
  const [source,setSource]=useState(""),[at,setAt]=useState(""),[note,setNote]=useState(""),[csv,setCsv]=useState(""),[error,setError]=useState(""),[busy,setBusy]=useState(false);
  const [preview,setPreview]=useState<{signature:string;rows:number;accounts:number;input_hash:string;omitted_unresolved?:number}|null>(null);
  const live=useRef(true),locked=useRef(false);
  useEffect(()=>{live.current=true;return()=>{live.current=false;};},[]);
  const payload={partner_id:partnerId,source_ref:source,source_as_of:at+":00Z",revision_note:note,expected_revision:revision,provenance:partnerId==="isolated-programme-demo"?"declared_scenario":"lender_statement",csv_text:csv};
  const signature=JSON.stringify(payload);
  const submit=async(apply:boolean)=>{
    if(locked.current||asOf)return;
    locked.current=true;setBusy(true);setError("");
    try{
      if(apply&&preview?.signature!==signature)throw new Error("Preview this exact statement before importing.");
      const r=await fetcher<{rows:number;accounts:number;input_hash:string;omitted_unresolved?:number}>(`/admin/finance/emi/${apply?'import':'preview'}`,{method:"POST",body:signature,cacheTtlMs:0});
      if(!live.current)return;
      if(!r.success)throw new Error(r.error||"Statement was not accepted");
      if(apply){setPreview(null);setCsv("");saved();window.dispatchEvent(new Event("trickee:finance-refresh"));}
      else setPreview({...r.data,signature});
    }catch(e){if(live.current)setError((e as Error).message);}
    finally{locked.current=false;if(live.current)setBusy(false);}
  };
  return <details className="mt-5 border-t border-bg-border pt-4"><summary className="cursor-pointer font-medium">Import or correct a repayment statement</summary>
    <p className="mt-3 text-sm text-text-dim">Import the complete company snapshot. Corrections retain earlier revisions. Previously unresolved omitted instalments remain in the attention queue as unknown, not paid. Enter the as-of time printed on the statement. Use masked references; do not upload PAN, Aadhaar, bank-account or contact details.</p>
    {asOf&&<p role="status" className="mt-2 text-sm text-accent-amber">Exit historical replay before importing current lender records.</p>}
    <fieldset disabled={busy||Boolean(asOf)} className="mt-3 grid gap-3 sm:grid-cols-2">
      <label className="text-sm">Statement / KFS reference<input className={inputClass+" mt-1"} value={source} onChange={e=>setSource(e.target.value)} maxLength={240}/></label>
      <label className="text-sm">Statement as of (UTC)<input type="datetime-local" className={inputClass+" mt-1"} value={at} onChange={e=>setAt(e.target.value)}/></label>
      <label className="text-sm sm:col-span-2">What was reviewed or corrected?<input className={inputClass+" mt-1"} value={note} onChange={e=>setNote(e.target.value)} maxLength={500}/></label>
      <label className="text-sm sm:col-span-2">Repayment CSV<input type="file" accept=".csv,text/csv" className="mt-2 block w-full rounded-lg border border-bg-border p-3" onChange={async e=>{const file=e.target.files?.[0];setPreview(null);setError("");if(!file){setCsv("");return;}if(file.size>1_000_000){setError("Choose a CSV smaller than 1 MB.");setCsv("");return;}setCsv(await file.text());}}/></label>
      <div className="flex flex-wrap gap-2 sm:col-span-2"><button type="button" className="min-h-11 rounded-lg border border-bg-border px-3 text-sm" onClick={()=>void downloadAuthenticated(`/finance/emi/template.csv?${new URLSearchParams({partner_id:partnerId})}`,"trickee-repayment-template.csv",()=>live.current).catch(e=>{if(live.current)setError(e.message);})}>Download scoped CSV template</button>{revision&&<button type="button" className="min-h-11 rounded-lg border border-bg-border px-3 text-sm" onClick={()=>void downloadAuthenticated(`/finance/emi/export.csv?${new URLSearchParams({partner_id:partnerId,statement:"true"})}`,"trickee-current-repayment-input.csv",()=>live.current).catch(e=>{if(live.current)setError(e.message);})}>Download current import CSV</button>}<button type="button" disabled={!csv||!source||!note||!at} className="min-h-11 rounded-lg border border-bg-border px-3 text-sm disabled:opacity-40" onClick={()=>void submit(false)}>Preview statement</button><button type="button" disabled={preview?.signature!==signature} className="min-h-11 rounded-lg border border-accent-teal px-3 text-sm disabled:opacity-40" onClick={()=>void submit(true)}>Import previewed statement</button></div>
    </fieldset>
    {preview?.signature===signature&&<p role="status" className="mt-3 text-sm">Validated {preview.rows} instalments across {preview.accounts} accounts. {preview.omitted_unresolved||0} previously unresolved instalments would remain unknown if omitted. Normalised input hash: <span className="break-all">{preview.input_hash}</span>. {payload.provenance==='declared_scenario'?'Isolated demonstration only.':'Administrator-supplied lender statement; independent bank verification is not performed by this import.'}</p>}
    {error&&<p role="alert" className="mt-3 text-sm text-accent-amber">{error}</p>}
  </details>;
}

export function FinanceAttention({compact=false}:{compact?:boolean}){
  const {partnerId,partner,revision,query}=useFinance();const {user}=useAuth();
  const [page,setPage]=useState(1);
  const [data,setData]=useState<Attention|null>(null),[error,setError]=useState(""),[reload,refresh]=useState(0);
  const live=useRef(true),active=useRef("");
  const scope=JSON.stringify([partnerId,revision,data?.revision,data?.as_of]);active.current=scope;
  useEffect(()=>{live.current=true;return()=>{live.current=false;};},[]);
  useEffect(()=>setPage(1),[data?.revision]);
  useEffect(()=>{const c=new AbortController();setError("");financeRead<Attention>(`/finance/emi/attention?${new URLSearchParams({partner_id:partnerId})}`,c.signal).then(r=>{if(!c.signal.aborted)setData(r);}).catch(e=>{if(!c.signal.aborted)setError(e.message);});return()=>c.abort();},[partnerId,revision,reload]);
  return <section className={panelClass+" border-accent-amber/35"} aria-label="Repayment priorities">
    <div className="flex flex-wrap items-start justify-between gap-3"><div><h2 className="text-xl font-semibold">Accounts needing attention</h2><p className="mt-1 text-sm text-text-dim">{partner?.name} · Payment dates and evidence first.</p></div>{data&&!error&&<button type="button" className="min-h-11 rounded-lg border border-bg-border px-3 text-sm" onClick={()=>void downloadAuthenticated(`/finance/emi/export.csv?${new URLSearchParams({partner_id:partnerId})}`,"trickee-repayment-attention.csv",()=>live.current&&active.current===scope).catch(e=>{if(live.current&&active.current===scope)setError(e.message);})}>Download repayment report</button>}</div>
    {error?<p role="alert" className="mt-3 text-accent-amber">{error}<button type="button" className="ml-3 underline" onClick={()=>refresh(n=>n+1)}>Retry</button></p>:!data?<p role="status" className="mt-3 text-sm">Checking authorised repayment evidence…</p>:<>
      <p className="mt-3 text-sm">Review date: {data.reporting_date} · {data.timezone}. Financial coverage: {data.covered_assets}/{data.total_assets} vehicles. {data.explanation}</p>
      {data.provenance==='declared_scenario'&&<p className="mt-3 rounded-lg border border-accent-amber/30 p-3 text-sm">Declared demonstration. These are not real borrower payments.</p>}
      {!data.revision?<p className="mt-3 rounded-lg bg-accent-amber/10 p-3 text-sm">No lender repayment schedule or reconciled payment statement has been supplied. Overdue status and affordability are not established. Ask your administrator to import the documented dates and amounts.</p>:<p className="mt-2 text-sm text-text-dim">Source: {data.source_ref} · statement as of {data.source_as_of} · recorded {data.recorded_at}. Status reflects that statement, not a live bank connection.</p>}
      <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">{Object.entries(labels).map(([key,label])=><div key={key} className="rounded-xl border border-bg-border p-3"><p className="text-sm text-text-dim">{label}</p><p className="mt-1 text-xl font-semibold">{data.revision?data.counts[key]:"Not established"}</p></div>)}</div>
      {data.covered_assets<data.total_assets&&<p className="mt-3 text-sm text-accent-amber">Uncovered vehicles remain unknown. Missing statements are not evidence of missed payments.</p>}
      {Object.entries(data.totals_by_currency).length>0&&<p className="mt-3 text-sm">Recorded overdue instalment balances: {Object.entries(data.totals_by_currency).map(([currency,value])=>money(value,currency)).join(' · ')}. Currencies are kept separate.</p>}
      <div className="mt-4 space-y-3">{data.items.slice(compact?0:(page-1)*20,compact?3:page*20).map(row=><article key={row.id} className="rounded-xl border border-bg-border p-4"><div className="flex flex-wrap justify-between gap-2"><h3 className="font-semibold">{row.account_ref} · {row.vehicle}</h3><span className="text-sm text-accent-amber">{labels[row.kind]}</span></div><p className="mt-2 text-sm">Due {row.due_date} · scheduled {money(row.scheduled_amount,row.currency)} · recorded instalment balance {money(row.outstanding,row.currency)}</p><p className="mt-2 text-sm">{row.reason}. {row.days_past_due!==null?`Days past due: ${row.days_past_due}, measured as of ${row.days_past_due_as_of}.`:"Payment days past due cannot be established from this evidence."}</p><p className="mt-2 text-sm"><strong>Suggested next step:</strong> {row.suggestion}.</p><p className="mt-2 text-sm text-text-dim">Owner: {row.owner||'Unassigned'} · Follow-up deadline: {row.follow_up_date||'Not assigned'}{row.follow_up_overdue?' · follow-up overdue':''}</p><details className="mt-3 text-sm"><summary className="cursor-pointer underline">Why this appears · calculation and source</summary><ol className="mt-3 list-decimal space-y-2 pl-5">{row.steps.map((step,i)=><li key={i}>{step}</li>)}</ol><p className="mt-3 break-all text-xs text-text-dim">Source {row.source_ref||data.source_ref}; receipt {row.receipt_ref||'No individual receipt reference'}; statement {row.source_as_of}; rule {data.rule_version}; revision {data.revision}; input hash {data.input_hash}.</p></details><Link className="mt-3 inline-block text-sm text-accent-teal underline" href={row.href}>Review vehicle and financial evidence</Link></article>)}</div>
      {data.revision&&!data.items.length&&<p className="mt-3 text-sm">No attention items were derived from the supplied statement. This does not establish complete repayment coverage.</p>}
      {!compact&&data.items.length>20&&<div className="mt-4 flex justify-between gap-3"><button disabled={page===1} onClick={()=>setPage(p=>p-1)} className="min-h-11 px-3 disabled:opacity-40">Previous</button><p>Page {page} · {data.items.length} total items</p><button disabled={page*20>=data.items.length} onClick={()=>setPage(p=>p+1)} className="min-h-11 px-3 disabled:opacity-40">Next</button></div>}
      {compact&&<Link className="mt-4 inline-block text-sm text-accent-teal underline" href={`/finance/attention?${query}`}>Open all repayment and evidence issues{data.items.length>3?` (${data.items.length} payment items)`:''} →</Link>}
      <details className="mt-4 text-sm"><summary className="cursor-pointer">Priority rules and limits</summary><p className="mt-2 text-text-dim">Recorded overdue instalments appear first, followed by today&apos;s due dates, verification cases and the next seven calendar days. Reconciled outstanding = max(0, scheduled amount − recorded paid). Payment statements more than one reporting day old require verification. Disputes, pending receipts and overpayments require review. These are operational rules, not a default probability or SMA/NPA classification. Loan terms, grace periods, holidays and payment cut-off times require lender confirmation. No loan decision, borrower contact or vehicle restriction is triggered here.</p></details>
      {user?.role==='trickee_admin'&&user.access_mode!=='read_only'&&<ImportStatement key={partnerId} revision={data.revision} saved={()=>refresh(n=>n+1)}/>}
    </>}
  </section>;
}
