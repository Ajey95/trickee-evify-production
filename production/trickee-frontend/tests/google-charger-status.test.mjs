import test from 'node:test';
import assert from 'node:assert/strict';
import {stationStatus, freshStatus} from '../fleet-release/lib/google-charger-status.ts';

const now = Date.parse('2026-12-22T10:00:00Z');
const recent = new Date(now - 60_000);
const stale = new Date(now - 16 * 60_000);
const connector = (availableCount, outOfServiceCount, availabilityLastUpdateTime = recent) =>
  ({count: 2, availableCount, outOfServiceCount, availabilityLastUpdateTime});

test('Google charger statuses preserve zero, missing counts and per-connector freshness', () => {
  assert.equal(stationStatus(undefined, [connector(1, 0)], now), 'Connectors available');
  assert.equal(stationStatus(undefined, [connector(0, 1)], now), 'No free connectors');
  assert.equal(stationStatus(undefined, [connector(0, 2)], now), 'All connectors out of service');
  assert.equal(stationStatus(undefined, [connector(0, 1), connector(undefined, 0)], now), 'Availability unknown');
  assert.equal(stationStatus(undefined, [connector(1, 0, stale)], now), 'Availability unknown');
  assert.equal(stationStatus(undefined, [{count: 2, availableCount: 2}], now), 'Availability unknown');
  assert.equal(stationStatus('CLOSED_TEMPORARILY', [connector(1, 0)], now), 'Site closed');
  assert.equal(freshStatus(connector(1, 0, new Date(now + 1000)), now), false);
});
