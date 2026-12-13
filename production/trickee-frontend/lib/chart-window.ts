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

const minute = 60_000;
const hour = 60 * minute;
const day = 24 * hour;
export const intervals = { "5 days": 5 * day, "1 day": day, "1 hour": hour, "1 minute": minute };
export type Interval = keyof typeof intervals;

export function intervalForSpan(span: number): Interval {
  if (span >= 14 * day) return "5 days";
  if (span >= 2 * day) return "1 day";
  if (span >= hour) return "1 hour";
  return "1 minute";
}

// Group on the partner's calendar. Five-day blocks start on the first visible date.
export function chartInterval(time: number, first: number, size: Interval, zone: string) {
  const format = new Intl.DateTimeFormat("en-GB", {
    timeZone: zone, year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit", hourCycle: "h23",
  });
  function calendar(t: number) {
    const parts = Object.fromEntries(format.formatToParts(t).map(p => [p.type, Number(p.value)]));
    return Date.UTC(parts.year, parts.month - 1, parts.day, parts.hour, parts.minute);
  }
  const width = intervals[size];
  const anchor = Math.floor(calendar(first) / day) * day;
  const start = anchor + Math.floor((calendar(time) - anchor) / width) * width;
  const end = start + width;
  const label = new Intl.DateTimeFormat("en-GB", {
    timeZone: "UTC", month: "short", day: "numeric", year: "numeric",
    ...(width < day ? { hour: "2-digit", minute: "2-digit", hourCycle: "h23" as const } : {}),
  });
  return {
    label: label.formatRange(start, end - minute),
    contains(t: number) {
      const local = calendar(t);
      return start <= local && local < end;
    },
  };
}
