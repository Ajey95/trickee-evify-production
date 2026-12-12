"use client";
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { financeApi, financeRead } from "@/lib/finance-api";
import type { Assessment, FinanceDetail } from "@/types/finance";
import { useFinance } from "./FinanceWorkspace";
import { amount, day, Disclosure, Metric, Status, DataChart } from "./dealer";

export function RecordedInsuranceQueue() {
  const scope=useFinance();
  return <RecordedInsuranceRows key={JSON.stringify([scope.partnerId,scope.start,scope.end])} partnerId={scope.partnerId} start={scope.start} end={scope.end} revision={scope.revision} query={scope.query}/>;
}
function RecordedInsuranceRows({partnerId,start,end,revision,query}:{partnerId:string;start:string;end:string;revision:number;query:string}) {
  const [page, setPage] = useState(1),
    [rows, setRows] = useState<
      { id: string; label: string; assessment: Assessment }[] | null
    >(null),
    [error, setError] = useState("");
  const [more,setMore]=useState(true),[loading,setLoading]=useState(true),[retry,setRetry]=useState(0);
  const loadingRef=useRef(true);
  const loadedRevision=useRef(revision);
  useEffect(() => {
    const c = new AbortController();
    loadingRef.current=true;setLoading(true);setError("");
    const refresh=loadedRevision.current!==revision;
    const read=async()=>{
      const fetched:NonNullable<typeof rows>=[];let last:NonNullable<typeof rows>=[];
      // Refresh already-visible pages together so background updates preserve scroll and selection.
      for(let next=refresh?1:page;next<=page;next++){
        last=await financeApi.recommendations(partnerId,start,end,next,c.signal);
        if(c.signal.aborted)return;
        fetched.push(...last);
        if(last.length<25)break;
      }
      if(!c.signal.aborted){
        setRows(old=>[...new Map([...(refresh?[]:old||[]),...fetched].map(row=>[row.id,row])).values()]);
        setMore(last.length===25);loadedRevision.current=revision;
      }
    };
    read()
      .catch((e) => {
        if (!c.signal.aborted) setError(e.message);
      }).finally(()=>{if(!c.signal.aborted){loadingRef.current=false;setLoading(false);}});
    return () => c.abort();
  }, [partnerId, start, end, revision, page, retry]);
  return (
    <section className="f-card">
      <h3>Recorded insurance reviews</h3>
      {error&&<div role="alert"><p>{error}</p><button type="button" className="f-button" onClick={()=>setRetry(n=>n+1)}>Retry loading reviews</button></div>}
      {!rows ? (
        loading?<p role="status">Loading reviews…</p>:null
      ) : (
        <>
          <div className="f-table-scroll" tabIndex={0} role="region" aria-label="Recorded insurance reviews table" onScroll={e=>{const el=e.currentTarget;if(more&&!error&&!loadingRef.current&&el.scrollHeight-el.scrollTop-el.clientHeight<64){loadingRef.current=true;setLoading(true);setPage(p=>p+1);}}}>
            <table className="f-table">
              <thead>
                <tr>
                  <th>Vehicle</th>
                  <th>Review status</th>
                  <th>Proposed premium</th>
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.id}>
                    <td>{r.label || r.id}</td>
                    <td>
                      <Status value={r.assessment.state} />
                    </td>
                    <td>
                      {amount(
                        r.assessment.proposed_premium,
                        r.assessment.currency || "INR",
                      )}
                    </td>
                    <td>
                      <Link
                        className="f-link"
                        href={`/finance/assets/${r.id}?${query}&tab=insurance`}
                      >
                        Open review →
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {!rows.length && (
            <p className="f-empty">No insurance reviews on file</p>
          )}
          <p role="status" className="f-caption">{loading?'Loading more reviews…':`${rows.length} reviews loaded${more?' · scroll down for more':''}`}</p>
        </>
      )}
    </section>
  );
}
type PolicyHistory = {
  plans: {
    policy_id: string;
    currency: string;
    frequency: string;
    current_premium: number | null;
    effective_at: string;
    source_reference: string;
  }[];
  decisions: {
    plan_id: string;
    approved_premium: number;
    effective_at: string;
    evidence_reference: string;
  }[];
};
export function RecordedInsurance({ assetId }: { assetId: string }) {
  const { partnerId, start, end, revision, asOf } = useFinance();
  const scope = JSON.stringify([assetId, partnerId, start, end, asOf]);
  const [records, setRecords] = useState<{scope:string;data:FinanceDetail|null;history:PolicyHistory|null;error:string}>({scope:"",data:null,history:null,error:""});
  useEffect(() => {
    const c = new AbortController();
    setRecords(old => old.scope === scope ? {...old,error:""} : {scope,data:null,history:null,error:""});
    Promise.all([
      financeApi.detail(assetId, partnerId, start, end, c.signal),
      financeRead<PolicyHistory>(`/finance/assets/${assetId}/insurance?${new URLSearchParams({partner_id:partnerId})}`,c.signal),
    ]).then(([data,history]) => { if (!c.signal.aborted) setRecords({scope,data,history,error:""}); })
      .catch(e => { if (!c.signal.aborted) setRecords({scope,data:null,history:null,error:e.message}); });
    return () => c.abort();
  }, [scope, assetId, partnerId, start, end, revision]);
  const {data,history,error} = records.scope === scope ? records : {data:null,history:null,error:""};
  if (error)
    return (
      <p role="alert" className="f-error">
        {error}
      </p>
    );
  if (!data)
    return (
      <p role="status" className="f-loading">
        Loading insurance record…
      </p>
    );
  const policy = data.insurance;
  const groups = [
    ...new Set(
      (history?.plans || []).map((p) => `${p.currency}:${p.frequency}`),
    ),
  ];
  return (
    <>
      <div className="f-metrics">
        <Metric
          label="Recorded premium"
          value={amount(policy?.current_premium, policy?.currency)}
        />
        <Metric
          label="Approved premium"
          value={amount(policy?.approved_premium, policy?.currency)}
        />
        <Metric
          label="Proposed premium"
          value={amount(
            data.assessment.proposed_premium,
            data.assessment.currency || "INR",
          )}
          note="Subject to insurer review"
        />
        <Metric
          label="Review status"
          value={data.assessment.state.replaceAll("_", " ")}
        />
      </div>
      <section className="f-card">
        <h3>Policy & review</h3>
        {policy ? (
          <dl className="f-facts">
            <div>
              <dt>Insurer</dt>
              <dd>{policy.insurer}</dd>
            </div>
            <div>
              <dt>Policy</dt>
              <dd>{policy.policy_reference}</dd>
            </div>
            <div>
              <dt>Effective date</dt>
              <dd>{day(policy.effective_at)}</dd>
            </div>
            <div>
              <dt>Payment frequency</dt>
              <dd>{policy.frequency}</dd>
            </div>
          </dl>
        ) : (
          <p className="f-caption">No policy on file</p>
        )}
        <Disclosure title="Recommendation basis">
          <ul>
            {data.assessment.reasons.map((r, i) => (
              <li key={i}>{r}</li>
            ))}
          </ul>
          <p>
            Reviewed {day(data.assessment.computed_at)}. Proposed amounts
            require an insurer decision.
          </p>
        </Disclosure>
      </section>
      <Disclosure title="Recorded premium & decision history">
        {groups.map((group) => {
          const [currency, frequency] = group.split(":");
          const plans = history!.plans.filter(
            (p) => p.currency === currency && p.frequency === frequency,
          );
          const decisions = history!.decisions.filter((d) =>
            plans.some((p) => p.policy_id === d.plan_id),
          );
          const rows = [
            ...plans.map((p) => ({
              label: day(p.effective_at),
              time: Date.parse(p.effective_at),
              current: p.current_premium,
              approved: null as number | null,
            })),
            ...decisions.map((d) => ({
              label: day(d.effective_at),
              time: Date.parse(d.effective_at),
              current: null as number | null,
              approved: d.approved_premium,
            })),
          ].sort((a, b) => a.time - b.time);
          return (
            <div key={group}>
              <DataChart
                title={`Premium history · ${frequency}`}
                unit={currency}
                data={rows}
                keys={[
                  { key: "current", name: "Recorded premium" },
                  { key: "approved", name: "Insurer-approved premium" },
                ]}
              />
              {plans.map((p) => (
                <p key={p.policy_id}>
                  Policy source: {p.source_reference} · {day(p.effective_at)}
                </p>
              ))}
              {decisions.map((d, i) => (
                <p key={i}>
                  Insurer decision: {d.evidence_reference} ·{" "}
                  {day(d.effective_at)}
                </p>
              ))}
            </div>
          );
        })}
        {!groups.length && (
          <p>No premium or insurer-decision history on file.</p>
        )}
      </Disclosure>
    </>
  );
}
