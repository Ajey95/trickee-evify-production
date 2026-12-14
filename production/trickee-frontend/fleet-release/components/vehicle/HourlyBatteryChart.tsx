"use client";
import {useState} from 'react';
import {ResponsiveContainer,ComposedChart,Line,Scatter,XAxis,YAxis,CartesianGrid,Tooltip,Brush} from 'recharts';
import {chartBounds,zoomChart,type ChartWindow} from '@/lib/chart-window';

type Hour={time:number;at:string;hour:string;estimated_soc:number|null;change_pp:number|null;used_change_pp?:number|null;added_change_pp?:number|null;used_kwh:number|null;added_kwh:number|null;recorded_samples:number};
type Interval={start_time:number;end_time:number;activity:string;kind:string;evidence_status:string;duration_minutes:number;used_kwh:number|null;added_kwh:number|null;references:string[]};
export type HourlyBattery={date:string;timezone:string;status:string;hours:Hour[];timeline?:{time:number;estimated_soc:number|null}[];intervals?:Interval[];timing_note?:string|null;recorded:{time:number;observed_at:string;recorded_soc:number}[];issues:string[];method:string;closing_difference_kwh:number|null};
const value=(n:number|null|undefined,suffix='')=>n==null?'Needs verification':`${n.toLocaleString('en-IN',{maximumFractionDigits:2})}${suffix}`;
const clock=(time:number)=>new Date(time).toLocaleTimeString('en-IN',{timeZone:'Asia/Kolkata',hour:'2-digit',minute:'2-digit',hour12:false});
const activityColor=(kind:string)=>kind==='charging'?'var(--accent-teal)':kind==='driving'?'var(--accent-blue, #60a5fa)':kind==='overlap'?'var(--accent-amber)':'var(--text-dim)';

export function HourlyBatteryChart({data}:{data:HourlyBattery}){
 const [window,setWindow]=useState<ChartWindow>(null);
 const curve=data.timeline||data.hours;
 const bounds=chartBounds(curve.length,window);const first=curve[bounds.start]?.time;const last=curve[bounds.end]?.time;
 const visibleHours=data.hours.filter(h=>h.time>=first&&h.time<=last);
 const recorded=data.recorded.filter(p=>p.time>=first&&p.time<=last);
 const timeLabel=(time:number)=>time===data.hours[data.hours.length-1]?.time?'24:00':clock(time);
 const valid=data.hours.some(h=>h.estimated_soc!=null)||recorded.length>0;
 return <div className="finance-product"><section className="f-card" aria-label="Hourly battery change">
  <div className="f-section-head"><div><h3>Battery level and hourly change</h3><p className="f-caption">{data.date} · 00:00–24:00 IST · choose the activity date above</p></div><span className="f-seed-label">Estimated activity · recorded SOC shown separately</span></div>
  <p className="f-caption">The battery line rises during estimated charging and falls during estimated driving. Every activity boundary is retained, including a rise and drop within the same hour. Provider dots retain their original times. Expand the activity periods below to see each driving and charging interval.</p>
  <div className="f-chart-legend"><span><i style={{background:'var(--accent-teal)'}}/>Estimated battery (%)</span><span><i style={{background:'var(--accent-amber)'}}/>Provider SOC samples ({data.recorded.length})</span></div>
  <p className="f-caption">Flat sections mean no timed energy entry, not confirmed parking or waiting. Estimated work can occupy only part of the day. See the source activity and recording gaps below; no extra charging, driving or battery drain is invented.</p>
  {!data.recorded.length&&<p className="f-caption">No retained provider SOC samples on this date. The workday curve remains an estimate.</p>}
  {data.issues.map(issue=><p key={issue} role="alert" className="text-sm text-accent-amber">{issue}</p>)}
  {data.timing_note&&<p role="alert" className="text-sm text-accent-amber">{data.timing_note}</p>}
  {valid?<>
   <div className="f-chart-controls" role="group" aria-label="Hourly battery zoom controls">
    <button type="button" className="f-button" disabled={bounds.count<=3} onClick={()=>setWindow(zoomChart(curve.length,window,'in',3))}>Zoom in</button>
    <button type="button" className="f-button" disabled={!window} onClick={()=>setWindow(zoomChart(curve.length,window,'out',3))}>Zoom out</button>
    <button type="button" className="f-button" disabled={!window} onClick={()=>setWindow(null)}>Reset</button>
   </div>
   <div style={{height:350,width:'100%'}} role="img" aria-label="Battery line rising during charging and falling during driving by time in IST; values available below">
    <ResponsiveContainer width="100%" height="100%"><ComposedChart data={curve} margin={{top:15,right:15,left:0,bottom:5}}>
     <CartesianGrid stroke="var(--bg-border)" strokeDasharray="3 3"/>
     <XAxis dataKey="time" type="number" scale="time" domain={[first,last]} ticks={visibleHours.map(h=>h.time)} interval="preserveStartEnd" allowDuplicatedCategory={false} allowDataOverflow tickFormatter={timeLabel} stroke="var(--text-dim)" minTickGap={28}/>
     <YAxis yAxisId="soc" domain={[0,100]} unit="%" stroke="var(--text-dim)" width={48}/>
     <Tooltip labelFormatter={label=>Number.isFinite(Number(label))?`${timeLabel(Number(label))} IST`:'Provider SOC sample'} contentStyle={{background:'var(--bg-card)',color:'var(--text-primary)',border:'1px solid var(--bg-border)',borderRadius:10}} formatter={(n,name)=>name==='time'?[`${timeLabel(Number(n))} IST`,'Time']:[value(typeof n==='number'?n:null,name==='Provider SOC'||name==='Estimated battery'?'%':' pp'),name]}/>
     <Line yAxisId="soc" data={curve} type="linear" dataKey="estimated_soc" name="Estimated battery" stroke="var(--accent-teal)" strokeWidth={2.5} dot={false} connectNulls={false} isAnimationActive={false}/>
     <Scatter yAxisId="soc" data={recorded} dataKey="recorded_soc" name="Provider SOC" fill="var(--accent-amber)" isAnimationActive={false}/>
     <Brush dataKey="time" tickFormatter={timeLabel} height={24} travellerWidth={8} stroke="var(--accent-teal)" fill="var(--bg-card)" startIndex={bounds.start} endIndex={bounds.end} onChange={({startIndex,endIndex})=>{if(startIndex!=null&&endIndex!=null)setWindow(startIndex===0&&endIndex===curve.length-1?null:{start:startIndex,end:endIndex});}}/>
    </ComposedChart></ResponsiveContainer>
   </div>
  </>:<p className="f-caption">Hourly battery evidence needs verification for this date.</p>}
  <details className="mt-3"><summary className="cursor-pointer text-sm text-accent-teal">View hourly values and calculation</summary>
   <p className="f-caption mt-3">Energy used is net of regen. Energy added is after charging losses. Each hourly change covers the hour ending at its displayed time; 00:00 is the opening inventory. A gain does not establish an observed charging visit.</p>
   <div className="f-table-scroll" tabIndex={0} role="region" aria-label="Hourly battery values"><table className="f-table"><thead><tr><th>Time (IST)</th><th>Estimated SOC</th><th>Hourly net change</th><th>Driving drop</th><th>Charging gain</th><th>Net used</th><th>Added</th><th>Provider samples</th></tr></thead><tbody>{data.hours.map(h=><tr key={h.time}><td>{h.hour}</td><td>{value(h.estimated_soc,'%')}</td><td>{value(h.change_pp,' pp')}</td><td>{value(h.used_change_pp,' pp')}</td><td>{value(h.added_change_pp,' pp')}</td><td>{value(h.used_kwh,' kWh')}</td><td>{value(h.added_kwh,' kWh')}</td><td>{h.recorded_samples}</td></tr>)}</tbody></table></div>
   <p className="f-caption mt-3">{data.method}</p>
  </details>
  {!!data.intervals?.length&&<details className="mt-3"><summary className="cursor-pointer text-sm text-accent-teal">View driving, charging and unallocated periods</summary><p className="f-caption mt-3">These are estimated energy timings from the existing work ledger. They do not establish a charger visit, customer trip or reason for stationary time. No timed energy activity is unknown activity, not confirmed parking.</p><div className="f-table-scroll" role="region" aria-label="Battery activity periods" tabIndex={0}><table className="f-table"><thead><tr><th>Time (IST)</th><th>Activity / evidence</th><th>Minutes</th><th>Used</th><th>Added</th></tr></thead><tbody>{data.intervals.map(i=><tr key={i.start_time}><td>{timeLabel(i.start_time)}–{timeLabel(i.end_time)}</td><td><span style={{color:activityColor(i.kind==='unallocated'?'unknown':i.kind)}}>{i.activity}</span><div className="text-xs text-text-dim">{i.evidence_status==='unknown'?'Activity unknown':'Estimated'}{i.references.length?` · ${i.references.join(', ')}`:''}</div></td><td>{value(i.duration_minutes)}</td><td>{value(i.used_kwh,' kWh')}</td><td>{value(i.added_kwh,' kWh')}</td></tr>)}</tbody></table></div></details>}
 </section></div>;
}
