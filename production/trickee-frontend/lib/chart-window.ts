export type ChartWindow = { start: number; end: number } | null;

export function chartBounds(length: number, window: ChartWindow) {
  const last = Math.max(0, length - 1);
  const start = Math.max(0, Math.min(last, window?.start ?? 0));
  const end = Math.max(start, Math.min(last, window?.end ?? last));
  return { start, end, count: length ? end - start + 1 : 0 };
}

export function zoomChart(length: number, window: ChartWindow, direction: "in" | "out", minimum = 1): ChartWindow {
  if (length <= minimum) return null;
  const current = chartBounds(length, window);
  const count = direction === "in" ? Math.max(minimum, Math.ceil(current.count / 2)) : Math.min(length, current.count * 2);
  if (count >= length) return null;
  const start = Math.max(0, Math.min(length - count, Math.floor((current.start + current.end + 1 - count) / 2)));
  return { start, end: start + count - 1 };
}
