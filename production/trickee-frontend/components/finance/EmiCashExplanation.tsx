"use client";
import {useEffect,useId,useLayoutEffect,useRef,useState,type ReactNode} from 'react';
import type {EmiOutlook} from '@/types/finance-outlook';

export function CalculationInfo({children}:{children:ReactNode}) {
  const id=useId();const button=useRef<HTMLButtonElement>(null);const panel=useRef<HTMLDivElement>(null);
  const [open,setOpen]=useState(false);const [activated,setActivated]=useState(false);const [position,setPosition]=useState({top:12,left:12,width:640,maxHeight:640});
  const closeTimer=useRef<ReturnType<typeof setTimeout>|null>(null);const pinned=useRef(false);const dismissed=useRef(false);
  function cancelClose(){if(closeTimer.current)clearTimeout(closeTimer.current);}
  function show(){cancelClose();panel.current?.showPopover();}
  function close(restoreFocus=false){dismissed.current=true;pinned.current=false;panel.current?.hidePopover();if(restoreFocus)button.current?.focus();}
  function leave(){cancelClose();closeTimer.current=setTimeout(()=>{
    if(!pinned.current&&!panel.current?.matches(':hover')&&!button.current?.matches(':hover')&&!panel.current?.contains(document.activeElement)&&document.activeElement!==button.current)close();
  },250);}
  useEffect(()=>()=>cancelClose(),[]);
  useEffect(()=>{if(!open)return;const escape=(event:KeyboardEvent)=>{if(event.key==='Escape'){event.preventDefault();close(true);}};document.addEventListener('keydown',escape,true);return()=>document.removeEventListener('keydown',escape,true);},[open]);
  useLayoutEffect(()=>{
    if(!open)return;
    const measure=()=>{
      const anchor=button.current?.getBoundingClientRect();if(!anchor||!panel.current)return;
      const height=window.visualViewport?.height||window.innerHeight;const width=Math.min(680,window.innerWidth-24);const maxHeight=Math.min(680,height-24);
      const next={width,maxHeight,left:Math.max(12,Math.min(anchor.left,window.innerWidth-width-12)),top:Math.max(12,Math.min(anchor.bottom+8,height-Math.min(panel.current.scrollHeight,maxHeight)-12))};
      setPosition(old=>Object.keys(next).every(k=>old[k as keyof typeof old]===next[k as keyof typeof next])?old:next);
    };
    measure();const observer=new ResizeObserver(measure);if(panel.current)observer.observe(panel.current);
    window.addEventListener('resize',measure);window.addEventListener('scroll',measure,true);window.visualViewport?.addEventListener('resize',measure);
    return()=>{observer.disconnect();window.removeEventListener('resize',measure);window.removeEventListener('scroll',measure,true);window.visualViewport?.removeEventListener('resize',measure);};
  },[open]);
  return <span className="f-calculation-info" onBlur={leave}>
    <button ref={button} type="button" className="f-calculation-icon" popoverTarget={id} aria-label="How daily cash contributes to the selected vehicle’s EMI" aria-haspopup="dialog" aria-expanded={open} aria-controls={id}
      onPointerEnter={e=>{if(e.pointerType==='mouse'){dismissed.current=false;show();}}} onPointerLeave={leave}
      onFocus={()=>{if(!dismissed.current&&window.matchMedia('(hover: hover)').matches)show();}}
      onBlur={()=>{dismissed.current=false;leave();}}
      onClick={e=>{e.preventDefault();pinned.current=true;dismissed.current=false;show();panel.current?.querySelector<HTMLButtonElement>('button')?.focus();}}>ⓘ</button>
    <div id={id} ref={panel} popover="auto" role="dialog" aria-labelledby={`${id}-title`} className="f-emi-info-popover" style={position}
      onToggle={()=>{const visible=panel.current?.matches(':popover-open')||false;setOpen(visible);if(visible)setActivated(true);else{dismissed.current=true;pinned.current=false;}}}
      onPointerEnter={cancelClose} onPointerLeave={leave} onFocusCapture={cancelClose}>
      <div className="f-emi-info-heading"><h2 id={`${id}-title`}>Daily cash towards the target EMI</h2><button type="button" className="f-button" aria-label="Close EMI calculation explanation" onClick={()=>close(true)}>Close ×</button></div>
      {activated&&children}
    </div>
  </span>;
}

export const cashAmount=(value:string|number|null|undefined,currency='INR')=>value==null?'Unavailable':new Intl.NumberFormat('en-IN',{style:'currency',currency,minimumFractionDigits:2,maximumFractionDigits:2}).format(Number(value));
const source=(label:string)=><span className="f-emi-source">{label}</span>;
export function EmiCashTable({result}:{result:EmiOutlook}) {
  const e=result.cash_explanation;if(!e)return <p role="status">Calculation explanation unavailable for this response.</p>;
  const amount=(value:string|number|null|undefined)=>cashAmount(value,e.currency);
  return <div className="f-emi-cash-explanation">
    <p><strong>{e.vehicle}</strong> · Target due {e.due_date||'Unavailable'} · {e.currency} · Calculation as of {e.as_of}</p>
    {e.reference_day&&<p>Selected day: <strong>{e.reference_day.date}</strong>. The funding table uses the forecast baseline, rather than treating this day as representative.</p>}
    <p className="f-caption">{e.average_basis}. Date-level estimates below reconcile to the forecast total.</p>
    {result.state==='needs_data'&&<p className="f-emi-info-warning" role="status">More data needed. {result.reasons.join(' ')} Available figures remain provisional planning inputs.</p>}
    <div className="f-table-scroll" tabIndex={0} role="region" aria-label="Cash contribution calculation"><table className="f-emi-cash-table"><caption>Cash contribution and target EMI reconciliation</caption><thead><tr><th scope="col">Calculation</th><th scope="col">Value</th></tr></thead><tbody>
      {e.rows.map((r,index)=><tr key={r.key} data-cash-row={r.key}><th scope="row"><span>{index+1}. {r.label}</span>{source(r.provenance)}{r.percentage_provenance&&<small>Percentage: {r.percentage_provenance}</small>}</th><td>{r.percentage!=null&&<span>{r.percentage}% · </span>}{r.kind==='count'?(r.value??'Unavailable'):amount(r.value)}{r.key==='emi_allocation'&&r.value!=null&&<small>/workday</small>}{r.key==='shortfall_surplus'&&r.value!=null&&<small>{r.position}</small>}</td></tr>)}
    </tbody></table></div>
    <p className="f-caption"><strong>Late charges: {amount(e.late_charges.value)}</strong> {e.late_charges.value!=null&&e.late_charges.provenance&&source(e.late_charges.provenance)}<br/>{e.late_charges.detail}</p>
    {!!e.workdays.length&&<details><summary>Eligible workday breakdown · exact allocations</summary><div className="f-table-scroll" tabIndex={0}><table className="f-table"><caption>Estimated work receipts settling strictly before the deadline</caption><thead><tr><th>Workday</th><th>Settles</th><th>Payout</th><th>Charging</th><th>Other work</th><th>Cash contribution</th><th>EMI allocation</th></tr></thead><tbody>{e.workdays.map(d=><tr key={d.date}><th scope="row">{d.date}<small>{d.basis} · {d.provenance}</small></th><td>{d.settlement_date}</td>{[d.payout,d.charging,d.other,d.net,d.allocated].map((v,i)=><td key={i}>{amount(v)}</td>)}</tr>)}</tbody><tfoot><tr><th colSpan={6}>Estimated contribution from eligible workdays</th><td>{amount(result.projected_allocation)}</td></tr></tfoot></table></div></details>}
    {!!e.prior_payments.length&&<details><summary>Earlier unpaid obligations reserved once</summary><p>{e.payment_provenance} repayment inputs; confirmed-paid obligations and the selected target are excluded from this reservation.</p>{e.prior_payments.map(p=><p key={p.ref}>{p.ref} · Due {p.due_date} · {amount(p.reserved_amount)} · {p.verification==='reconciled'?'Reconciled amount; see source provenance':'Payment reconciliation pending; conservative reservation'}</p>)}</details>}
    {e.reference_day&&<details><summary>Selected day’s cash inputs · {e.reference_day.date}</summary><p>{source(e.reference_day.provenance)} {e.reference_day.complete_day?'Qualified complete day':'Incomplete or unqualified day; excluded from the complete-day forecast baseline'}</p>{[['Daily payout after fees','payout'],['Charging purchases','charging_cash'],['Other work expenses','other_cost'],['Daily cash contribution','work_cash_surplus']].map(([label,key])=><p key={key}>{label}: {amount(e.reference_day?.summary?.[key])}</p>)}</details>}
    <details><summary>Sources, assumptions and safeguards</summary><ul>{e.notes.map(note=><li key={note}>{note}</li>)}</ul><p>Repayment source: {result.source_ref||'Unavailable'} · Source as of {result.source_as_of||'Unavailable'}. {result.baseline_source}</p></details>
  </div>;
}
