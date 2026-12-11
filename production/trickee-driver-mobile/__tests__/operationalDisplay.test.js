jest.mock('@react-navigation/native', () => ({useIsFocused: () => true}));
import React from 'react';
import {act, create} from 'react-test-renderer';
import RouteIntelScreen from '../src/screens/detail/RouteIntelScreen';

let mockLive;
jest.mock('../src/context/LiveDataContext', () => ({
  useLiveData: () => mockLive,
}));
jest.mock('../src/context/AuthContext', () => ({
  useAuth: () => ({token: null}),
}));
jest.mock('../src/services/api', () => ({api: {recommendChargers: jest.fn()}}));
jest.mock('react-native-vector-icons/MaterialCommunityIcons', () => 'Icon');
jest.mock('../src/components/DetailHeader', () => () => null);
jest.mock('../src/components/GlassCard', () => {
  const {View} = require('react-native');
  return ({children}) => <View>{children}</View>;
});
const unavailable = {
  vehicle_id: 'vehicle-a',
  mode: 'unavailable',
  source: null,
  can_authorize: false,
  range_lower_km: null,
  estimated_soc_pct: null,
  reason_codes: ['awaiting_current_supervision'],
};
let view;
beforeEach(() => {
  mockLive = {
    driver: {id: 'driver-a'},
    vehicle: {id: 'vehicle-a', latest_dynamic_range_km: 120},
    telemetry: {id: 'sample-a', soc: null, recorded_at: '2026-12-08T09:00:00Z'},
    supervision: unavailable,
  };
});
afterEach(() => {
  if (view) {
    act(() => view.unmount());
  }
  view = null;
});
const render = async () => {
  await act(async () => {
    view = create(<RouteIntelScreen />);
  });
  return JSON.stringify(view.toJSON());
};

test('missing SOC and unavailable supervision never become zero range or a healthy driving banner', async () => {
  const rendered = await render();
  expect(rendered).toMatch(/unavailable/i);
  expect(rendered).not.toMatch(/Range is healthy|120\.0|0\.0 km|0\.0%/);
});

test('a real observed zero remains zero while supervision stays unavailable', async () => {
  mockLive.telemetry.soc = 0;
  const rendered = await render();
  expect(rendered).toContain('0.0');
  expect(rendered).not.toMatch(/Range is healthy|120\.0/);
});

test('GPS baseline range is labelled informational and never healthy or driving permission', async () => {
  mockLive.telemetry.soc = 40;
  mockLive.supervision = {
    ...unavailable,
    mode: 'estimated',
    source: 'gps_vehicle_baseline',
    range_lower_km: 22,
    estimated_soc_pct: 40,
    confidence: 'heuristic_unvalidated',
  };
  const rendered = await render();
  expect(rendered).toMatch(/GPS|gps/);
  expect(rendered).toMatch(/informational/i);
  expect(rendered).not.toMatch(/Range is healthy|120\.0/);
});

test('known fault suppresses range and keeps the stop-and-inspection instruction', async () => {
  mockLive.telemetry.soc = 40;
  mockLive.supervision = {
    ...unavailable,
    mode: 'fault',
    instruction:
      'Stop in a safe place and arrange a battery inspection before returning to service.',
  };
  const rendered = await render();
  expect(rendered).toContain('Stop in a safe place');
  expect(rendered).not.toMatch(/Range is healthy|120\.0/);
});
