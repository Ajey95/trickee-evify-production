import React from 'react';
import {Alert} from 'react-native';
import {act, create} from 'react-test-renderer';
import EarningsScreen from '../src/screens/detail/EarningsScreen';
import {
  loadEconomicsContext,
  loadEconomicsDay,
} from '../src/services/economicsCache';
import {
  readEconomicsQueue,
  submitEconomics,
} from '../src/services/economicsQueue';

let mockAuth;
jest.mock('../src/context/AuthContext', () => ({useAuth: () => mockAuth}));
jest.mock('../src/components/DetailHeader', () => () => null);
jest.mock('../src/components/TripEarningsSheet', () => () => null);
jest.mock('@react-navigation/native', () => ({useFocusEffect: () => {}}));
jest.mock('@react-native-community/netinfo', () => ({
  addEventListener: () => () => {},
}));
jest.mock('../src/services/economicsCache', () => ({
  loadEconomicsContext: jest.fn(),
  loadEconomicsDay: jest.fn(),
}));
jest.mock('../src/services/economicsQueue', () => ({
  economicsActionId: () => 'new-action',
  readEconomicsQueue: jest.fn(),
  submitEconomics: jest.fn(),
}));
jest.mock('../src/services/api', () => ({ApiError: class extends Error {}}));

const day = '2026-12-07';
const restore = () => Promise.resolve();
const login = id => ({
  user: {id, driver_id: `driver-${id}`},
  token: `token-${id}`,
  restore,
});
const asset = id => ({
  id,
  label: id,
  partner_name: 'Fleet',
  partner_id: 'fleet',
  timezone: 'Asia/Kolkata',
  can_write: true,
  rates: [],
});

function result(id, driver, start, end, station) {
  const receipt = {
    asset_id: id,
    owner_key: `driver-${driver}`,
    local_date: end,
    currency: 'INR',
    session_id: `${id}-${end}-${driver}`,
    revision: 0,
    status: 'estimated',
    amount: 22,
    estimated_amount: 22,
    energy_kwh: 4,
    energy_source: 'driver_reported',
    unit_price_per_kwh: 5.5,
    session_fee: 0,
    charging_efficiency: 1,
    source: 'reviewed_tariff',
    can_edit: true,
    location: {area: 'Kochi', station_name: station},
  };
  return {
    cached: false,
    data: {
      asset_id: id,
      partner_id: 'fleet',
      start_date: start,
      end_date: end,
      timezone: 'Asia/Kolkata',
      totals: [{currency: 'INR'}],
      trips: [],
      chart_daily: [],
      daily: [],
      charging_sessions: [receipt],
      note: '',
    },
  };
}

function labeled(view, label) {
  return view.root.findByProps({label});
}

function deferred() {
  let resolve;
  const promise = new Promise(done => {
    resolve = done;
  });
  return {promise, resolve};
}

beforeEach(() => {
  jest.clearAllMocks();
  mockAuth = login('alice');
  readEconomicsQueue.mockResolvedValue([]);
  submitEconomics.mockResolvedValue({});
  loadEconomicsContext.mockResolvedValue({
    data: {assets: [asset('car-a'), asset('car-b')]},
    cached: false,
  });
});

test('a late old account, vehicle or date response stays outside the active charging view', async () => {
  const wait = deferred();
  loadEconomicsDay.mockImplementation((user, _token, car, start, end) =>
    user === 'alice' && car === 'car-a'
      ? wait.promise.then(() =>
          result(car, user, start, end, 'Old overlooked station'),
        )
      : Promise.resolve(
          result(car, user, start, end, `${user} ${car} station`),
        ),
  );
  let view;
  await act(async () => {
    view = create(<EarningsScreen />);
  });
  await act(async () => {
    labeled(view, 'Finance vehicle').props.onChange('car-b');
  });
  await act(async () => {
    labeled(view, 'Work day (YYYY-MM-DD)').props.onChange(day);
  });
  await act(async () => {
    labeled(view, 'Load work day').props.onPress();
  });
  expect(
    view.root.findByProps({label: 'Charge 1 · alice car-b station · Kochi'}),
  ).toBeTruthy();
  mockAuth = login('bob');
  await act(async () => {
    view.update(<EarningsScreen />);
  });
  await act(async () => {
    wait.resolve();
  });
  expect(
    view.root.findByProps({label: 'Charge 1 · bob car-b station · Kochi'}),
  ).toBeTruthy();
  expect(
    view.root.findAllByProps({
      label: 'Charge 1 · Old overlooked station · Kochi',
    }),
  ).toEqual([]);
  await act(async () => {
    view.unmount();
  });
});

test('the expense form sends the selected completed charging session with the payment', async () => {
  loadEconomicsDay.mockImplementation((user, _token, car, start, end) =>
    Promise.resolve(result(car, user, start, end, 'Receipt station')),
  );
  const alert = jest.spyOn(Alert, 'alert').mockImplementation(() => {});
  let view;
  try {
    await act(async () => {
      view = create(<EarningsScreen />);
    });
    await act(async () => {
      labeled(view, 'Add expense').props.onChange('charging');
    });
    const selectCharge = labeled(view, 'Link to a completed charge (optional)');
    const charge = selectCharge.props.options[1];
    expect(charge.label).toBe('Charge 1 · Receipt station · Kochi');
    await act(async () => {
      selectCharge.props.onChange(charge.value);
    });
    await act(async () => {
      labeled(view, 'Expense amount').props.onChange('25');
    });
    await act(async () => {
      labeled(view, 'Save expense').props.onPress();
    });
    expect(submitEconomics).toHaveBeenCalledWith(
      'alice',
      'token-alice',
      expect.objectContaining({
        kind: 'expense',
        body: expect.objectContaining({
          asset_id: 'car-a',
          category: 'charging',
          amount: '25',
          charging_session_id: charge.value,
        }),
      }),
    );
  } finally {
    if (view)
      await act(async () => {
        view.unmount();
      });
    alert.mockRestore();
  }
});
