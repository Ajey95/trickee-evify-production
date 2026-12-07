const {
  chargingCommand,
  chargingExpenseOptions,
  linkedChargingExpense,
  scopedChargingSessions,
} = require('../src/services/chargingFinance');
const {
  chargingEvidence,
  reportedChargingKwh,
} = require('../src/services/chargingEvidence');

const receipt = {
  session_id: 'session-a',
  revision: 0,
  asset_id: 'asset-a',
  can_edit: true,
  can_estimate: true,
  owner_key: 'driver-a',
  currency: 'INR',
  local_date: '2026-12-07',
  status: 'estimated',
  location: {area: 'Kochi', station_name: 'Station A'},
};
const form = {amount: '', note: '', kwh: '', latitude: '', longitude: ''};

test('manual charging sends known zero and optional corrected meter and financial coordinates', () => {
  expect(
    chargingCommand(
      receipt,
      'manual',
      {
        ...form,
        amount: '0',
        note: '  No charge on receipt  ',
        kwh: '12.5',
        latitude: '9.97',
        longitude: '76.28',
      },
      'manual-1',
    ),
  ).toEqual({
    kind: 'charging',
    sessionId: 'session-a',
    body: {
      asset_id: 'asset-a',
      expected_revision: 0,
      action_id: 'manual-1',
      currency: 'INR',
      mode: 'manual',
      amount: '0',
      note: 'No charge on receipt',
      charged_kwh: '12.5',
      latitude: 9.97,
      longitude: 76.28,
    },
  });
});

test('refreshing an estimate sends no amount and explicitly restores an excluded session', () => {
  expect(
    chargingCommand(
      {...receipt, status: 'excluded'},
      'estimate',
      {...form, note: 'Confirmed this charging stop'},
      'restore-1',
    ),
  ).toMatchObject({
    body: {mode: 'estimate', replace_manual: true, expected_revision: 0},
  });
  expect(
    chargingCommand(receipt, 'estimate', form, 'refresh-1').body,
  ).not.toHaveProperty('amount');
  expect(() =>
    chargingCommand(
      receipt,
      'estimate',
      {...form, latitude: '9.97'},
      'bad-coords',
    ),
  ).toThrow(/latitude.*longitude/i);
});

test('excluding requires a reason and cannot discard an active payment', () => {
  expect(() => chargingCommand(receipt, 'exclude', form, 'no-reason')).toThrow(
    /reason/i,
  );
  expect(
    chargingCommand(
      receipt,
      'exclude',
      {...form, note: 'Private charging'},
      'exclude-1',
    ),
  ).toMatchObject({
    body: {mode: 'exclude', note: 'Private charging', action_id: 'exclude-1'},
  });
  const paid = {...receipt, status: 'manual', linked_expense_id: 'payment-1'};
  for (const mode of ['estimate', 'exclude']) {
    expect(() =>
      chargingCommand(paid, mode, {...form, note: 'Correction'}, 'blocked'),
    ).toThrow(/void.*payment/i);
  }
});

test('receipt selection stays on the active vehicle, owner, dates and currency', () => {
  const rows = [
    receipt,
    {...receipt, asset_id: 'asset-b'},
    {...receipt, owner_key: 'driver-b'},
    {...receipt, local_date: '2026-12-06'},
    {...receipt, currency: 'USD'},
  ];
  const data = {charging_sessions: rows};
  const scope = {
    assetId: 'asset-a',
    owner: 'driver-a',
    start: '2026-12-07',
    end: '2026-12-07',
    currency: 'INR',
  };
  expect(scopedChargingSessions(data, scope)).toEqual([receipt]);
  expect(scopedChargingSessions({}, scope)).toEqual([]);
});

test('only eligible matching sessions can link a new expense and an existing payment can be voided', () => {
  const linked = {
    ...receipt,
    session_id: 'session-paid',
    linked_expense_id: 'payment-1',
  };
  const rows = [
    receipt,
    linked,
    {...receipt, session_id: 'old', can_edit: false},
  ];
  expect(chargingExpenseOptions(rows).map(row => row.session_id)).toEqual([
    'session-a',
  ]);
  expect(
    chargingExpenseOptions(rows, 'payment-1').map(row => row.session_id),
  ).toEqual(['session-a', 'session-paid']);
  expect(linkedChargingExpense('charging', 'session-a', null, false)).toEqual({
    charging_session_id: 'session-a',
  });
  expect(linkedChargingExpense('toll', 'session-a', null, false)).toEqual({});
  expect(linkedChargingExpense('charging', '', 'session-paid', true)).toEqual({
    charging_session_id: 'session-paid',
  });
  expect(() =>
    linkedChargingExpense('charging', 'session-a', 'session-paid', false),
  ).toThrow(/void/i);
});

test('fresh foreground GPS never converts old or absent vehicle SOC into charging evidence', () => {
  const at = Date.parse('2026-12-07T08:00:00Z');
  const me = {
    driver: {id: 'driver-a'},
    latest_telemetry: {
      vehicle_id: 'car-a',
      driver_id: 'driver-a',
      lat: 1,
      lng: 2,
      soc: 27,
      recorded_at: '2026-12-07T07:40:00Z',
    },
  };
  const fix = {
    driver_id: 'driver-a',
    vehicle_id: 'car-a',
    lat: 9.97,
    lng: 76.28,
    battery_pct: 27,
    captured_at: '2026-12-07T07:59:55Z',
  };
  expect(chargingEvidence(me, fix, 'car-a', at)).toEqual({
    location: {lat: 9.97, lng: 76.28},
  });
  expect(
    chargingEvidence(me, {...fix, driver_id: 'driver-b'}, 'car-a', at),
  ).toEqual({});
  expect(
    chargingEvidence(me, {...fix, captured_at: null}, 'car-a', at),
  ).toEqual({});
  expect(
    chargingEvidence(
      {
        ...me,
        latest_telemetry: {
          ...me.latest_telemetry,
          recorded_at: '2026-12-07T07:59:55Z',
        },
      },
      fix,
      'car-a',
      at,
    ),
  ).toEqual({location: {lat: 9.97, lng: 76.28}, soc: 27});
  expect(chargingEvidence(me, fix, 'car-b', at)).toEqual({});
});

test('charging completion can omit kWh and preserves a known zero', () => {
  expect(reportedChargingKwh('')).toBeUndefined();
  expect(reportedChargingKwh('0')).toBe(0);
  expect(reportedChargingKwh('12.500001')).toBe(12.500001);
  expect(() => reportedChargingKwh('12000')).toThrow(/kWh/i);
});

test('charging-end SOC must be in the active session even when a pre-start vehicle sample is recent', () => {
  const at = Date.parse('2026-12-07T08:00:00Z');
  const start = '2026-12-07T07:59:00';
  const raw = {
    driver: {id: 'driver-a'},
    latest_telemetry: {
      vehicle_id: 'car-a',
      driver_id: 'driver-a',
      lat: 9.97,
      lng: 76.28,
      soc: 32,
      recorded_at: '2026-12-07T07:58:30Z',
    },
  };
  expect(chargingEvidence(raw, null, 'car-a', at, start)).toEqual({
    location: {lat: 9.97, lng: 76.28},
  });
  expect(chargingEvidence(raw, null, 'car-a', at, null)).toEqual({
    location: {lat: 9.97, lng: 76.28},
  });
  const newer = {
    ...raw,
    latest_telemetry: {
      ...raw.latest_telemetry,
      soc: 35,
      recorded_at: '2026-12-07T07:59:35Z',
    },
  };
  expect(chargingEvidence(newer, null, 'car-a', at, start)).toEqual({
    location: {lat: 9.97, lng: 76.28},
    soc: 35,
  });
});

test('a plain refresh preserves SOC evidence while user meter corrections need a reason', () => {
  const soc = {
    ...receipt,
    can_estimate: true,
    energy_source: 'battery_capacity_soc',
    energy_kwh: 2.5,
  };
  expect(
    chargingCommand(soc, 'estimate', form, 'refresh').body,
  ).not.toHaveProperty('charged_kwh');
  expect(() =>
    chargingCommand(soc, 'estimate', {...form, kwh: '2.5'}, 'meter'),
  ).toThrow(/reason/i);
  expect(() =>
    chargingCommand(
      {...soc, can_estimate: false},
      'estimate',
      form,
      'historical',
    ),
  ).toThrow(/enrollment/i);
});

test('clearing a mistaken station does not require a replacement location', () => {
  expect(
    chargingCommand(
      receipt,
      'estimate',
      {
        ...form,
        stationDecision: 'clear',
        note: 'Incorrect saved station',
      },
      'clear-station',
    ).body,
  ).toMatchObject({station_name: null, station_place_id: null});
});

test('a linked payment requires a meaningful expense note', () => {
  const {chargingExpenseAuditNote} = require('../src/services/chargingFinance');
  expect(() => chargingExpenseAuditNote('session-a', '   ')).toThrow(/reason/i);
  expect(chargingExpenseAuditNote('session-a', '   Duplicate charge  ')).toBe(
    'Duplicate charge',
  );
  expect(chargingExpenseAuditNote(undefined, '')).toBe('');
});
