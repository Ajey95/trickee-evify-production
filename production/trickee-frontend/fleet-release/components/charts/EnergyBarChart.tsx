import { SelectablePlot } from "@/components/charts/SelectablePlot";
import React from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,  Cell } from "recharts";

interface EnergyBarChartProps {
  data: { route_id: string; route_name?:string; ev_kwh_used?: number | null; rank: number }[];
}

export const EnergyBarChart = ({ data }: EnergyBarChartProps) => {
  const observed = data.filter(row => typeof row.ev_kwh_used === 'number' && Number.isFinite(row.ev_kwh_used)).map(row=>({...row,label:row.route_name||`Route ${row.rank}`}));
  if (!observed.length) return <p className="p-4 text-sm text-text-dim">Route energy estimates are unavailable.</p>;
  return (
    <SelectablePlot x="Energy (kWh)" y="Route" width="100%" height="100%">
      <BarChart data={observed} layout="vertical" margin={{ left: 20, right: 30, top: 20, bottom: 20 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#30363d" horizontal={false} />
        <XAxis type="number" unit=" kWh" stroke="#8b949e" fontSize={11}/>
        <YAxis dataKey="label" width={95} type="category" stroke="#8b949e" fontSize={12} tickLine={false} axisLine={false} />
        <Tooltip 
          cursor={{ fill: '#30363d', opacity: 0.4 }}
          contentStyle={{ backgroundColor: "#161b22", border: "1px solid #30363d", borderRadius: "8px", fontSize: "12px" }}
        />
        <Bar dataKey="ev_kwh_used" name="Estimated energy (kWh)" isAnimationActive={false} radius={[0, 4, 4, 0]} barSize={24}>
          {observed.map((entry, index) => (
            <Cell key={`cell-${index}`} fill={entry.rank === 1 ? "#00b4d8" : "#30363d"} />
          ))}
        </Bar>
      </BarChart>
    </SelectablePlot>
  );
};
