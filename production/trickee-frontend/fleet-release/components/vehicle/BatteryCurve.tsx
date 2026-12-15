"use client";
import {useState,useId,useMemo,useEffect} from 'react';
import {ResponsiveContainer,ComposedChart,Line,Scatter,XAxis,YAxis,CartesianGrid,Tooltip,Brush,ReferenceLine} from 'recharts';
import {chartBounds,zoomChart,type ChartWindow} from '@/lib/chart-window';
import {activityBands,activityStops,ACTIVITY_STYLES,type BatteryActivity} from '@/lib/battery-activity';

export type BatteryPoint={time:number;soc:number|null;recorded_line?:number|null;connection_line?:number|null;evidence_status?:string};
export type SocReading=BatteryPoint&{observed_at:string;charging?:string|null;source_field?:string|null;source_clock?:string|null;source_row?:number|null};
export const batteryTime=(at:number|string)=>new Date(at).toLocaleString('en-IN',{timeZone:'Asia/Kolkata',day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit',hour12:false});
export function BatteryTooltip({active,label,payload}:{active?:boolean;label?:number|string;payload?:readonly {payload?:BatteryPoint}[]}){
 const point=payload?.find(p=>p.payload?.soc!=null)?.payload;
 if(!active||!point||point.soc==null)return null;
 if(point.evidence_status==='interpolated')return <div className="rounded-lg border border-bg-border bg-bg-card p-3 text-sm text-text-primary"><p>{batteryTime(Number(label??point.time))} IST</p><p>No recorded SOC at this time</p></div>;
 return <div className="rounded-lg border border-bg-border bg-bg-card p-3 text-sm text-text-primary"><p>{batteryTime(Number(label??point.time))} IST</p><p className="font-semibold">SOC {point.soc.toFixed(2)}%</p></div>;
}

export function BatteryCurve({points,readings=[],start,end,forecast=false,connectReadings=false,reserve,label,activities=[],storageKey}:{points:BatteryPoint[];readings?:SocReading[];start:number;end:number;forecast?:boolean;connectReadings?:boolean;reserve?:number;label?:string;activities?:BatteryActivity[];storageKey?:string}){
 const [window,setWindow]=useState<ChartWindow>(null);const bounds=chartBounds(points.length,window);
 const [restoredKey,setRestoredKey]=useState<string|null>(null);
 useEffect(()=>{if(!storageKey)return;try{const saved=JSON.parse(globalThis.sessionStorage.getItem(storageKey)||'null');if(Number.isFinite(saved?.start)&&Number.isFinite(saved?.end)&&saved.start>=0&&saved.end>saved.start){if(saved.kind==='indices')setWindow({start:saved.start,end:saved.end});else if(saved.end<=24){const first=points[0]?.time||start;const a=Math.max(0,points.findIndex(p=>p.time>=first+saved.start*3600000));const b=points.reduce((last,p,i)=>p.time<=first+saved.end*3600000?i:last,a);setWindow({start:a,end:b});}}}catch{}setRestoredKey(storageKey);},[storageKey,points,start]);
 useEffect(()=>{if(!storageKey||restoredKey!==storageKey)return;try{globalThis.sessionStorage.setItem(storageKey,JSON.stringify(window?{...window,kind:'indices'}:null));}catch{}},[storageKey,restoredKey,window]);
 const [width,setWidth]=useState(0);const gradientId='battery-activity-'+useId().replace(/[^a-zA-Z0-9_-]/g,'');
 const first=window?points[bounds.start]?.time:start,last=window?points[bounds.end]?.time:end;
 const marks=points.map(p=>p.time).filter(at=>at>=first&&at<=last);
 const bands=useMemo(()=>activities.length?activityBands(activities,first,last):[],[activities,first,last]);
 const stops=activityStops(bands,first,last,width);
 // Recharts needs direct graphical children; an empty Scatter can reuse parent data.
 const ordinary=readings.filter(p=>!p.charging),recorded=readings.filter(p=>p.charging==='recorded'),inferred=readings.filter(p=>p.charging==='inferred');
 const clock=(at:number)=>at===end&&!forecast?'24:00':new Date(at).toLocaleTimeString('en-IN',{timeZone:'Asia/Kolkata',hour:'2-digit',minute:'2-digit',hour12:false});
 return <><div className="f-chart-controls" role="group" aria-label="Battery curve zoom"><button type="button" className="f-button" disabled={bounds.count<=3} onClick={()=>setWindow(zoomChart(points.length,window,'in',3))}>Zoom in</button><button type="button" className="f-button" disabled={!window} onClick={()=>setWindow(zoomChart(points.length,window,'out',3))}>Zoom out</button><button type="button" className="f-button" disabled={!window} onClick={()=>setWindow(null)}>Reset</button></div>
 <div style={{height:350,width:'100%',minWidth:0}} data-storage-key={storageKey} role="img" aria-label={label||(forecast?'Next 24 hours SOC forecast':'SOC history with recorded and inferred charging')}><ResponsiveContainer width="100%" height="100%" onResize={next=>setWidth(next)}><ComposedChart data={points} margin={{top:18,right:18,left:0,bottom:5}}>
  {bands.length>0&&<defs><linearGradient id={gradientId} gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="100%" y2="0">{stops.map((s,i)=><stop key={i} offset={`${s.offset}%`} stopColor={s.color}/>)}</linearGradient></defs>}
  <CartesianGrid stroke="var(--bg-border)" strokeDasharray="3 3"/><XAxis dataKey="time" type="number" scale="time" domain={[first,last]} ticks={marks} allowDuplicatedCategory={false} allowDataOverflow tickFormatter={clock} minTickGap={28} stroke="var(--text-dim)"/><YAxis yAxisId="soc" domain={[0,100]} unit="%" width={50} stroke="var(--text-dim)"/>
  <Tooltip content={<BatteryTooltip/>}/>
  {reserve!=null&&<ReferenceLine yAxisId="soc" y={reserve} stroke="var(--accent-amber)" strokeDasharray="5 4" label={{value:`Reserve ${reserve}%`,position:'insideTopRight',fill:'var(--accent-amber)'}}/>}
  {!forecast&&!connectReadings&&<Line yAxisId="soc" data={points} dataKey="connection_line" name="Connected readings" stroke="var(--text-dim)" strokeWidth={1.5} strokeDasharray="5 5" dot={false} connectNulls={false} isAnimationActive={false}/>}
  <Line yAxisId="soc" data={points} dataKey={forecast||connectReadings?'soc':'recorded_line'} name="SOC" stroke={bands.length?`url(#${gradientId})`:'var(--accent-teal)'} strokeWidth={2.5} dot={false} connectNulls={false} isAnimationActive={false}/>
  {!forecast&&ordinary.length>0&&<Scatter yAxisId="soc" dataKey="soc" data={ordinary} name="SOC reading" fill="var(--accent-teal)" stroke="var(--text-primary)" strokeWidth={.6} isAnimationActive={false}/>}
  {!forecast&&recorded.length>0&&<Scatter yAxisId="soc" dataKey="soc" data={recorded} name="Recorded charging" fill="#4ade80" stroke="var(--text-primary)" strokeWidth={.6} isAnimationActive={false}/>}
  {!forecast&&inferred.length>0&&<Scatter yAxisId="soc" dataKey="soc" data={inferred} name="Inferred charging" fill="#60a5fa" stroke="var(--text-primary)" strokeWidth={.6} isAnimationActive={false}/>}
  <Brush dataKey="time" tickFormatter={clock} height={24} travellerWidth={8} stroke="var(--accent-teal)" fill="var(--bg-card)" startIndex={bounds.start} endIndex={bounds.end} onChange={({startIndex,endIndex})=>{if(startIndex!=null&&endIndex!=null)setWindow(startIndex===0&&endIndex===points.length-1?null:{start:startIndex,end:endIndex});}}/>
 </ComposedChart></ResponsiveContainer></div>
 {bands.length>0&&<><div style={{marginLeft:50,marginRight:18}} role="img" aria-label="Activity timeline aligned with the SOC chart; exact intervals are in the activity table"><svg width="100%" height="34" aria-hidden="true">{bands.map((b,i)=>{const left=(b.start-first)/(last-first)*100,span=(b.end-b.start)/(last-first)*100;const role=ACTIVITY_STYLES[b.category];return <g key={i}><title>{!forecast&&b.category==='unknown'?'Activity unobserved':!forecast&&b.category==='parking'?'Parking · inferred':!forecast&&b.category==='waiting'?'Stationary / waiting':role.label}: {batteryTime(b.start)}–{batteryTime(b.end)} IST</title><rect data-activity={b.category} x={`${left}%`} y="3" width={`${span}%`} height="25" fill={role.color} stroke="var(--bg-card)" strokeWidth="1"/>{span*(width?width-68:320)/100>32&&<text x={`${left+span/2}%`} y="20" fill="#08121d" textAnchor="middle" fontSize="10" fontWeight="600">{role.short}</text>}</g>;})}</svg></div><div className="f-chart-legend flex flex-wrap gap-3" aria-label={forecast?'Forecast activity legend':'Historical activity legend'}>{Object.entries(ACTIVITY_STYLES).filter(([key])=>key!=='unknown'||bands.some(b=>b.category==='unknown')).map(([key,role])=><span key={key}><i style={{background:role.color}}/>{!forecast&&key==='unknown'?'Activity unobserved / conflicting':!forecast&&key==='parking'?'Parking · inferred':!forecast&&key==='waiting'?'Stationary / waiting':!forecast&&key==='charging'?'Charging evidence':role.label}</span>)}</div></>}
 </>;
}
