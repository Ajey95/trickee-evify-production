import {activeFleetWorkspace} from '@/fleet-release/lib/fleet-workspace-session';
import React from 'react';
import type {SupervisorStatus} from '@/fleet-release/lib/supervisor-state';
import {FAULT_INSTRUCTION} from '@/fleet-release/lib/supervisor-state';

export function SupervisorPanel({status}: {status: SupervisorStatus | null}) {
  if (activeFleetWorkspace()) return <section className="rounded-xl border border-bg-border bg-bg-card p-4"><p className="font-semibold">Finance dataset simulation</p><p className="text-xs text-text-dim">Battery, range and route examples use the dated seed ledger. No live supervision, dispatch approval or driving permission.</p></section>;
  const mode = status?.mode || 'unavailable';
  const estimated = mode === 'estimated' || mode === 'verified';
  return <section className="rounded-xl border border-bg-border bg-bg-card p-4" aria-live="polite">
    <p className="text-sm font-semibold">{mode === 'fault' ? 'Vehicle fault · inspection required'
      : mode === 'verified' ? 'Model policy eligible · reserve estimate'
      : mode === 'estimated' ? 'GPS baseline estimate · informational only' : 'Vehicle guidance unavailable'}</p>
    {mode === 'fault' && <p role="alert" className="mt-2 text-sm text-accent-red">{status?.instruction || FAULT_INSTRUCTION}</p>}
    {estimated && <div className="mt-2 flex flex-wrap gap-4 text-sm">
      <span>Planning reserve estimate: {status?.range_lower_km == null ? 'Unavailable' : `${status.range_lower_km.toFixed(1)} km`}</span>
      <span>{mode === 'verified' ? 'Estimated future SOC' : 'Estimated SOC (GPS baseline)'}: {status?.estimated_soc_pct == null ? 'Unavailable' : `${status.estimated_soc_pct.toFixed(1)}%`}</span>
    </div>}
    <p className="mt-2 text-xs text-text-dim">{mode === 'estimated' ? 'GPS/vehicle baseline accuracy is unvalidated. '
      : mode === 'verified' ? 'Engineering reserve; not a calibrated probability. ' : ''}This status does not approve a route or grant driving permission.</p>
    {status?.input_end_at && estimated && <p className="mt-1 text-xs text-text-dim">Input through {new Date(status.input_end_at).toLocaleString()}; expires {status.expires_at ? new Date(status.expires_at).toLocaleString() : 'unavailable'}.</p>}
    {status?.reason_codes.length ? <p className="mt-1 text-xs text-text-dim">{status.reason_codes.join(', ').replaceAll('_', ' ')}</p> : null}
  </section>;
}
