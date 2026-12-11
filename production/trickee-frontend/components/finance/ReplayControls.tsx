"use client";
import {useEffect,useRef,useState} from "react";
import {fetcher} from "@/lib/api";
import {financeRead} from "@/lib/finance-api";
import {inputClass} from "./FinanceWorkspace";
type Replay={state:string;generation:string|null;as_of:string|null;cutoff?:string;speed:number;first_date:string;last_date:string;time_grain:string};
export function ReplayControls({partnerId,controller,changed}:{partnerId:string;controller:boolean;changed:(state:Replay|null)=>void}){
  const [state,setState]=useState<Replay|null>(null),[error,setError]=useState(""),[busy,setBusy]=useState(false);
  const [speed,setSpeed]=useState(.1);
  const pending=useRef<{body:string;id:string}|null>(null),locked=useRef(false),live=useRef(true),prior=useRef("");
  const change=useRef(changed);change.current=changed;
  useEffect(()=>{
    live.current=true;const c=new AbortController();let timer:ReturnType<typeof setTimeout>;let reading=false,delay=5000;
    const read=async()=>{
      if(reading||document.visibilityState!=="visible"||!navigator.onLine)return;
      reading=true;
      try{
        const next=await financeRead<Replay|null>(`/finance/replay?${new URLSearchParams({partner_id:partnerId})}`,c.signal);
        if(c.signal.aborted)return;
        setState(next);setError("");delay=next?.state==="playing"?5000:30000;
        const signature=JSON.stringify([next?.generation,next?.as_of]);
        if(prior.current!==signature)change.current(next);
        prior.current=signature;
      }catch(e){delay=Math.min(60000,delay*2);if(!c.signal.aborted)setError((e as Error).message);}
      finally{reading=false;if(!c.signal.aborted){clearTimeout(timer);timer=setTimeout(()=>void read(),delay);}}
    };
    const wake=()=>{clearTimeout(timer);void read();};void read();document.addEventListener("visibilitychange",wake);window.addEventListener("online",wake);
    return()=>{live.current=false;c.abort();clearTimeout(timer);document.removeEventListener("visibilitychange",wake);window.removeEventListener("online",wake);};
  },[partnerId]);
  if(!state)return null;
  const run=async(action:string)=>{
    if(locked.current)return;
    locked.current=true;setBusy(true);setError("");
    const body=JSON.stringify({partner_id:partnerId,action,speed});
    if(pending.current?.body!==body)pending.current={body,id:crypto.randomUUID()};
    try{
      const result=await fetcher<Replay>("/admin/finance/replay",{method:"POST",body:JSON.stringify({...JSON.parse(body),action_id:pending.current.id}),cacheTtlMs:0});
      if(!live.current)return;
      if(!result.success)throw new Error(result.error||"Replay command was not confirmed. Retry the same action.");
      pending.current=null;setState(result.data);change.current(result.data);
    }catch(e){if(live.current)setError((e as Error).message);}
    finally{locked.current=false;if(live.current)setBusy(false);}
  };
  return <section className="rounded-xl border border-accent-amber/30 p-4" aria-label="Historical demonstration replay"><p className="text-sm font-medium">Historical demo · {state.time_grain} · {state.state.replaceAll('_',' ')}{state.as_of?` · as of ${state.as_of}`:""}</p><p className="mt-1 text-xs text-text-dim">Event-time playback. Exact historical knowledge timing is unverified. This cannot authorise current driving.</p>
    {controller&&<div className="mt-3 flex flex-wrap items-center gap-2">{["reset","start","pause","step","exit"].map(action=><button type="button" className="min-h-11 rounded-lg border border-bg-border px-3 text-sm disabled:opacity-40" disabled={busy} key={action} onClick={()=>void run(action)}>{action==="exit"?"Exit replay":action==="step"?"Step one day":action[0].toUpperCase()+action.slice(1)}</button>)}<label className="text-sm">Days per second<select className={inputClass} value={speed} onChange={e=>setSpeed(Number(e.target.value))}>{[1/60,.1,.5,1].map(value=><option key={value} value={value}>{value===1/60?"1 day per minute":value}</option>)}</select></label><button disabled={busy} onClick={()=>void run("speed")} className="min-h-11 rounded-lg border border-bg-border px-3 text-sm">Set speed</button></div>}
    {error&&<p role="alert" className="mt-2 text-sm text-accent-amber">{error}</p>}
  </section>;
}
