import type {TileStatus} from '@/lib/map-tiles';

export function MapTileNotice({
  status, children, onRetry,
}: {
  status: TileStatus;
  children: React.ReactNode;
  onRetry?: () => void;
}) {
  if (status === 'loading' || status === 'ready') return null;
  const detail = status === 'slow' ? 'Street tiles are taking longer than usual.'
    : status === 'partial' ? 'Some street tiles could not load.'
    : 'The street map is unavailable.';

  return <div role="status" className="flex flex-wrap items-center gap-x-2 gap-y-1 rounded-lg border border-bg-border bg-bg-card p-2 text-xs text-text-primary">
    <span>{detail} {children}</span>
    {onRetry && <button type="button" onClick={onRetry} className="rounded border border-bg-border px-2 py-1 underline">Retry street tiles</button>}
  </div>;
}
