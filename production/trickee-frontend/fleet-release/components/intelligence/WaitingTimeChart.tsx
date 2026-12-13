"use client";
import {useRef,useState} from 'react';
import {Bar,BarChart,CartesianGrid,ResponsiveContainer,Tooltip,XAxis,YAxis} from 'recharts';
import {Card,CardContent,CardHeader,CardTitle} from '@/fleet-release/components/ui/Card';
import {Button} from '@/fleet-release/components/ui/Button';
import {downloadEstimateCsv} from '@/lib/finance-estimate-csv';

type WaitingTime={bins:{band:string;count:number;minutes:string}[];count:number|null;known_count:number;unknown_duration_count:number;source_days:number;missing_source_days:number;total_minutes:string|null;average_minutes:string|null;unobserved_minutes:string|null;assumed_turnaround_count:number;method:string};
const display=(value:number|string|null|undefined)=>value==null?'Needs verification':Number(value).toLocaleString('en-IN',{maximumFractionDigits:2});
export function WaitingTimeChart({data,period,loading=false,className=''}:{data?:WaitingTime;period?:{start:string;end:string};loading?:boolean;className?:string}){
 const [measure,setMeasure]=useState<'count'|'minutes'>('count');
 const details=useRef<HTMLDetailsElement>(null);
 const [selected,pick]=useState<string|null>(null);
 const bins=data?.bins.map(row=>({...row,minutes:Number(row.minutes)}))||[];
 const totalCount=bins.reduce((sum,row)=>sum+row.count,0);
 const totalMinutes=bins.reduce((sum,row)=>sum+row.minutes,0);
 const csv=()=>{if(!data)return;downloadEstimateCsv([
  ['Waiting time and frequency','Inferred intervals'],['Period start',period?.start||'Needs verification'],['Period end',period?.end||'Needs verification'],
  ['Waiting intervals',data.count??'Needs verification'],['Known duration intervals',data.known_count],['Unknown duration intervals',data.unknown_duration_count],['Total known waiting minutes',data.total_minutes??'Needs verification'],['Average known waiting minutes',data.average_minutes??'Needs verification'],['Unobserved minutes excluded',data.unobserved_minutes??'Needs verification'],['Days without interval evidence',data.missing_source_days],['Assumed trip turnarounds (separate)',data.assumed_turnaround_count],['Method',data.method],
  ['Waiting duration band','Number of times','Total waiting minutes'],...data.bins.map(row=>[row.band,row.count,row.minutes]),
 ],'trickee-waiting-time.csv');};
 return <Card className={className}><section aria-label="Waiting time and frequency">
  <CardHeader><CardTitle>Waiting time & frequency</CardTitle></CardHeader>
  <CardContent className="space-y-4">
   {loading?<p role="status">Loading waiting durations…</p>:<>
    <p className="text-xs text-text-dim">Fleet-wide · {period?.start||'Period needs verification'}{period?.end?` to ${period.end}`:''} · Inferred from available observations</p>
    <dl className="grid grid-cols-3 gap-3 text-sm"><div><dt className="text-xs text-text-dim">Number of waits</dt><dd className="font-semibold">{display(data?.count)}</dd></div><div><dt className="text-xs text-text-dim">Total known waiting</dt><dd className="font-semibold">{display(data?.total_minutes)}{data?.total_minutes!=null?' min':''}</dd></div><div><dt className="text-xs text-text-dim">Average known wait</dt><dd className="font-semibold">{display(data?.average_minutes)}{data?.average_minutes!=null?' min':''}</dd></div></dl>
    {data&&data.known_count>0?<>
     <div role="group" aria-label="Waiting chart measure" className="flex flex-wrap gap-2"><Button type="button" size="sm" variant={measure==='count'?'primary':'outline'} aria-pressed={measure==='count'} onClick={()=>setMeasure('count')}>Number of times</Button><Button type="button" size="sm" variant={measure==='minutes'?'primary':'outline'} aria-pressed={measure==='minutes'} onClick={()=>setMeasure('minutes')}>Total waiting minutes</Button></div>
     <p className="text-xs text-text-dim">{measure==='count'?'Number of times in each waiting-duration band (minutes)':'Total waiting minutes in each duration band'}</p>
     <p className="text-xs text-text-dim">X · Wait duration (min)　 Y · {measure==='count'?'Waits (count)':'Total wait (min)'}</p>
     <div role="group" aria-label="Waiting duration distribution" className="h-[270px]">
      <ResponsiveContainer width="100%" height="100%"><BarChart onClick={point=>{
      if(point?.activeLabel!=null){pick(String(point.activeLabel));if(details.current)details.current.open=true;}
    }} data={bins} margin={{top:12,right:12,left:0,bottom:8}}>
       <CartesianGrid stroke="var(--bg-border)" strokeDasharray="3 3" vertical={false}/><XAxis dataKey="band" tickFormatter={value=>value.replace(' min','')} tick={{fill:'var(--text-dim)',fontSize:11}} interval={0} height={36}/><YAxis tick={{fill:'var(--text-dim)',fontSize:11}} allowDecimals={measure==='minutes'} width={48}/>
       <Tooltip cursor={false} content={({active,payload,label})=>{const row=payload?.[0]?.payload;return active&&row?<div className="rounded-lg border border-bg-border bg-bg-card p-3 text-sm text-text-primary"><p>{label}</p><p>{display(row.count)} times</p><p>{display(row.minutes)} min total</p></div>:null;}}/>
       <Bar dataKey={measure} name={measure==='count'?'Number of times':'Total waiting minutes'} fill="var(--accent-teal)" radius={[4,4,0,0]} maxBarSize={38} isAnimationActive={false}/>
      </BarChart></ResponsiveContainer>
     </div>
    </>:<p role="status" className="text-sm text-text-dim">{data?.count===0?'No waiting intervals inferred in this period.':'Waiting durations need verification.'}</p>}
    {data&&<details ref={details} className="text-xs text-text-dim"><summary className="cursor-pointer">Waiting values & sources</summary>{selected!=null&&<button type="button" onClick={()=>pick(null)}>Show all values</button>}<p className="my-2">{data.method}</p><p>Unknown durations: {data.unknown_duration_count}. Days without interval evidence: {data.missing_source_days}. Recording gaps: {display(data.unobserved_minutes)} min excluded.</p><p className="my-2">Assumed trip turnarounds: {display(data.assumed_turnaround_count)}. These are work-plan assumptions and are not included as inferred waits.</p><table className="w-full text-left"><thead><tr><th>Waiting duration</th><th>Waits{totalCount>0?" / total":""}</th><th>Minutes{totalMinutes>0?" / total":""}</th></tr></thead><tbody>{data.bins.filter(row=>selected==null||selected===row.band).map(row=><tr key={row.band}><td>{row.band}</td><td>{display(row.count)}{totalCount>0&&"/"+display(totalCount)}</td><td>{display(row.minutes)}{totalMinutes>0&&"/"+display(totalMinutes)}</td></tr>)}</tbody></table><Button type="button" size="sm" variant="outline" className="mt-3" onClick={csv}>Download waiting CSV</Button></details>}
   </>}
  </CardContent>
 </section></Card>;
}
