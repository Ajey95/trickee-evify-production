import { SelectablePlot } from "@/components/charts/SelectablePlot";
import React from "react";
import { Tooltip, Radar, RadarChart, PolarGrid, PolarAngleAxis, PolarRadiusAxis } from "recharts";

interface DriverRadarChartProps {
  data: { subject: string; A: number; fullMark: number }[];
}

export const DriverRadarChart = ({ data }: DriverRadarChartProps) => {
  return (
    <SelectablePlot radial x="Driving metric" y="Score (0–100)" width="100%" height="100%">
      <RadarChart cx="50%" cy="50%" outerRadius="80%" data={data}>
        <Tooltip />
        <PolarGrid stroke="#30363d" />
        <PolarAngleAxis dataKey="subject" tick={{ fill: '#8b949e', fontSize: 10 }} />
        <PolarRadiusAxis angle={30} domain={[0, 100]} tick={false} axisLine={false} />
        <Radar
          name="Performance"
          dataKey="A"
          stroke="#00b4d8"
          fill="#00b4d8"
          fillOpacity={0.6}
        />
      </RadarChart>
    </SelectablePlot>
  );
};
