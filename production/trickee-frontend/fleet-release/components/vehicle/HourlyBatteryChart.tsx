"use client";
import {useRef,useState} from 'react';
import {ResponsiveContainer,ComposedChart,Line,Scatter,Bar,Cell,XAxis,YAxis,CartesianGrid,Tooltip,ReferenceLine,Brush} from 'recharts';
import {chartBounds,zoomChart,type ChartWindow} from '@/lib/chart-window';

type Hour={time:number;at:string;hour:string;estimated_soc:number|null;change_pp:number|null;used_kwh:number|null;added_kwh:number|null;recorded_samples:number};
export type HourlyBattery={date:string;timezone:string;status:string;hours:Hour[];recorded:{time:number;observed_at:string;recorded_soc:number}[];issues:string[];method:string;closing_difference_kwh:number|null};
const value=(n:number|null|undefined,suffix='')=>n==null?'Needs verification':`${n.toLocaleString('en-IN',{maximumFractionDigits:2})}${suffix}`;
const clock=(time:number)=>new Date(time).toLocaleTimeString('en-IN',{timeZone:'Asia/Kolkata',hour:'2-digit',minute:'2-digit',hour12:false});

export function HourlyBatteryChart({data}:{data:HourlyBattery}){
 const [window,zoom]=useState<ChartWindow>(null);
 const [selected,pick]=useState<number|null>(null);
 const [sample,setSample]=useState<HourlyBattery["recorded"][number]|null>(null);
 const details=useRef<HTMLDetailsElement>(null);
 function setWindow(next:ChartWindow){pick(null);setSample(null);zoom(next);}
 const bounds=chartBounds(data.hours.length,window);const first=data.hours[bounds.start]?.time;const last=data.hours[bounds.end]?.time;
 const visibleHours=data.hours.slice(bounds.start,bounds.end+1);
 const recorded=data.recorded.filter(p=>p.time>=first&&p.time<=last);
 const valid=data.hours.some(h=>h.estimated_soc!=null)||recorded.length>0;
 return <div className="finance-product"><section className="f-card" aria-label="Hourly battery change">
  <div className="f-section-head"><div><h3>Battery level and hourly change</h3><p className="f-caption">{data.date} · 00:00–24:00 IST · choose the activity date above</p></div><span className="f-seed-label">Estimated workday + provider samples</span></div>
  <p className="f-caption">The line shows estimated battery level through the workday. Bars above zero show hourly gains; bars below zero show hourly drops. Provider dots use original reading times and are not joined across recording gaps.</p>
  <div className="f-chart-legend"><span><i style={{background:'var(--accent-teal)'}}/>Estimated battery (%)</span><span><i style={{background:'var(--accent-amber)'}}/>Provider SOC samples ({data.recorded.length})</span><span>Hourly change: percentage points (pp)</span></div>
  {!data.recorded.length&&<p className="f-caption">No retained provider SOC samples on this date. The workday curve remains an estimate.</p>}
  {data.issues.map(issue=><p key={issue} role="alert" className="text-sm text-accent-amber">{issue}</p>)}
  {valid?<>
   <div className="f-chart-controls" role="group" aria-label="Hourly battery zoom controls">
    <button type="button" className="f-button" disabled={bounds.count<=3} onClick={()=>setWindow(zoomChart(data.hours.length,window,'in',3))}>Zoom in</button>
    <button type="button" className="f-button" disabled={!window} onClick={()=>setWindow(zoomChart(data.hours.length,window,'out',3))}>Zoom out</button>
    <button type="button" className="f-button" disabled={!window} onClick={()=>setWindow(null)}>Reset</button>
   </div>
   <p className="f-caption">X · Time (IST)　 Y · Charge (%) and change (percentage points)</p>
   <div style={{height:350,width:'100%'}} role="img" aria-label="Battery percentage and hourly gains or drops by time in IST; values available below">
    <ResponsiveContainer width="100%" height="100%"><ComposedChart onClick={point=>{
      const time=Number(point?.activeLabel);
      if(visibleHours.some(h=>h.time===time)){setSample(null);pick(time);if(details.current)details.current.open=true;}
    }} data={data.hours} margin={{top:15,right:15,left:0,bottom:5}}>
     <CartesianGrid stroke="var(--bg-border)" strokeDasharray="3 3"/>
     <XAxis dataKey="time" type="number" scale="time" domain={[first,last]} ticks={visibleHours.map(h=>h.time)} interval="preserveStartEnd" allowDataOverflow tickFormatter={clock} stroke="var(--text-dim)" minTickGap={28}/>
     <YAxis yAxisId="soc" domain={[0,100]} unit="%" stroke="var(--text-dim)" width={48}/>
     <YAxis yAxisId="change" orientation="right" unit=" pp" stroke="var(--text-dim)" width={65}/>
     <ReferenceLine yAxisId="change" y={0} stroke="var(--bg-border)"/>
     <Tooltip labelFormatter={label=>Number.isFinite(Number(label))?`${clock(Number(label))} IST`:'Provider SOC sample'} contentStyle={{background:'var(--bg-card)',color:'var(--text-primary)',border:'1px solid var(--bg-border)',borderRadius:10}} formatter={(n,name)=>name==='time'?[`${clock(Number(n))} IST`,'Time']:[value(typeof n==='number'?n:null,name==='Hourly change'?' pp':'%'),name]}/>
     <Bar yAxisId="change" dataKey="change_pp" name="Hourly change" maxBarSize={16} isAnimationActive={false}>{visibleHours.map(h=><Cell key={h.time} fill={h.change_pp!=null&&h.change_pp<0?'var(--accent-red)':'var(--accent-teal)'} fillOpacity={.8}/>)}</Bar>
     <Line yAxisId="soc" type="linear" dataKey="estimated_soc" name="Estimated battery" stroke="var(--accent-teal)" strokeWidth={2.5} dot={false} connectNulls={false} isAnimationActive={false}/>
     <Scatter onClick={(_,index,event)=>{
       event.stopPropagation();
       setSample(recorded[index]);pick(null);
       if(details.current)details.current.open=true;
     }} yAxisId="soc" data={recorded} dataKey="recorded_soc" name="Provider SOC" fill="var(--accent-amber)" isAnimationActive={false}/>
     <Brush dataKey="hour" height={24} travellerWidth={8} stroke="var(--accent-teal)" fill="var(--bg-card)" startIndex={bounds.start} endIndex={bounds.end} onChange={({startIndex,endIndex})=>{if(startIndex!=null&&endIndex!=null)setWindow(startIndex===0&&endIndex===data.hours.length-1?null:{start:startIndex,end:endIndex});}}/>
    </ComposedChart></ResponsiveContainer>
   </div>
  </>:<p className="f-caption">Hourly battery evidence needs verification for this date.</p>}
  <details ref={details} className="mt-3"><summary className="cursor-pointer text-sm text-accent-teal">View hourly values</summary>
   {(selected!=null||window||sample)&&<button type="button" className="f-button" onClick={()=>setWindow(null)}>Show all values</button>}
   {sample ? <p>{new Date(sample.time).toLocaleTimeString("en-IN",{timeZone:"Asia/Kolkata"})} IST · Provider charge {value(sample.recorded_soc,"%")}</p> : <>
   <p className="f-caption mt-3">Energy used is net of regen. Energy added is after charging losses. Each hourly change covers the hour ending at its displayed time; 00:00 is the opening inventory. A gain does not establish an observed charging visit.</p>
   <div className="f-table-scroll" tabIndex={0}><table className="f-table"><thead><tr><th>Time (IST)</th><th>Estimated SOC</th><th>Hourly change</th><th>Net used</th><th>Added</th><th>Provider samples</th></tr></thead><tbody>{visibleHours.filter(h=>selected==null||selected===h.time).map(h=><tr key={h.time}><td>{h.hour}</td><td>{value(h.estimated_soc,'%')}</td><td>{value(h.change_pp,' pp')}</td><td>{value(h.used_kwh,' kWh')}</td><td>{value(h.added_kwh,' kWh')}</td><td>{h.recorded_samples}</td></tr>)}</tbody></table></div>
   <p className="f-caption mt-3">{data.method}</p></>}
  </details>
 </section></div>;
}
