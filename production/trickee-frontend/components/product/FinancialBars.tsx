"use client";
import React from "react";
import {Bar,BarChart,CartesianGrid,ResponsiveContainer,Tooltip,XAxis,YAxis} from "recharts";
import type {BarsProps} from "@/product/ui";
export function FinancialBars({title,unit,points}:BarsProps){
  const [index,pick]=React.useState<number|null>(null);
  const details=React.useRef<HTMLDetailsElement>(null);
  return <section className="space-y-3 rounded-xl border border-bg-border p-4"><h3 className="font-medium">{title} · {unit}</h3><p className="text-xs text-text-dim">X · Date　 Y · {title} ({unit})</p>{points.some(p=>p.value!==null)?<ResponsiveContainer width="100%" height={220}><BarChart onClick={point=>{
    if(point?.activeTooltipIndex!=null&&point.activeTooltipIndex>=0){pick(point.activeTooltipIndex);if(details.current)details.current.open=true;}
  }} data={points} accessibilityLayer><CartesianGrid stroke="#23303a" vertical={false}/><XAxis dataKey="label" minTickGap={35} tick={{fill:'#94a3b8',fontSize:10}}/><YAxis tick={{fill:'#94a3b8'}}/><Tooltip contentStyle={{background:'#101820',borderColor:'#23303a'}}/><Bar dataKey="value" name={unit} fill="#56d4b1" isAnimationActive={false}/></BarChart></ResponsiveContainer>:<p className="text-sm text-text-dim">No eligible values. Review required inputs.</p>}<details ref={details}><summary className="cursor-pointer text-sm">View values</summary>{index!=null&&<button type="button" onClick={()=>pick(null)}>Show all values</button>}<table className="mt-2 w-full text-left text-sm"><thead><tr><th scope="col">Date</th><th scope="col">{unit}</th></tr></thead><tbody>{points.filter((_,i)=>index==null||i===index).map((p,i)=><tr key={i}><th scope="row" className="py-1 font-normal">{p.label}</th><td>{p.value===null?'Unavailable':p.value.toLocaleString(undefined,{maximumFractionDigits:2})}</td></tr>)}</tbody></table></details></section>;
}
