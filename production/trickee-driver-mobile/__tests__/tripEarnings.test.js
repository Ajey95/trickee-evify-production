const React = require('react');
const renderer = require('react-test-renderer');
const {act} = renderer;
jest.setTimeout(30000);
const {Alert} = require('react-native');
const AsyncStorage = require('@react-native-async-storage/async-storage');
const {
  readEconomicsQueue,
  flushEconomics,
} = require('../src/services/economicsQueue');
const mockAuth = {
  user: {id: 'driver-a', driver_id: 'profile-a'},
  token: 'token-a',
  sessionKey: {},
  isCurrentSession: key => key === mockAuth.sessionKey,
};
const mockContext = jest.fn();
const mockTrip = jest.fn();
const mockStatement = jest.fn();
const mockStorage = new Map();
jest.mock('../src/context/AuthContext', () => ({useAuth: () => mockAuth}));
jest.mock('../src/services/api', () => ({
  api: {
    economicsTrip: (...args) => mockTrip(...args),
    saveEconomicsStatement: (...args) => mockStatement(...args),
    tripEarningsCollection: jest.fn(),
  },
  ApiError: class extends Error {},
}));
jest.mock('../src/services/economicsCache', () => ({
  loadEconomicsContext: (...args) => mockContext(...args),
}));
jest.mock('@react-native-async-storage/async-storage', () => ({
  getItem: jest.fn(async key => mockStorage.get(key) ?? null),
  setItem: jest.fn(async (key, value) => {
    mockStorage.set(key, value);
  }),
}));
jest.mock('../src/components/EarningsControls', () => ({
  EarningsField: props => require('react').createElement('Field', props),
  EarningsChoice: props => require('react').createElement('Choice', props),
  EarningsButton: props => require('react').createElement('Button', props),
  earningsStyles: {},
  earningMoney: v => String(v),
  earningsDay: () => '2026-12-04',
}));
const Sheet = require('../src/components/TripEarningsSheet').default;
const {ApiError} = require('../src/services/api');
const card = {
  id: 'rate-a',
  partner_id: 'company-a',
  name: 'Synthetic tariff',
  region: 'QA city',
  work_type: 'ride',
  vehicle_type: 'two_wheeler',
  currency: 'INR',
  valid_from: '2026-12-01',
  valid_to: '2026-12-31',
  source_checked_on: '2026-12-01',
  source_url: 'https://example.org/qa',
  rates: {},
  is_active: true,
};
const trip = {
  job_id: 'job-a',
  session_id: 'trip-a',
  asset_id: 'asset-a',
  owner_key: 'profile-a',
  completed_at: '2026-12-04T08:00:00Z',
  local_date: '2026-12-04',
  revision: 0,
  bill_revision: 0,
  source_reference: null,
  mode: null,
  command: null,
  can_edit: true,
  effective_payout: null,
  effective_currency: 'INR',
};
let tree;
const settle = async () => {
  for (let n = 0; n < 4; n++)
    await act(async () => {
      await new Promise(resolve => setImmediate(resolve));
    });
};
const choice = label =>
  tree.root.findAllByType('Choice').find(x => x.props.label === label);
const field = label =>
  tree.root.findAllByType('Field').find(x => x.props.label === label);
const button = label =>
  tree.root.findAllByType('Button').find(x => x.props.label === label);
async function open(props = {}) {
  await act(async () => {
    tree = renderer.create(
      React.createElement(Sheet, {
        visible: true,
        sessionId: 'trip-a',
        initialAssetId: 'asset-a',
        onClose: jest.fn(),
        ...props,
      }),
    );
  });
  await settle();
}
beforeEach(() => {
  jest.clearAllMocks();
  mockAuth.user = {id: 'driver-a', driver_id: 'profile-a'};
  mockAuth.token = 'token-a';
  mockAuth.sessionKey = {};
  mockStorage.clear();
  mockStatement.mockResolvedValue({id: 'statement-a', revision: 1});
  mockTrip.mockResolvedValue({...trip});
  mockContext.mockResolvedValue({
    cached: false,
    data: {
      assets: ['asset-a', 'asset-b'].map(id => ({
        id,
        label: id,
        partner_name: 'QA',
        timezone: 'Asia/Kolkata',
        can_write: true,
        rates: [card],
      })),
    },
  });
  jest.spyOn(Alert, 'alert').mockImplementation(() => {});
});
afterEach(() => {
  if (tree) act(() => tree.unmount());
  jest.restoreAllMocks();
});
test('gross fare with an unknown fee sends unknown payout inputs, not a zero fee', async () => {
  await open();
  act(() => choice('Amount means').props.onChange('gross'));
  act(() => field('Gross customer fare').props.onChange('250'));
  await act(async () => {
    await button('Save reported amount').props.onPress();
  });
  expect(mockStatement).toHaveBeenCalledWith(
    'token-a',
    'trip-a',
    expect.objectContaining({
      mode: 'manual',
      amount_basis: 'gross',
      amount: '250',
      platform_fee: null,
      expected_revision: 0,
    }),
  );
});
test('local estimate carries the assigned source and locality to shared server calculation', async () => {
  await open();
  act(() => choice('Trip amount mode').props.onChange('local_rate'));
  expect(button('Save local-rate estimate').props.disabled).toBe(false);
  await act(async () => {
    await button('Save local-rate estimate').props.onPress();
  });
  expect(mockStatement.mock.calls[0][2]).toEqual(
    expect.objectContaining({
      mode: 'local_rate',
      rate_card_id: 'rate-a',
      region: 'QA city',
      vehicle_type: 'two_wheeler',
      amount: null,
    }),
  );
});
test('a reviewed bill cannot be edited and a pending submission blocks a second copy', async () => {
  mockTrip.mockResolvedValue({...trip, can_edit: false, effective_payout: 200});
  mockStorage.set(
    'trickee.finance.commands.v2:driver-a',
    JSON.stringify([
      {
        id: 'pending-a',
        kind: 'trip',
        sessionId: 'trip-a',
        body: {asset_id: 'asset-a', action_id: 'pending-a'},
        status: 'needs_review',
      },
    ]),
  );
  await open();
  act(() => field('Driver payout').props.onChange('300'));
  expect(button('Save reported amount').props.disabled).toBe(true);
  expect(mockStatement).not.toHaveBeenCalled();
});
function deferred() {
  let resolve;
  const promise = new Promise(done => {
    resolve = done;
  });
  return {resolve, promise};
}
test.each([0, 503])(
  'offline trip draft starts clean after switching assets (status %i)',
  async status => {
    mockTrip
      .mockResolvedValueOnce({
        ...trip,
        mode: 'manual',
        effective_currency: 'USD',
        command: {
          amount_basis: 'gross',
          amount: '500',
          platform_fee: '21',
          distance_km: '15',
          energy_kwh: '2',
          energy_cost: '40',
          ride_reference: 'A-receipt',
          note: 'A-note',
        },
      })
      .mockRejectedValueOnce(Object.assign(new ApiError('offline'), {status}));
    await open({completedAt: trip.completed_at});
    expect(field('Gross customer fare').props.value).toBe('500');
    await act(async () => choice('Finance asset').props.onChange('asset-b'));
    expect(choice('Amount means').props.value).toBe('payout');
    expect(field('Currency').props.value).toBe('INR');
    expect(field('Driver payout').props.value).toBe('');
    expect(button('Save reported amount').props.disabled).toBe(true);
    expect(mockStatement).not.toHaveBeenCalled();
    for (const label of [
      'Work distance (km, if known)',
      'Work energy used (kWh, if known)',
      'Energy cost for this trip (optional override)',
      'Ride / order reference (optional)',
      'Note (optional)',
    ]) {
      expect(field(label).props.value).toBe('');
    }
    act(() => choice('Amount means').props.onChange('gross'));
    expect(field('Platform fee (if known)').props.value).toBe('');
    act(() => field('Gross customer fare').props.onChange('250'));
    await act(async () => button('Save reported amount').props.onPress());
    expect(mockStatement).toHaveBeenCalledWith(
      'token-a',
      'trip-a',
      expect.objectContaining({
        asset_id: 'asset-b',
        amount: '250',
        currency: 'INR',
        platform_fee: null,
        energy_cost: null,
        ride_reference: null,
        note: '',
      }),
    );
  },
);
test('offline trip editing uses the pending copy for the newly selected asset', async () => {
  mockStorage.set(
    'trickee.finance.commands.v2:driver-a',
    JSON.stringify([
      {
        id: 'pending-b',
        kind: 'trip',
        sessionId: 'trip-a',
        body: {asset_id: 'asset-b', action_id: 'pending-b'},
        status: 'needs_review',
      },
    ]),
  );
  mockTrip
    .mockResolvedValueOnce(trip)
    .mockRejectedValueOnce(
      Object.assign(new ApiError('offline'), {status: 503}),
    );
  await open({completedAt: trip.completed_at});
  await act(async () => choice('Finance asset').props.onChange('asset-b'));
  act(() => field('Driver payout').props.onChange('250'));
  expect(button('Save reported amount').props.disabled).toBe(true);
  expect(button('Remove local copy and refresh')).toBeDefined();
  expect(mockStatement).not.toHaveBeenCalled();
});
test.each(['account', 'asset', 'new login for the same account'])(
  'a change of %s during the append read discards the unsaved trip',
  async change => {
    const started = deferred();
    const release = deferred();
    const close = jest.fn();
    await open({onClose: close});
    act(() => field('Driver payout').props.onChange('200'));
    AsyncStorage.getItem
      .mockResolvedValueOnce(null)
      .mockImplementationOnce(() => {
        started.resolve();
        return release.promise;
      });
    let saving;
    await act(async () => {
      saving = button('Save reported amount').props.onPress();
      await started.promise;
    });
    if (change === 'asset') {
      await act(async () => choice('Finance asset').props.onChange('asset-b'));
    } else {
      if (change === 'account') {
        mockAuth.user = {id: 'driver-b', driver_id: 'profile-b'};
      }
      mockAuth.sessionKey = {};
      await act(async () =>
        tree.update(
          React.createElement(Sheet, {
            visible: true,
            sessionId: 'trip-a',
            initialAssetId: 'asset-a',
            onClose: close,
          }),
        ),
      );
    }
    await act(async () => {
      release.resolve(null);
      await saving;
    });
    expect(AsyncStorage.setItem).not.toHaveBeenCalled();
    expect(mockStatement).not.toHaveBeenCalled();
    expect(await readEconomicsQueue('driver-a')).toEqual([]);
    expect(close).not.toHaveBeenCalled();
  },
);
test('an accepted trip stays with its original account when the login changes during the write', async () => {
  const started = deferred();
  const release = deferred();
  AsyncStorage.setItem.mockImplementationOnce(async (key, value) => {
    started.resolve();
    await release.promise;
    mockStorage.set(key, value);
  });
  const close = jest.fn();
  await open({onClose: close});
  act(() => field('Driver payout').props.onChange('200'));
  let saving;
  await act(async () => {
    saving = button('Save reported amount').props.onPress();
    await started.promise;
  });
  mockAuth.user = {id: 'driver-b', driver_id: 'profile-b'};
  mockAuth.token = 'token-b';
  mockAuth.sessionKey = {};
  await act(async () =>
    tree.update(
      React.createElement(Sheet, {
        visible: true,
        sessionId: 'trip-b',
        initialAssetId: 'asset-a',
        onClose: close,
      }),
    ),
  );
  await act(async () => {
    release.resolve();
    await saving;
  });
  expect(close).not.toHaveBeenCalled();
  expect(Alert.alert).not.toHaveBeenCalled();
  expect(mockStatement).not.toHaveBeenCalled();
  expect(await readEconomicsQueue('driver-b')).toEqual([]);
  expect(await readEconomicsQueue('driver-a')).toMatchObject([
    {
      kind: 'trip',
      sessionId: 'trip-a',
      body: {asset_id: 'asset-a', amount: '200'},
    },
  ]);
  await flushEconomics('driver-a', 'fresh-token-a');
  expect(mockStatement).toHaveBeenCalledWith(
    'fresh-token-a',
    'trip-a',
    expect.objectContaining({amount: '200'}),
  );
  expect(await readEconomicsQueue('driver-a')).toEqual([]);
});
