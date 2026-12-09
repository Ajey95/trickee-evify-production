import React from 'react';
import {Text, View} from 'react-native';
import {act, create} from 'react-test-renderer';
import {Programmes} from '@trickee/driver-product/Programmes';
import {
  UIContext,
  ClientContext,
  useRead,
  useCommands,
  title,
} from '@trickee/driver-product/ui';
import {CommandBook, ProductError} from '@trickee/driver-product/model';

// Controller tests keep host events light; ProductScreen owns actual RN controls.
const Action = 'ProductAction';
const Input = 'ProductInput';
const controls = {
  Section: ({title, children}) => (
    <View>
      <Text>{title}</Text>
      {children}
    </View>
  ),
  Text,
  Status: ({children}) => <Text>{children}</Text>,
  Field: ({label, value, onChange}) => (
    <Input accessibilityLabel={label} value={value} onChangeText={onChange} />
  ),
  Choose: () => null,
  Check: () => null,
  Button: ({label, onPress, disabled}) => (
    <Action accessibilityLabel={label} disabled={disabled} onPress={onPress}>
      <Text>{label}</Text>
    </Action>
  ),
};
const period = {
  asset: {
    id: 'asset',
    partner_id: 'partner',
    timezone: 'Asia/Kolkata',
    can_write: true,
  },
  month: '2026-06-01',
  currency: 'INR',
  today: '2026-06-12',
  version: 0,
};
const client = (name, request) => ({
  scope: name,
  current: () => true,
  request,
  commands: new CommandBook(),
  exportCsv: jest.fn(),
});
const shell = (c, child) => (
  <UIContext.Provider value={controls}>
    <ClientContext.Provider value={c}>{child}</ClientContext.Provider>
  </UIContext.Provider>
);
let tree;
afterEach(() => {
  if (tree) act(() => tree.unmount());
  tree = null;
});
const button = name =>
  tree.root
    .findAllByType(Action)
    .find(x => x.props.accessibilityLabel === name);
const press = async name =>
  act(async () => {
    await button(name).props.onPress();
  });

test('valid JSON map keys always have text labels', () => {
  for (const key of ['constructor', '__proto__', 'toString']) {
    expect(typeof title(key)).toBe('string');
  }
  expect(title('constructor')).toBe('Constructor');
});

test('leaving before send does not strand a busy command across reconnect', async () => {
  const c = client(
    'A',
    jest.fn(async () => ({revision: 1})),
  );
  function Sender() {
    const cmd = useCommands('draft');
    return (
      <Action
        accessibilityLabel="Send"
        onPress={() =>
          cmd.send('/owner', 'PUT', {expected_revision: 0, cash: '0'})
        }>
        <Text>{cmd.message}</Text>
      </Action>
    );
  }
  await act(async () => {
    tree = create(shell(c, <Sender />));
  });
  let pending;
  act(() => {
    pending = button('Send').props.onPress();
    tree.unmount();
  });
  await act(async () => {
    await pending;
  });
  expect(c.request).not.toHaveBeenCalled();
  await act(async () => {
    tree = create(shell(c, <Sender />));
  });
  await press('Send');
  expect(c.request).toHaveBeenCalledTimes(1);
});
test('new account cannot receive a late old account response', async () => {
  let late;
  const first = client(
    'A',
    () =>
      new Promise(resolve => {
        late = resolve;
      }),
  );
  const second = client('B', async () => ({label: 'Current account'}));
  function Read() {
    const result = useRead('/only-owner');
    return <Text>{result.data?.label ?? 'Loading'}</Text>;
  }
  await act(async () => {
    tree = create(shell(first, <Read />));
  });
  await act(async () => {
    tree.update(shell(second, <Read />));
  });
  await act(async () => {
    late({label: 'OLD SECRET'});
  });
  expect(JSON.stringify(tree.toJSON())).toContain('Current account');
  expect(JSON.stringify(tree.toJSON())).not.toContain('OLD SECRET');
});

test('new service entry resets an acknowledged record before the next creation', async () => {
  const writes = [];
  const c = client('A', async (path, method, body) => {
    if (method === 'POST') {
      writes.push(body);
      return {
        ...body,
        id: `created-${writes.length}`,
        revision: 1,
        receipt_reference: 'acknowledged-service-receipt',
      };
    }
    if (path.includes('/history')) {
      return {entries: [], next_offset: null};
    }
    return {
      safety: {},
      maintenance: {state: 'fault', service_action: 'hold'},
      carbon: {},
      rewards: {},
      credit: {},
    };
  });
  await act(async () => {
    tree = create(shell(c, <Programmes period={period} />));
  });
  await press('Service');
  const input = label =>
    tree.root
      .findAllByType(Input)
      .find(node => node.props.accessibilityLabel === label);
  const firstKey = input('Service record key').props.value;
  act(() => {
    input('Service date').props.onChangeText('2026-06-01');
    input('Odometer reading (km)').props.onChangeText('100.000');
    input('Service evidence source').props.onChangeText('first-service');
  });
  await press('Record service');
  expect(writes[0].record_key).toBe(firstKey);
  expect(writes[0].expected_revision).toBe(0);
  expect(input('Current service revision').props.value).toBe('1');
  expect(JSON.stringify(tree.toJSON())).toContain(
    'acknowledged-service-receipt',
  );
  await press('New service entry');
  const nextKey = input('Service record key').props.value;
  expect(nextKey).not.toBe(firstKey);
  expect(nextKey).not.toBe('');
  expect(input('Current service revision').props.value).toBe('0');
  expect(input('Service date').props.value).toBe('');
  expect(input('Odometer reading (km)').props.value).toBe('');
  expect(input('Service evidence source').props.value).toBe('');
  expect(JSON.stringify(tree.toJSON())).not.toContain(
    'acknowledged-service-receipt',
  );
  expect(JSON.stringify(tree.toJSON())).not.toContain('Recorded by server.');
  expect(JSON.stringify(tree.toJSON())).toContain('hold');
  act(() => {
    input('Service date').props.onChangeText('2026-06-02');
    input('Odometer reading (km)').props.onChangeText('110.000');
    input('Service evidence source').props.onChangeText('second-service');
  });
  await press('Record service');
  expect(writes).toHaveLength(2);
  expect(writes[1]).toEqual(
    expect.objectContaining({
      record_key: nextKey,
      expected_revision: 0,
      serviced_on: '2026-06-02',
      odometer_km: '110.000',
      source: 'second-service',
    }),
  );
  expect(writes[1].action_id).not.toBe(writes[0].action_id);
});

test('service correction retains the selected record key and expected revision', async () => {
  const writes = [];
  const row = {
    id: 'service-entry',
    record_key: 'service-key',
    revision: 3,
    serviced_on: '2026-06-01',
    service_type: 'commissioning',
    odometer_km: '100.000',
    source: 'driver-record',
    is_void: false,
  };
  const c = client('A', async (path, method, body) => {
    if (method === 'POST') {
      writes.push(body);
      return {...row, revision: 4, odometer_km: body.odometer_km};
    }
    if (path.includes('/history')) return {entries: [row], next_offset: null};
    return {
      safety: {},
      maintenance: {state: 'fault', service_action: 'hold'},
      carbon: {},
      rewards: {},
      credit: {},
    };
  });
  await act(async () => {
    tree = create(shell(c, <Programmes period={period} />));
  });
  await press('Service');
  await press('Select service-key · service-entry');
  const input = label =>
    tree.root
      .findAllByType(Input)
      .find(node => node.props.accessibilityLabel === label);
  expect(input('Current service revision').props.value).toBe('3');
  act(() => input('Odometer reading (km)').props.onChangeText('110.000'));
  await press('Correct service record');
  expect(writes[0]).toEqual(
    expect.objectContaining({
      asset_id: 'asset',
      record_key: 'service-key',
      expected_revision: 3,
      odometer_km: '110.000',
      service_type: 'commissioning',
      is_void: false,
    }),
  );
  expect(input('Current service revision').props.value).toBe('4');
  expect(JSON.stringify(tree.toJSON())).toContain('hold');
});
test('reserve double tap uses one immutable action and a lost acknowledgement retries identically', async () => {
  let rejectFirst;
  const writes = [];
  const c = client('A', async (path, method, body) => {
    if (path.includes('/rewards/reserve')) {
      writes.push(body);
      if (writes.length === 1)
        return new Promise((_, reject) => {
          rejectFirst = reject;
        });
      return {
        id: 'reservation',
        operation: 'reserve',
        points: -2,
        balance_after: 8,
      };
    }
    if (path.includes('/history')) return {entries: [], next_offset: null};
    if (path.includes('/insurance')) return {beneficiary_id: 'A'};
    return {
      safety: {},
      rewards: {balance: 10, benefits: []},
      carbon: {},
      maintenance: {},
      credit: {},
      pending_trips: 0,
      source_through: null,
    };
  });
  await act(async () => {
    tree = create(shell(c, <Programmes period={period} />));
  });
  await press('Rewards');
  await act(async () => {
    button('Reserve pilot badge').props.onPress();
    button('Reserve pilot badge').props.onPress();
  });
  expect(writes).toHaveLength(1);
  await act(async () => {
    rejectFirst(new ProductError(0, 'offline'));
  });
  expect(JSON.stringify(tree.toJSON())).toContain(
    'Acknowledgement unavailable',
  );
  await press('Reserve pilot badge');
  expect(writes).toHaveLength(2);
  expect(writes[0]).toEqual(writes[1]);
  expect(button('Consume reservation')).toBeDefined();
});
test('signed monthly emissions and coverage survive native rendering and export requires authenticated request', async () => {
  const c = client('A', async (path, method, body, signal, csv) => {
    if (csv) {
      expect(path).toBe(
        '/mobile/programmes/carbon/export?asset_id=asset&month=2026-06-01',
      );
      return 'month,kgCO2\n2026-06-01,-3';
    }
    return {
      safety: {},
      insurance: {},
      carbon: {
        avoided_kg_co2: '-3.00',
        unit: 'kgCO2',
        missing_trips: 1,
        pending_trips: null,
        coverage_basis: 'posting_history_only',
      },
      maintenance: {},
      rewards: {},
      credit: {},
      entries: [],
    };
  });
  await act(async () => {
    tree = create(shell(c, <Programmes period={period} />));
  });
  await press('Carbon');
  const screen = JSON.stringify(tree.toJSON());
  expect(screen).toContain('-3.00');
  expect(screen).toContain('Unknown');
  expect(screen).toContain('Posting history only');
  await press('Export monthly carbon CSV');
  expect(c.exportCsv).toHaveBeenCalledWith('month,kgCO2\n2026-06-01,-3','trickee-monthly-carbon.csv',expect.any(Function),expect.any(Function));
});
