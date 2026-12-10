import React,{useEffect,useRef,useState} from "react";
import {useRead,useUI,useClient,Notice} from "./ui";
import {query,type Asset,type Data} from "./model";
import {Export} from "./Sharing";
import {formatted,records} from "./presentation";

export function VehicleHistory({asset}:{asset:Asset}) {
  const {Section,Text,Bars,Field,Button}=useUI();
  const [start,setStart]=useState(asset.history?.start_date||""),[end,setEnd]=useState(asset.history?.end_date||"");
  const [period,select]=useState({start,end}),[version,refresh]=useState(0);
  const client=useClient(),[clockTick,tick]=useState(0),previousClock=useRef("");
  const clock=useRead<Data>(asset.history?query('/mobile/finance/history',{asset_id:asset.id,clock_only:true}):null,clockTick);
  useEffect(()=>{const timer=setInterval(()=>{if(client.current())tick(v=>v+1);},(clock.data?.replay as Data|undefined)?.state==="playing"?5000:30000);return()=>clearInterval(timer);},[client,clock.data?.replay]);
  useEffect(()=>{
    if(!clock.data)return;
    const signature=JSON.stringify(clock.data.replay);
    if(previousClock.current&&previousClock.current!==signature)refresh(v=>v+1);
    previousClock.current=signature;
  },[clock.data]);
  const path=query("/mobile/finance/history",{asset_id:asset.id,...period});
  const read=useRead<Data>(asset.history?path:null,version,true);
  const row=records(read.data?.assets)[0];
  const daily=records(row?.daily);
  const series=(row?.series||{}) as Data;
  const fields=(row?.fields||{}) as Data;
  return <Section title="Historical vehicle evidence">
    <Text>Provider history · simulated assignment. These are not this driver&apos;s verified trips and cannot authorise current driving.</Text>
    {clock.data?.replay&&<Text>Historical replay: {String((clock.data.replay as Data).as_of||"Not started")} · {String((clock.data.replay as Data).state||"Unknown")}. Reporting-day close.</Text>}
    {!asset.history?<Text>No historical demonstration is assigned. Use Routes for current qualified journey guidance.</Text>:<>
      <Field label="History from date" value={start} onChange={setStart} kind="date"/>
      <Field label="History through date" value={end} onChange={setEnd} kind="date"/>
      <Button label="Load historical evidence" disabled={!start||!end||start>end} onPress={()=>{select({start,end});refresh(v=>v+1);}}/>
      <Notice read={read}/>
      {row&&<>
        <Text>Selected {String(read.data?.window_start||"Unknown")} to {String(read.data?.window_end||"Unknown")} · {asset.timezone}. Observed distance: {formatted(row.distance_km,"km")}.</Text>
        <Text>Coverage: {formatted(row.eligible_days)} eligible partial days. Missing observations do not mean no work.</Text>
        {Bars&&<Bars title="Observed daily activity" unit="km" points={daily.map(d=>({label:String(d.date),value:typeof d.distance_km==='number'?d.distance_km:null}))}/>}
        {([['soc','Reported SOC','%'],['temp_max','Reported temperature','°C'],['odometer_km','Reported odometer','km'],['speed','Measured speed','km/h']] as const).map(([key,label,unit])=><Section key={key} title={label}>
          <Text>Eligible signal instants: {formatted((fields[key] as Data|undefined)?.observed)} / {formatted((fields[key] as Data|undefined)?.total)}. Unknown and suspect readings remain separate.</Text>
          {Bars&&<Bars title={label} unit={unit} points={records(series[key]).map(p=>({label:String(p.time),value:typeof p.value==='number'?p.value:null}))}/>}
        </Section>)}
        <Section title="Evidence requiring review">{records(row.issues).length?records(row.issues).map(issue=><Text key={String(issue.id)}>{String(issue.message)}. {String(issue.basis||"Review conflicting source profile claims.")}</Text>):<Text>No detected quality issues in this selected evidence. This does not confirm physical vehicle safety.</Text>}</Section>
        <Export path={query('/mobile/finance/history',{asset_id:asset.id,...period,export:true})} label="Download vehicle history CSV report" filename="trickee-vehicle-history.csv"/>
      </>}
    </>}
  </Section>;
}
