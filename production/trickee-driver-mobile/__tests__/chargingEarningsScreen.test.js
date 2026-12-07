import React from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import {Alert} from 'react-native';
import {act, create} from 'react-test-renderer';
import EarningsScreen from '../src/screens/detail/EarningsScreen';
import {
  loadEconomicsContext,
  loadEconomicsDay,
} from '../src/services/economicsCache';
import {readEconomicsQueue} from '../src/services/economicsQueue';
import {api} from '../src/services/api';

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
const mockStorage = new Map();
jest.mock('@react-native-async-storage/async-storage', () => ({
  getItem: jest.fn(async key => mockStorage.get(key) ?? null),
  setItem: jest.fn(async (key, value) => {
    mockStorage.set(key, value);
  }),
}));
jest.mock('../src/services/api', () => ({
  ApiError: class extends Error {},
  api: {saveEconomicsCharging: jest.fn(), saveEconomicsExpense: jest.fn()},
}));

const day = '2026-12-07';
const restore = () => Promise.resolve();
const isCurrentSession = key => key === mockAuth.sessionKey;
const login = id => ({
  user: {id, driver_id: `driver-${id}`},
  token: `token-${id}`,
  sessionKey: {},
  isCurrentSession,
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
    can_estimate: true,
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
  mockStorage.clear();
  mockAuth = login('alice');
  api.saveEconomicsExpense.mockResolvedValue({
    id: 'expense-receipt',
    revision: 1,
  });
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
      labeled(view, 'Linked payment correction reason').props.onChange(
        'Meter receipt',
      );
    });
    await act(async () => {
      labeled(view, 'Save expense').props.onPress();
    });
    expect(api.saveEconomicsExpense).toHaveBeenCalledWith(
      'token-alice',
      expect.objectContaining({
        asset_id: 'car-a',
        category: 'charging',
        amount: '25',
        charging_session_id: charge.value,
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

test.each([
  {kind: 'charging correction', switchScope: 'vehicle'},
  {kind: 'linked expense', switchScope: 'day'},
])(
  '$kind is dropped if the $switchScope changes during the durable queue read',
  async ({kind, switchScope}) => {
    loadEconomicsDay.mockImplementation((user, _token, car, start, end) =>
      Promise.resolve(result(car, user, start, end, 'Receipt station')),
    );
    const readStarted = deferred();
    const release = deferred();
    let view;
    try {
      await act(async () => {
        view = create(<EarningsScreen />);
      });
      if (kind === 'charging correction') {
        await act(async () => {
          labeled(view, 'Enter paid amount').props.onPress();
        });
        await act(async () => {
          labeled(view, 'Paid amount (INR)').props.onChange('25');
        });
        await act(async () => {
          labeled(view, 'Correction reason').props.onChange('Meter receipt');
        });
      } else {
        await act(async () => {
          labeled(view, 'Add expense').props.onChange('charging');
        });
        const select = labeled(view, 'Link to a completed charge (optional)');
        await act(async () => {
          select.props.onChange(select.props.options[1].value);
        });
        await act(async () => {
          labeled(view, 'Expense amount').props.onChange('25');
          labeled(view, 'Linked payment correction reason').props.onChange(
            'Meter receipt',
          );
        });
      }
      // The form first reads waiting entries. Hold the following read inside the real append.
      AsyncStorage.getItem
        .mockResolvedValueOnce(null)
        .mockImplementationOnce(() => {
          readStarted.resolve();
          return release.promise;
        });
      await act(async () => {
        labeled(
          view,
          kind === 'charging correction' ? 'Save payment' : 'Save expense',
        ).props.onPress();
        await readStarted.promise;
      });

      if (switchScope === 'vehicle') {
        await act(async () => {
          labeled(view, 'Finance vehicle').props.onChange('car-b');
        });
      } else {
        await act(async () => {
          labeled(view, 'Work day (YYYY-MM-DD)').props.onChange('2025-12-01');
        });
        await act(async () => {
          labeled(view, 'Load work day').props.onPress();
        });
      }

      await act(async () => {
        release.resolve(null);
        await readEconomicsQueue('alice');
      });
      expect(api.saveEconomicsCharging).not.toHaveBeenCalled();
      expect(api.saveEconomicsExpense).not.toHaveBeenCalled();
      expect(await readEconomicsQueue('alice')).toEqual([]);
    } finally {
      release.resolve(null);
      if (view)
        await act(async () => {
          view.unmount();
        });
    }
  },
);

test.each(['estimated', 'unavailable'])(
  'corrected %s receipts still show the original currency and amount',
  async status => {
    const {ChargingReceipt} = require('../src/components/ChargingReceipt');
    const {Text} = require('react-native');
    const {earningMoney} = require('../src/components/EarningsControls');
    const [receipt] = result('car-a', 'alice', day, day, 'Depot').data
      .charging_sessions;
    let view;
    await act(async () => {
      view = create(
        <ChargingReceipt
          receipt={{
            ...receipt,
            currency: 'USD',
            estimated_currency: 'INR',
            status,
            estimated_amount: 24,
            amount: status === 'estimated' ? 3 : null,
          }}
          label="Depot"
          userId="alice"
          token="test"
          pending={false}
          isCurrent={() => true}
          onChanged={() => {}}
        />,
      );
    });
    const lines = view.root
      .findAllByType(Text)
      .map(node => [].concat(node.props.children).join(''));
    expect(lines).toContain('Original estimate ' + earningMoney(24, 'INR'));
    await act(async () => view.unmount());
  },
);
