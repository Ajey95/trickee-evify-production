import assert from 'node:assert/strict';
import test from 'node:test';
import {supervisorModuleLoader} from './supervisor-module-loader.mjs';
const load = () => supervisorModuleLoader()(new URL('../product/journey.ts', import.meta.url));

test('a native capture keeps its original identity, time and uncertainty across retries', () => {
  const {roadPosition} = load();
  const point = {lat: 21, lng: 72, timestamp: 1796787000000, accuracy_m: 8};
  const first = roadPosition(point, 'vehicle-a', 'driver-a');
  assert.equal(JSON.stringify(first), JSON.stringify(roadPosition(point, 'vehicle-a', 'driver-a')));
  assert.equal(first.captured_at, new Date(point.timestamp).toISOString());
  assert.equal(first.fix_sequence, point.timestamp);
  assert.equal(roadPosition({...point, timestamp: undefined}, 'v', 'd'), null);
  assert.equal(roadPosition({...point, lat: NaN}, 'v', 'd'), null);
  assert.equal(roadPosition({...point, accuracy_m: undefined}, 'v', 'd').accuracy_m, null);
});

test('only fresh prepared engineering road evidence can supply a distance hint', () => {
  const {journeyDistance} = load();
  const now = Date.now();
  const status = {state: 'ready', distance_evidence: {kind: 'engineering_road_distance', source: 'osm_geofabrik_valhalla', remaining_road_m: 3700, expires_at: new Date(now + 1000).toISOString()}};
  assert.equal(journeyDistance(status, now), 3.7);
  assert.equal(journeyDistance(status, now + 1000), null);
  assert.equal(journeyDistance({...status, state: 'pending'}, now), null);
  assert.equal(journeyDistance({...status, distance_evidence: null}, now), null);
  assert.equal(journeyDistance(null), null);
});
