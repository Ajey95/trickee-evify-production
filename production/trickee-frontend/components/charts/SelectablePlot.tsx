"use client";

import React, { useState } from "react";
import { ResponsiveContainer, Scatter, ScatterChart, Line, Area, Bar } from "recharts";

type Entry = { name?: string; dataKey?: string; value?: unknown; unit?: string };
type Click = { activeLabel?: string | number; activePayload?: Entry[] };
type Chart = React.ReactElement<{ onClick?: (point: Click | null) => void; children?: React.ReactNode; data?: unknown[] }>;

function display(value: unknown) {
  if (typeof value === "number") return value.toLocaleString("en-IN", { maximumFractionDigits: 3 });
  return typeof value === "string" ? value : "Unavailable";
}

// Keep the selection local and expose only the plotted series, never the raw record.
export function SelectablePlot({ children, height, width, x, y, radial }: { x: string; y: string; radial?: boolean; children: Chart; height: number | "100%"; width: "100%" }) {
  const [picked, setPicked] = useState<{ label: string; values: string[]; source: unknown } | null>(null);
  const source = children.props.data ?? children.props.children;
  const current = picked?.source === source ? picked : null;
  function select(point: Click | null) {
    const entries = point?.activePayload;
    if (!point || !entries?.length) return;
    setPicked({
      source,
      label: point.activeLabel == null ? "Selected point" : String(point.activeLabel),
      values: entries.map(item => [item.name || item.dataKey, display(item.value), item.unit].filter(Boolean).join(" ")),
    });
  }
  // Scatter points carry their tooltip on the item instead of the chart axis.
  const plot = children.type === ScatterChart
    ? React.cloneElement(children, {}, React.Children.map(children.props.children, child => {
        if (!React.isValidElement<{ onClick?: (item: { tooltipPayload?: Entry[] }) => void }>(child) || child.type !== Scatter) return child;
        return React.cloneElement(child, {
          onClick: item => select({ activePayload: item.tooltipPayload }),
        });
      }))
    : React.cloneElement(children, { onClick: select }, React.Children.map(children.props.children, child => {
        type Series = {
          dataKey: string; name?: string; activeDot?: unknown; dot?: unknown;
          onClick?: (item: {payload: Record<string, unknown>}, index: number, event: React.MouseEvent) => void;
        };
        if (!React.isValidElement<Series>(child)) return child;
        const { dataKey, name } = child.props;
        function pick(row: Record<string, unknown>, event: React.MouseEvent) {
          event.stopPropagation();
          const label = row.time ?? row.label ?? row.subject ?? row.date ?? row.hour ?? row.name ?? row.band ?? row.index ?? row.route_id;
          select({ activeLabel: label == null ? undefined : String(label), activePayload: [{name, dataKey, value: row[dataKey]}] });
        }
        if (child.type === Bar) return React.cloneElement(child, {
          onClick: (item, _, event) => pick(item.payload, event),
        });
        if (child.type !== Line && child.type !== Area) return child;
        return React.cloneElement(child, {
          dot: child.props.dot === false ? false : (props: unknown) => {
            const {cx, cy, payload, stroke, index} = props as {cx: number; cy: number; payload: Record<string, unknown>; stroke: string; index: number};
            if (!payload || cy == null || cx == null) return <g key={index} />;
            return <circle key={index} cx={cx} cy={cy} r={3} fill={stroke} stroke="transparent" strokeWidth={8}
              onClick={event => pick(payload, event)} />;
          },
          activeDot: (props: unknown) => {
            const {cx, cy, payload, fill} = props as {cx: number; cy: number; payload: Record<string, unknown>; fill: string};
            if (!payload || cy == null) return <g />;
            return <circle cx={cx} cy={cy} r={5} fill={fill} onClick={event => pick(payload, event)} />;
          },
        });
      }));
  return <div className="flex min-h-0 w-full flex-col" style={{ height }}>
    <div className="flex flex-wrap gap-x-4 text-xs text-text-dim">
      <span>{radial ? "Spokes" : "X"} · {x}</span>
      <span>{radial ? "Radius" : "Y"} · {y}</span>
    </div>
    <div className="min-h-0 flex-1 cursor-pointer">
      <ResponsiveContainer width={width} height="100%">
        {plot}
      </ResponsiveContainer>
    </div>
    {current && <div role="status" className="flex max-h-20 items-center justify-between gap-2 overflow-auto border-t border-bg-border py-2 text-xs">
      <span><strong>{current.label}</strong> · {current.values.join(" · ")}</span>
      <button type="button" className="text-accent-teal" onClick={() => setPicked(null)}>Clear</button>
    </div>}
  </div>;
}
