"use client";
import { useEffect,useRef,useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import { fetcher } from "@/lib/api";
import { financeRead } from "@/lib/finance-api";
import { useFinance } from "./FinanceWorkspace";
import { day } from "./dealer";

type Preference={enabled:boolean;cadence:"daily"|"weekly";provider_configured:boolean|null;sender_readiness:"unknown";recipient:string};
type Preview={subject:string;text:string;period_start:string;period_end:string;preview_only:boolean};
type Delivery={period:string;status:string;attempts:number;first_attempt_at:string;retry_after:string|null};
export function ReportSettings(){
  const {partnerId}=useFinance();const {user}=useAuth();const reauthorizing=false;
  return <EmailSettings key={`${partnerId}:${user?.id}:${reauthorizing}`} partnerId={partnerId} member={user?.role === "finance_partner" || user?.role === "fleet_operator"} />;
}
function EmailSettings({partnerId,member}:{partnerId:string;member:boolean}){
  const [data,setData]=useState<Preference|null>(null),[preview,setPreview]=useState<Preview|null>(null),[deliveries,setDeliveries]=useState<Delivery[]|null>(null),[error,setError]=useState(""),[notice,setNotice]=useState(""),[busy,setBusy]=useState(false);
  const live=useRef(true),command=useRef<AbortController|null>(null);
  useEffect(()=>{live.current=true;const c=new AbortController();financeRead<Preference>(`/finance/reports/subscription?${new URLSearchParams({partner_id:partnerId})}`,c.signal).then(r=>{if(!c.signal.aborted)setData(r);}).catch(e=>{if(!c.signal.aborted)setError(e.message);});return()=>{live.current=false;c.abort();command.current?.abort();};},[partnerId]);
  const inspect=async(kind:"preview"|"deliveries")=>{
    if(!data)return;setBusy(true);setError("");const c=new AbortController();command.current=c;
    try{const path=`/finance/reports/${kind}?${new URLSearchParams({partner_id:partnerId,cadence:data.cadence})}`;if(kind==="preview"){const r=await financeRead<Preview>(path,c.signal);if(live.current&&!c.signal.aborted)setPreview(r);}else{const r=await financeRead<Delivery[]>(path,c.signal);if(live.current&&!c.signal.aborted)setDeliveries(r);}}
    catch(e){if(live.current&&!c.signal.aborted)setError(e instanceof Error?e.message:"Could not open the email details");}
    finally{if(live.current&&!c.signal.aborted)setBusy(false);}
  };
  const save=async()=>{
    if(!data)return;setBusy(true);setError("");setNotice("");const c=new AbortController();command.current=c;
    try{const result=await fetcher<Preference>("/finance/reports/subscription",{method:"PUT",body:JSON.stringify({partner_id:partnerId,enabled:data.enabled,cadence:data.cadence}),cacheTtlMs:0,signal:c.signal});if(!live.current||c.signal.aborted)return;if(result.success){setData(result.data);setNotice(result.data.enabled?"Email preference saved. Delivery attempts appear in your history.":"Automatic email is off.");}else setError(result.error||"Could not save email preference");}
    catch(e){if(live.current&&!c.signal.aborted)setError(e instanceof Error?e.message:"Could not save email preference");}
    finally{if(live.current&&!c.signal.aborted)setBusy(false);}
  };
  return <section className="f-card f-page"><div><h3>Email digest</h3><p className="f-caption">Your company summary, upcoming EMI dates and accounts needing attention.</p></div>
    {!member&&<p>Finance members manage their own email preferences.</p>}
    {data&&<p role="status" className="f-caption">Automatic sending status is not confirmed here. Preview your report or check recent delivery attempts.</p>}
    {data&&member&&<><form className="f-actions" onSubmit={e=>{e.preventDefault();void save();}}><label className="f-cost-check"><input type="checkbox" disabled={busy} checked={data.enabled} onChange={e=>{setData({...data,enabled:e.target.checked});setNotice("");}} />Email my portfolio digest</label><label>Frequency<select className="f-input" disabled={busy} value={data.cadence} onChange={e=>{setData({...data,cadence:e.target.value as Preference["cadence"]});setPreview(null);setNotice("");}}><option value="daily">Daily</option><option value="weekly">Weekly</option></select></label><button disabled={busy} className="f-button primary">{busy?"Working…":"Save preference"}</button></form><p className="f-caption">Sent only to your approved account email. Daily reports cover the previous day; weekly reports cover the previous Monday–Sunday.</p><div className="f-actions"><button className="f-button" disabled={busy} onClick={()=>void inspect("preview")}>Preview email</button><button className="f-button" disabled={busy} onClick={()=>void inspect("deliveries")}>Delivery history</button></div></>}
    {notice&&<p role="status">{notice}</p>}{error&&<p role="alert" className="f-error">{error}</p>}
    {preview&&<details className="f-disclosure" open><summary>Email preview · no email sent</summary><div className="f-page"><strong>{preview.subject}</strong><small>{day(preview.period_start)}–{day(preview.period_end)}</small><p style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere",maxHeight:"24rem",overflow:"auto"}}>{preview.text}</p></div></details>}
    {deliveries&&<section><h3>Recent delivery attempts</h3>{!deliveries.length?<p className="f-caption">No delivery attempts yet. Saving a preference does not send an email immediately.</p>:<div className="f-table-scroll"><table className="f-table"><caption>Your company email delivery history</caption><thead><tr><th>Report period</th><th>Status</th><th>Attempts</th><th>First attempt</th></tr></thead><tbody>{deliveries.map(r=><tr key={r.period}><th scope="row">{r.period.replace(":"," · ")}</th><td>{{sent:"Accepted by email provider",retry:"Retry queued",pending:"Processing",review_required:"Needs sender review"}[r.status]||"Needs review"}</td><td>{r.attempts}</td><td>{day(r.first_attempt_at)}</td></tr>)}</tbody></table></div>}</section>}
  </section>;
}
