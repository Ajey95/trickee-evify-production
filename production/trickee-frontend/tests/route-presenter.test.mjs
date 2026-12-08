import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import ts from 'typescript';
import { clsx } from 'clsx';
import { twMerge } from 'tailwind-merge';

const exports = {};
const source = ts.transpileModule(readFileSync(new URL('../components/routes/RouteCompareCards.tsx', import.meta.url), 'utf8'), {
  compilerOptions: { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.React, esModuleInterop: true },
}).outputText;
const modules = {
  react: React, clsx: { clsx }, 'tailwind-merge': { twMerge },
  '@/components/ui/Card': { Card: ({ children }) => React.createElement('article', null, children) },
  '@/components/ui/Badge': { Badge: ({ children }) => React.createElement('span', null, children) },
  'lucide-react': { Map: () => null, TriangleAlert: () => null },
};
new Function('exports', 'require', source)(exports, name => modules[name]);
const text = routes => renderToStaticMarkup(React.createElement(exports.RouteCompareCards, { routes })).replace(/<[^>]*>/g, ' ');

test('canonical guarded road evidence renders missing energy and end-SOC as unavailable', () => {
  const rendered = text([{
    rank: 1, route_id: 'A', route_name: 'Verified road route', distance_km: 10,
    personalized_eta_min: 12, is_feasible: true, source: 'google_directions',
  }]);
  assert.match(rendered, /Verified road route/);
  assert.match(rendered, /unavailable|--/i);
  assert.doesNotMatch(rendered, /0\.00 kWh|0\.0%/);
});

test('unknown route feasibility cannot render a recommended or charge-first decision', () => {
  const rendered = text([{
    rank: 1, route_id: 'unknown', route_name: 'Information only', distance_km: 10,
    personalized_eta_min: 12, ev_kwh_used: 1, soc_end_pct: 40, composite_score: 1,
    stop_and_go_index: 0.1, is_feasible: null,
  }]);
  assert.doesNotMatch(rendered, /Recommended|Charge First/);
  assert.match(rendered, /informational|unavailable|review/i);
});
