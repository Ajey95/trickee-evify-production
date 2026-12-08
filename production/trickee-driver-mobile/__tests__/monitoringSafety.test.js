import React from 'react';
import {Animated} from 'react-native';
import {act, create} from 'react-test-renderer';
import MonitoringScreen from '../src/screens/home/MonitoringScreen';
let mockLive, view, animation;
jest.mock('../src/context/LiveDataContext', () => ({
  useLiveData: () => mockLive,
}));
jest.mock('react-native-vector-icons/MaterialCommunityIcons', () => 'Icon');
jest.mock('../src/components/GlassCard', () => {
  const {View} = require('react-native');
  return ({children}) => <View>{children}</View>;
});
const text = node =>
  typeof node === 'string'
    ? node
    : Array.isArray(node)
    ? node.map(text).join(' ')
    : node?.children?.map(text).join(' ') || '';
beforeEach(() => {
  animation = jest
    .spyOn(Animated, 'loop')
    .mockReturnValue({start: jest.fn(), stop: jest.fn()});
  mockLive = {
    vehicle: {id: 'vehicle-a'},
    alerts: [],
    loading: false,
    refreshing: false,
    refresh: jest.fn(),
    ackAlert: jest.fn(),
    telemetry: {
      id: 'row-a',
      battery_voltage: null,
      current: null,
      recorded_at: '2026-12-08T09:00:00Z',
    },
    supervision: {
      vehicle_id: 'vehicle-a',
      mode: 'unavailable',
      source: null,
      can_authorize: false,
      range_lower_km: null,
      estimated_soc_pct: null,
      reason_codes: ['no_verified_prediction'],
    },
  };
});
afterEach(() => {
  if (view) {
    act(() => view.unmount());
  }
  view = null;
  animation.mockRestore();
});
const render = async () => {
  await act(async () => {
    view = create(<MonitoringScreen />);
  });
  return text(view.toJSON());
};

test('missing pack measurements do not produce zero power, live telemetry or a fully-operational claim', async () => {
  const rendered = await render();
  expect(rendered).not.toMatch(
    /0\.00 kW|System status fully operational|Discharging under load|\bLIVE\b/,
  );
  expect(rendered).toMatch(/unavailable/i);
  expect(rendered).toMatch(/2026/);
});
test('a real reported zero voltage/current remains zero without becoming a safety clearance', async () => {
  mockLive.telemetry = {...mockLive.telemetry, battery_voltage: 0, current: 0};
  const rendered = await render();
  expect(rendered).toMatch(/0\.00 kW/);
  expect(rendered).not.toMatch(/System status fully operational/);
});
test('known current fault remains visible while diagnostics preserve dated past measurements', async () => {
  mockLive.supervision = {
    ...mockLive.supervision,
    mode: 'fault',
    instruction:
      'Stop in a safe place and arrange a battery inspection before returning to service.',
  };
  const rendered = await render();
  expect(rendered).toMatch(/Stop in a safe place/);
  expect(rendered).not.toMatch(/System status fully operational/);
});
