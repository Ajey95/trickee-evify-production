const React = require('react');
const renderer = require('react-test-renderer');
const {act} = renderer;
jest.setTimeout(30000);
const {Alert} = require('react-native');
const mockAuth = {
  user: {id: 'driver-a', driver_id: 'profile-a'},
  token: 'token-a',
};
const mockContext = jest.fn();
const mockTrip = jest.fn();
const mockRead = jest.fn();
const mockSubmit = jest.fn();
jest.mock('../src/context/AuthContext', () => ({useAuth: () => mockAuth}));
jest.mock('../src/services/api', () => ({
  api: {
    economicsTrip: (...args) => mockTrip(...args),
    tripEarningsCollection: jest.fn(),
  },
  ApiError: class extends Error {},
}));
jest.mock('../src/services/economicsCache', () => ({
  loadEconomicsContext: (...args) => mockContext(...args),
}));
jest.mock('../src/services/economicsQueue', () => ({
  economicsActionId: () => 'stable-action',
  readEconomicsQueue: (...args) => mockRead(...args),
  submitEconomics: (...args) => mockSubmit(...args),
  removeEconomicsCopy: jest.fn(),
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
  mockRead.mockResolvedValue([]);
  mockSubmit.mockResolvedValue({});
  mockTrip.mockResolvedValue({...trip});
  mockContext.mockResolvedValue({
    cached: false,
    data: {
      assets: [
        {
          id: 'asset-a',
          label: 'Test',
          partner_name: 'QA',
          timezone: 'Asia/Kolkata',
          can_write: true,
          rates: [card],
        },
      ],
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
  expect(mockSubmit).toHaveBeenCalledWith(
    'driver-a',
    'token-a',
    expect.objectContaining({
      body: expect.objectContaining({
        mode: 'manual',
        amount_basis: 'gross',
        amount: '250',
        platform_fee: null,
        expected_revision: 0,
      }),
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
  expect(mockSubmit.mock.calls[0][2].body).toEqual(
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
  mockRead.mockResolvedValue([
    {
      id: 'pending-a',
      kind: 'trip',
      sessionId: 'trip-a',
      body: {asset_id: 'asset-a'},
      status: 'needs_review',
    },
  ]);
  await open();
  act(() => field('Driver payout').props.onChange('300'));
  expect(button('Save reported amount').props.disabled).toBe(true);
  expect(mockSubmit).not.toHaveBeenCalled();
});
test('an old account upload cannot close or update a new account trip sheet', async () => {
  let finish;
  mockSubmit.mockImplementation(
    () =>
      new Promise(resolve => {
        finish = resolve;
      }),
  );
  const close = jest.fn();
  await open({onClose: close});
  act(() => field('Driver payout').props.onChange('200'));
  let saving;
  await act(async () => {
    saving = button('Save reported amount').props.onPress();
    await Promise.resolve();
  });
  mockAuth.user = {id: 'driver-b', driver_id: 'profile-b'};
  mockAuth.token = 'token-b';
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
    finish({});
    await saving;
  });
  expect(close).not.toHaveBeenCalled();
  expect(Alert.alert).not.toHaveBeenCalled();
});
