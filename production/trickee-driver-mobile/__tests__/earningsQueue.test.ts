import {beforeEach, expect, jest, test} from '@jest/globals';
import AsyncStorage from '@react-native-async-storage/async-storage';
const mockStorage = new Map<string, string>();
jest.mock('@react-native-async-storage/async-storage', () => ({
  __esModule: true,
  default: {
    getItem: jest.fn(async (key: string) => mockStorage.get(key) ?? null),
    setItem: jest.fn(async (key: string, value: string) => {
      mockStorage.set(key, value);
    }),
  },
}));
jest.mock('../src/services/api', () => ({
  api: {
    saveEconomicsStatement: jest.fn(),
    saveEconomicsExpense: jest.fn(),
    saveEconomicsCoverage: jest.fn(),
    saveEconomicsCharging: jest.fn(),
  },
  ApiError: class extends Error {
    status: number;
    constructor(message: string, status: number) {
      super(message);
      this.status = status;
    }
  },
}));
import {api, ApiError} from '../src/services/api';
import fs from 'node:fs';
import path from 'node:path';
const queue = () => {
  expect(
    fs.existsSync(path.join(__dirname, '../src/services/economicsQueue.ts')),
  ).toBe(true);
  return require('../src/services/economicsQueue');
};
const item = (id: string) => ({
  kind: 'trip',
  sessionId: 'trip-a',
  body: {
    asset_id: 'asset-a',
    action_id: id,
    expected_revision: 0,
    mode: 'manual',
    amount: '100',
  },
});
beforeEach(() => {
  mockStorage.clear();
  jest.clearAllMocks();
});

test('keeps pending money per account and never replays it for another login', async () => {
  const q = queue();
  await q.enqueueEconomics('alice', item('a1'));
  await q.flushEconomics('bob', 'bob-token');
  expect(api.saveEconomicsStatement).not.toHaveBeenCalled();
  expect(await q.readEconomicsQueue('alice')).toHaveLength(1);
  expect(await q.readEconomicsQueue('bob')).toHaveLength(0);
});

test('a stable action ID is stored once and rejects a different retry body', async () => {
  const q = queue();
  await q.enqueueEconomics('alice', item('a1'));
  await q.enqueueEconomics('alice', item('a1'));
  expect(await q.readEconomicsQueue('alice')).toHaveLength(1);
  await expect(
    q.enqueueEconomics('alice', {
      ...item('a1'),
      body: {...item('a1').body, amount: '200'},
    }),
  ).rejects.toThrow(/different/i);
});

test('network failures retain money after more than eight retries', async () => {
  const q = queue();
  (
    api.saveEconomicsStatement as jest.Mock<
      (...args: unknown[]) => Promise<unknown>
    >
  ).mockRejectedValue(new ApiError('Offline', 0));
  await q.enqueueEconomics('alice', item('a1'));
  for (let n = 0; n < 10; n++) await q.flushEconomics('alice', 'token');
  const saved = await q.readEconomicsQueue('alice');
  expect(saved).toHaveLength(1);
  expect(saved[0].status).toBe('pending');
  expect(saved[0].attempts).toBe(10);
});

test('a stale or invalid command is retained for review instead of silently discarded', async () => {
  const q = queue();
  (
    api.saveEconomicsStatement as jest.Mock<
      (...args: unknown[]) => Promise<unknown>
    >
  ).mockRejectedValue(new ApiError('Refresh the trip', 409));
  await q.enqueueEconomics('alice', item('a1'));
  await q.flushEconomics('alice', 'token');
  const saved = await q.readEconomicsQueue('alice');
  expect(saved).toHaveLength(1);
  expect(saved[0].status).toBe('needs_review');
  await q.flushEconomics('alice', 'token');
  expect(api.saveEconomicsStatement).toHaveBeenCalledTimes(1);
});

test('a command appended during an upload survives the upload completion', async () => {
  const q = queue();
  let resolve: (value: unknown) => void = () => {};
  (
    api.saveEconomicsStatement as jest.Mock<
      (...args: unknown[]) => Promise<unknown>
    >
  ).mockImplementationOnce(
    () =>
      new Promise(r => {
        resolve = r;
      }),
  );
  await q.enqueueEconomics('alice', item('a1'));
  const flush = q.flushEconomics('alice', 'token');
  await new Promise(r => setTimeout(r, 5));
  await q.enqueueEconomics('alice', item('a2'));
  resolve({id: 'saved', revision: 1});
  await flush;
  const saved = await q.readEconomicsQueue('alice');
  expect(saved.map((x: {id: string}) => x.id)).toEqual(['a2']);
});

test('a malformed success receipt never deletes a pending command', async () => {
  const q = queue();
  (
    api.saveEconomicsStatement as jest.Mock<
      (...args: unknown[]) => Promise<unknown>
    >
  ).mockResolvedValue({});
  await q.enqueueEconomics('alice', item('a1'));
  await q.flushEconomics('alice', 'token');
  expect(await q.readEconomicsQueue('alice')).toHaveLength(1);
});

test('full queue rejects a new amount without dropping the oldest submission', async () => {
  const q = queue();
  await Promise.all(
    Array.from({length: 200}, (_, n) =>
      q.enqueueEconomics('alice', item('a' + n)),
    ),
  );
  await expect(q.enqueueEconomics('alice', item('over-limit'))).rejects.toThrow(
    /full/i,
  );
  expect(await q.readEconomicsQueue('alice')).toHaveLength(200);
});

test('corrupt saved JSON stays available for recovery', async () => {
  const q = queue();
  await q.enqueueEconomics('alice', item('a1'));
  const key = Array.from(mockStorage.keys())[0];
  mockStorage.set(key, '{broken');
  await expect(q.readEconomicsQueue('alice')).rejects.toThrow(/recover/i);
  expect(mockStorage.get(key)).toBe('{broken');
});

const charge = (id: string, mode = 'manual') => ({
  kind: 'charging',
  sessionId: 'charge-a',
  body: {
    asset_id: 'asset-a',
    expected_revision: 0,
    action_id: id,
    mode,
  },
});

test('charging retries preserve the same action ID, asset, session and revision across reconnect', async () => {
  const q = queue();
  const save = api.saveEconomicsCharging as jest.Mock<
    (...args: unknown[]) => Promise<unknown>
  >;
  save.mockRejectedValueOnce(new ApiError('Offline', 0)).mockResolvedValueOnce({
    session_id: 'charge-a',
    asset_id: 'asset-a',
    revision: 1,
  });
  await q.enqueueEconomics('alice', charge('charge-manual'));
  await q.flushEconomics('bob', 'bob-token');
  await q.flushEconomics('alice', 'alice-token');
  expect(await q.readEconomicsQueue('alice')).toHaveLength(1);
  await q.flushEconomics('alice', 'alice-token');
  expect(save.mock.calls).toEqual([
    [
      'alice-token',
      'charge-a',
      {
        asset_id: 'asset-a',
        action_id: 'charge-manual',
        expected_revision: 0,
        mode: 'manual',
      },
    ],
    [
      'alice-token',
      'charge-a',
      {
        asset_id: 'asset-a',
        action_id: 'charge-manual',
        expected_revision: 0,
        mode: 'manual',
      },
    ],
  ]);
  expect(await q.readEconomicsQueue('alice')).toEqual([]);
});

test('a receipt from a different asset never acknowledges a charging submission', async () => {
  const q = queue();
  (
    api.saveEconomicsCharging as jest.Mock<
      (...args: unknown[]) => Promise<unknown>
    >
  ).mockResolvedValueOnce({
    session_id: 'charge-a',
    asset_id: 'asset-b',
    revision: 1,
  });
  await q.enqueueEconomics('alice', charge('charge-estimate', 'estimate'));
  await q.flushEconomics('alice', 'alice-token');
  expect(await q.readEconomicsQueue('alice')).toHaveLength(1);
});

test('a blocked exclude is retained for driver review', async () => {
  const q = queue();
  (
    api.saveEconomicsCharging as jest.Mock<
      (...args: unknown[]) => Promise<unknown>
    >
  ).mockRejectedValueOnce(new ApiError('Void the linked payment first', 409));
  await q.enqueueEconomics('alice', charge('charge-exclude', 'exclude'));
  await q.flushEconomics('alice', 'alice-token');
  expect(await q.readEconomicsQueue('alice')).toMatchObject([
    {id: 'charge-exclude', status: 'needs_review'},
  ]);
});

test('a charging draft that leaves its scope during the serialized storage read is never appended', async () => {
  const q = queue();
  const storage = jest.mocked(AsyncStorage);
  let respond: (value: null) => void = () => {};
  let started: () => void = () => {};
  const reading = new Promise<void>(resolve => {
    started = resolve;
  });
  storage.getItem.mockImplementationOnce(
    () =>
      new Promise(resolve => {
        respond = resolve;
        started();
      }),
  );
  let active = true;
  const submission = q.submitEconomics(
    'alice',
    'alice-token',
    charge('old-draft'),
    () => active,
  );
  const rejected = expect(submission).rejects.toThrow(
    /scope|selection|changed/i,
  );
  await reading;
  active = false;
  respond(null);
  await rejected;
  expect(await q.readEconomicsQueue('alice')).toEqual([]);
  expect(api.saveEconomicsCharging).not.toHaveBeenCalled();
});

test('a linked expense accepted before a scope switch stays in its original queue without a direct upload', async () => {
  const q = queue();
  const storage = jest.mocked(AsyncStorage);
  let finish: () => void = () => {};
  let started: () => void = () => {};
  const writing = new Promise<void>(resolve => {
    started = resolve;
  });
  storage.setItem.mockImplementationOnce(
    (storageKey: string, json: string) =>
      new Promise<void>(resolve => {
        mockStorage.set(storageKey, json);
        finish = resolve;
        started();
      }),
  );
  let active = true;
  const command = {
    kind: 'expense',
    body: {
      asset_id: 'asset-a',
      action_id: 'paid-a',
      entry_id: 'expense-a',
      category: 'charging',
      charging_session_id: 'charge-a',
      amount: '25',
      currency: 'INR',
      local_date: '2026-12-07',
      expected_revision: 0,
    },
  };
  const submitted = q.submitEconomics(
    'alice',
    'alice-token',
    command,
    () => active,
  );
  await writing;
  active = false;
  finish();
  await submitted;
  expect(api.saveEconomicsExpense).not.toHaveBeenCalled();
  expect(await q.readEconomicsQueue('bob')).toEqual([]);
  expect(await q.readEconomicsQueue('alice')).toMatchObject([
    {id: 'paid-a', body: command.body},
  ]);
  (
    api.saveEconomicsExpense as jest.Mock<
      (...args: unknown[]) => Promise<unknown>
    >
  ).mockResolvedValueOnce({id: 'server-expense', revision: 1});
  await q.flushEconomics('alice', 'alice-new-token');
  expect(api.saveEconomicsExpense).toHaveBeenCalledWith(
    'alice-new-token',
    command.body,
  );
  expect(await q.readEconomicsQueue('alice')).toEqual([]);
});
