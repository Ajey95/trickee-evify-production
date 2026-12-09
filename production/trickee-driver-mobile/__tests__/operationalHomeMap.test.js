import React from 'react';
import {act, create} from 'react-test-renderer';
import {TouchableOpacity} from 'react-native';
import HomeScreen from '../src/screens/home/HomeScreen';
import LiveMapScreen from '../src/screens/home/LiveMapScreen';

let mockLive, mockMapProps;
jest.mock('../src/context/LiveDataContext', () => ({
  useLiveData: () => mockLive,
}));
jest.mock('../src/context/AuthContext', () => ({
  useAuth: () => ({token: null}),
}));
jest.mock('../src/services/api', () => ({api: {recommendChargers: jest.fn()}}));
jest.mock('@react-navigation/native', () => ({
  useIsFocused: () => true,
  useNavigation: () => ({navigate: jest.fn()}),
}));
jest.mock('react-native-vector-icons/MaterialCommunityIcons', () => 'Icon');
jest.mock('../src/components/BackgroundLogo', () => () => null);
jest.mock('../src/components/DriverActionSheet', () => () => null);
jest.mock('../src/components/OpenStreetMap', () => props => {
  mockMapProps = props;
  return null;
});
jest.mock('../src/components/BatteryVisualizer', () => () => null);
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
  mockMapProps = null;
  mockLive = {
    me: {},
    driver: {id: 'driver-a'},
    vehicle: {id: 'vehicle-a', latest_dynamic_range_km: 120},
    telemetry: {id: 'sample-a', soc: null, recorded_at: '2026-12-08T09:00:00Z'},
    alerts: [],
    loading: false,
    refreshing: false,
    error: null,
    refresh: jest.fn(),
    ackAlert: jest.fn(),
    supervision: unavailable,
  };
});
afterEach(() => {
  if (view) {
    act(() => view.unmount());
  }
  view = null;
});
const text = node =>
  typeof node === 'string' || typeof node === 'number'
    ? String(node)
    : Array.isArray(node)
    ? node.map(text).join(' ')
    : node?.children
    ? node.children.map(text).join(' ')
    : '';
const render = async Screen => {
  await act(async () => {
    view = create(<Screen />);
  });
  return text(view.toJSON());
};

test.each([
  ['home', HomeScreen],
  ['map', LiveMapScreen],
])(
  '%s hides raw historical range and does not manufacture zero SOC or all-clear guidance',
  async (_name, Screen) => {
    const rendered = await render(Screen);
    expect(rendered).toMatch(/guidance unavailable/i);
    expect(rendered).not.toMatch(/120\.0|0\.0%|All Clear|Safe Route/);
  },
);

test('notification bell expands and shrinks without hiding the supervisor warning', async () => {
  mockLive.alerts = [{id: 'notice', alert_type: 'driver_risk', is_resolved: false, message: 'Reading needs review'}];
  await render(HomeScreen);
  const button = view.root.findAllByType(TouchableOpacity).find(n => n.props.accessibilityLabel === 'Notifications, 1 unresolved');
  expect(button.props.accessibilityState.expanded).toBe(false);
  expect(text(view.toJSON())).not.toContain('Reading needs review');
  act(() => button.props.onPress());
  expect(text(view.toJSON())).toContain('Reading needs review');
  expect(text(view.toJSON())).toMatch(/guidance unavailable/i);
  act(() => button.props.onPress());
  expect(text(view.toJSON())).not.toContain('Reading needs review');
});

test.each([
  ['home', HomeScreen],
  ['map', LiveMapScreen],
])(
  '%s preserves dated observed zero and labels GPS reserve as informational',
  async (_name, Screen) => {
    mockLive.telemetry.soc = 0;
    mockLive.supervision = {
      ...unavailable,
      mode: 'estimated',
      source: 'gps_vehicle_baseline',
      range_lower_km: 22,
      estimated_soc_pct: 0,
      confidence: 'heuristic_unvalidated',
    };
    const rendered = await render(Screen);
    expect(rendered).toMatch(/0\.0/);
    expect(rendered).toMatch(/2026/);
    expect(rendered).toMatch(/GPS baseline.*informational/i);
    expect(rendered).not.toMatch(/120\.0|All Clear|Safe Route/);
  },
);

test.each([
  ['home', HomeScreen],
  ['map', LiveMapScreen],
])(
  '%s withdraws range when a fault arrives without another telemetry sample',
  async (_name, Screen) => {
    mockLive.telemetry.soc = 50;
    mockLive.supervision = {
      ...unavailable,
      mode: 'verified',
      source: 'v4.1',
      can_authorize: true,
      range_lower_km: 22,
    };
    await render(Screen);
    mockLive = {
      ...mockLive,
      supervision: {
        ...unavailable,
        mode: 'fault',
        instruction:
          'Stop in a safe place and arrange a battery inspection before returning to service.',
      },
    };
    await act(async () => view.update(<Screen />));
    const rendered = text(view.toJSON());
    expect(rendered).toMatch(/Stop in a safe place/);
    expect(rendered).not.toMatch(/120\.0|22\.0|All Clear/);
  },
);

test('missing vehicle GPS does not place a car at the default map viewport', async () => {
  await render(LiveMapScreen);
  expect(mockMapProps.markers.some(marker => marker.icon === 'car')).toBe(
    false,
  );
});
test('real zero coordinates remain a reported car position rather than a missing-value fallback', async () => {
  mockLive.telemetry = {...mockLive.telemetry, lat: 0, lng: 0};
  await render(LiveMapScreen);
  expect(
    mockMapProps.markers.find(marker => marker.icon === 'car'),
  ).toMatchObject({latitude: 0, longitude: 0});
});
