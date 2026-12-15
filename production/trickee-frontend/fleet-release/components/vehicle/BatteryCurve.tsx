"use client";
import {useState} from 'react';
import {ResponsiveContainer,ComposedChart,Line,Scatter,XAxis,YAxis,CartesianGrid,Tooltip,Brush,ReferenceLine} from 'recharts';
import {chartBounds,zoomChart,type ChartWindow} from '@/lib/chart-window';

export type BatteryPoint={time:number;soc:number|null;recorded_line?:number|null;connection_line?:number|null};
export type SocReading=BatteryPoint&{observed_at:string;charging?:string|null;source_field?:string|null;source_clock?:string|null;source_row?:number|null};
export const batteryTime=(at:number|string)=>new Date(at).toLocaleString('en-IN',{timeZone:'Asia/Kolkata',day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit',hour12:false});
export function BatteryTooltip({active,label,payload}:{active?:boolean;label?:number|string;payload?:readonly {payload?:BatteryPoint}[]}){
 const point=payload?.find(p=>p.payload?.soc!=null)?.payload;
 if(!active||!point||point.soc==null)return null;
 return <div className="rounded-lg border border-bg-border bg-bg-card p-3 text-sm text-text-primary"><p>{batteryTime(Number(label??point.time))} IST</p><p className="font-semibold">SOC {point.soc.toFixed(2)}%</p></div>;
}

export function BatteryCurve({points,readings=[],start,end,forecast=false,reserve,label}:{points:BatteryPoint[];readings?:SocReading[];start:number;end:number;forecast?:boolean;reserve?:number;label?:string}){
 const [window,setWindow]=useState<ChartWindow>(null);const bounds=chartBounds(points.length,window);
 const first=window?points[bounds.start]?.time:start,last=window?points[bounds.end]?.time:end;
 const marks=points.map(p=>p.time).filter(at=>at>=first&&at<=last);
 // Recharts needs direct graphical children; an empty Scatter can reuse parent data.
 const ordinary=readings.filter(p=>!p.charging),recorded=readings.filter(p=>p.charging==='recorded'),inferred=readings.filter(p=>p.charging==='inferred');
 const clock=(at:number)=>at===end&&!forecast?'24:00':new Date(at).toLocaleTimeString('en-IN',{timeZone:'Asia/Kolkata',hour:'2-digit',minute:'2-digit',hour12:false});
 return <><div className="f-chart-controls" role="group" aria-label="Battery curve zoom"><button type="button" className="f-button" disabled={bounds.count<=3} onClick={()=>setWindow(zoomChart(points.length,window,'in',3))}>Zoom in</button><button type="button" className="f-button" disabled={!window} onClick={()=>setWindow(zoomChart(points.length,window,'out',3))}>Zoom out</button><button type="button" className="f-button" disabled={!window} onClick={()=>setWindow(null)}>Reset</button></div>
 <div style={{height:350,width:'100%',minWidth:0}} role="img" aria-label={label||(forecast?'Next 24 hours SOC forecast':'SOC history with recorded and inferred charging')}><ResponsiveContainer width="100%" height="100%"><ComposedChart data={points} margin={{top:18,right:18,left:0,bottom:5}}>
  <CartesianGrid stroke="var(--bg-border)" strokeDasharray="3 3"/><XAxis dataKey="time" type="number" scale="time" domain={[first,last]} ticks={marks} allowDuplicatedCategory={false} allowDataOverflow tickFormatter={clock} minTickGap={28} stroke="var(--text-dim)"/><YAxis yAxisId="soc" domain={[0,100]} unit="%" width={50} stroke="var(--text-dim)"/>
  <Tooltip content={<BatteryTooltip/>}/>
  {reserve!=null&&<ReferenceLine yAxisId="soc" y={reserve} stroke="var(--accent-amber)" strokeDasharray="5 4" label={{value:`Reserve ${reserve}%`,position:'insideTopRight',fill:'var(--accent-amber)'}}/>}
  {!forecast&&<Line yAxisId="soc" data={points} dataKey="connection_line" name="Connected readings" stroke="var(--text-dim)" strokeWidth={1.5} strokeDasharray="5 5" dot={false} connectNulls={false} isAnimationActive={false}/>}
  <Line yAxisId="soc" data={points} dataKey={forecast?'soc':'recorded_line'} name="SOC" stroke="var(--accent-teal)" strokeWidth={2.5} dot={false} connectNulls={false} isAnimationActive={false}/>
  {!forecast&&ordinary.length>0&&<Scatter yAxisId="soc" dataKey="soc" data={ordinary} name="SOC reading" fill="var(--accent-teal)" stroke="var(--text-primary)" strokeWidth={.6} isAnimationActive={false}/>}
  {!forecast&&recorded.length>0&&<Scatter yAxisId="soc" dataKey="soc" data={recorded} name="Recorded charging" fill="#4ade80" stroke="var(--text-primary)" strokeWidth={.6} isAnimationActive={false}/>}
  {!forecast&&inferred.length>0&&<Scatter yAxisId="soc" dataKey="soc" data={inferred} name="Inferred charging" fill="#60a5fa" stroke="var(--text-primary)" strokeWidth={.6} isAnimationActive={false}/>}
  <Brush dataKey="time" tickFormatter={clock} height={24} travellerWidth={8} stroke="var(--accent-teal)" fill="var(--bg-card)" startIndex={bounds.start} endIndex={bounds.end} onChange={({startIndex,endIndex})=>{if(startIndex!=null&&endIndex!=null)setWindow(startIndex===0&&endIndex===points.length-1?null:{start:startIndex,end:endIndex});}}/>
 </ComposedChart></ResponsiveContainer></div></>;
}
