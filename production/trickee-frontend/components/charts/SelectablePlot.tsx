"use client";

import React, { useState } from "react";
import { ResponsiveContainer, Scatter, ScatterChart } from "recharts";

type Entry = { name?: string; dataKey?: string; value?: unknown; unit?: string };
type Click = { activeLabel?: string | number; activePayload?: Entry[] };
type Chart = React.ReactElement<{ onClick?: (point: Click | null) => void; children?: React.ReactNode; data?: unknown[] }>;

function display(value: unknown) {
  if (typeof value === "number") return value.toLocaleString("en-IN", { maximumFractionDigits: 3 });
  return typeof value === "string" ? value : "Unavailable";
}

// Keep the selection local and expose only the plotted series, never the raw record.
export function SelectablePlot({ children, height, width }: { children: Chart; height: number | "100%"; width: "100%" }) {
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
    : React.cloneElement(children, { onClick: select });
  return <div className="flex min-h-0 w-full flex-col" style={{ height }}>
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
