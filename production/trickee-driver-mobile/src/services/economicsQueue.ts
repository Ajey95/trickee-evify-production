import AsyncStorage from '@react-native-async-storage/async-storage';
import {api, ApiError} from './api';
import type {EconomicsCommand} from './economicsTypes';

export type QueuedEconomics = EconomicsCommand & {
  id: string;
  createdAt: string;
  status: 'pending' | 'needs_review';
  attempts: number;
  lastError?: string;
};
const locks = new Map<string, Promise<void>>();
const uploading = new Map<
  string,
  Promise<{
    flushed: number;
    remaining: number;
    pending: number;
    authRequired: boolean;
  }>
>();
const key = (userId: string) => {
  if (!userId) throw new Error('Sign in before saving earnings');
  return 'trickee.finance.commands.v2:' + userId;
};

function serial<T>(userId: string, action: () => Promise<T>): Promise<T> {
  const previous = locks.get(userId) || Promise.resolve();
  const result = previous.catch(() => undefined).then(action);
  const tail = result.then(
    () => undefined,
    () => undefined,
  );
  locks.set(userId, tail);
  void tail.then(() => {
    if (locks.get(userId) === tail) locks.delete(userId);
  });
  return result;
}
async function read(userId: string): Promise<QueuedEconomics[]> {
  const raw = await AsyncStorage.getItem(key(userId));
  if (!raw) return [];
  let data: unknown;
  try {
    data = JSON.parse(raw);
  } catch {
    throw new Error(
      'Saved earnings need recovery. Keep this device data and contact support.',
    );
  }
  if (
    !Array.isArray(data) ||
    data.length > 200 ||
    data.some(
      row =>
        !row ||
        typeof row.id !== 'string' ||
        row.body?.action_id !== row.id ||
        !['trip', 'expense', 'coverage', 'charging'].includes(row.kind) ||
        (row.kind === 'charging' &&
          (typeof row.sessionId !== 'string' || !row.sessionId)) ||
        !['pending', 'needs_review'].includes(row.status),
    )
  ) {
    throw new Error(
      'Saved earnings need recovery. Keep this device data and contact support.',
    );
  }
  return data;
}
const write = (userId: string, rows: QueuedEconomics[]) =>
  AsyncStorage.setItem(key(userId), JSON.stringify(rows));
const stable = (value: unknown): string =>
  JSON.stringify(value, (_key, item) =>
    item && typeof item === 'object' && !Array.isArray(item)
      ? Object.fromEntries(
          Object.keys(item)
            .sort()
            .map(k => [k, item[k]]),
        )
      : item,
  );

export function readEconomicsQueue(userId: string) {
  return serial(userId, () => read(userId));
}
export function enqueueEconomics(
  userId: string,
  input: EconomicsCommand,
  isCurrent?: () => boolean,
) {
  return serial(userId, async () => {
    const id = input.body.action_id;
    if (typeof id !== 'string' || !id || id.length > 80)
      throw new Error('A stable submission ID is required');
    if (input.kind === 'trip' && !input.sessionId)
      throw new Error('Select the completed trip');
    if (input.kind === 'charging' && !input.sessionId)
      throw new Error('Select the completed charging session');
    if (JSON.stringify(input).length > 16000)
      throw new Error('The submission is too large');
    const rows = await read(userId);
    const existing = rows.find(r => r.id === id);
    if (existing) {
      if (
        stable({
          kind: existing.kind,
          sessionId: existing.sessionId,
          body: existing.body,
        }) !== stable(input)
      )
        throw new Error('Submission ID already used for different values');
      return existing;
    }
    if (rows.length >= 200)
      throw new Error(
        'Your earnings queue is full. Sync or review pending entries before adding more.',
      );
    const row: QueuedEconomics = {
      ...input,
      id,
      createdAt: new Date().toISOString(),
      status: 'pending',
      attempts: 0,
    };
    if (isCurrent && !isCurrent())
      throw new Error(
        'Your earnings selection changed before this entry was saved.',
      );
    await write(userId, [...rows, row]);
    return row;
  });
}
export function removeEconomicsCopy(userId: string, id: string) {
  return serial(userId, async () =>
    write(
      userId,
      (await read(userId)).filter(row => row.id !== id),
    ),
  );
}
export function retryEconomics(userId: string, id: string) {
  return serial(userId, async () =>
    write(
      userId,
      (await read(userId)).map(row =>
        row.id === id ? {...row, status: 'pending', lastError: undefined} : row,
      ),
    ),
  );
}

async function upload(
  userId: string,
  token: string,
  isCurrent?: () => boolean,
) {
  if (!token) throw new Error('Sign in to sync earnings');
  const snapshot = await readEconomicsQueue(userId);
  let flushed = 0;
  let authRequired = false;
  for (const row of snapshot.filter(item => item.status === 'pending')) {
    if (isCurrent && !isCurrent()) break;
    if (
      !(await readEconomicsQueue(userId)).some(current => current.id === row.id)
    )
      continue;
    if (isCurrent && !isCurrent()) break;
    try {
      if (!(await confirmed(token, row)))
        throw new ApiError(
          'The server did not return a submission receipt. Your entry is retained.',
          502,
        );
      await serial(userId, async () =>
        write(
          userId,
          (await read(userId)).filter(current => current.id !== row.id),
        ),
      );
      flushed++;
    } catch (error) {
      const status = error instanceof ApiError ? error.status : 0;
      const review =
        status >= 400 && status < 500 && status !== 401 && status !== 429;
      await serial(userId, async () =>
        write(
          userId,
          (
            await read(userId)
          ).map(current =>
            current.id === row.id
              ? {
                  ...current,
                  attempts: current.attempts + 1,
                  status: review ? 'needs_review' : 'pending',
                  lastError:
                    error instanceof Error
                      ? error.message
                      : 'Could not sync; entry retained',
                }
              : current,
          ),
        ),
      );
      if (status === 401) {
        authRequired = true;
        break;
      }
      if (!review) break;
    }
  }
  const left = await readEconomicsQueue(userId);
  return {
    flushed,
    remaining: left.length,
    pending: left.filter(row => row.status === 'pending').length,
    authRequired,
  };
}

async function confirmed(token: string, row: QueuedEconomics) {
  if (row.kind === 'charging') {
    const receipt = await api.saveEconomicsCharging(
      token,
      row.sessionId!,
      row.body,
    );
    return (
      receipt &&
      receipt.session_id === row.sessionId &&
      receipt.asset_id === row.body.asset_id &&
      Number.isInteger(receipt.revision) &&
      typeof row.body.expected_revision === 'number' &&
      receipt.revision === row.body.expected_revision + 1
    );
  }
  const receipt =
    row.kind === 'trip'
      ? await api.saveEconomicsStatement(token, row.sessionId!, row.body)
      : row.kind === 'expense'
      ? await api.saveEconomicsExpense(token, row.body)
      : await api.saveEconomicsCoverage(token, row.body);
  return (
    receipt &&
    typeof receipt.id === 'string' &&
    !!receipt.id &&
    Number.isInteger(receipt.revision) &&
    receipt.revision >= 1
  );
}
export function flushEconomics(
  userId: string,
  token: string,
  isCurrent?: () => boolean,
) {
  const current = uploading.get(userId);
  if (current) return current;
  const promise = upload(userId, token, isCurrent).finally(() =>
    uploading.delete(userId),
  );
  uploading.set(userId, promise);
  return promise;
}

export async function submitEconomics(
  userId: string,
  token: string,
  command: EconomicsCommand,
  isCurrent?: () => boolean,
) {
  await enqueueEconomics(userId, command, isCurrent);
  // An append already handed to storage belongs to its original account.
  if (isCurrent && !isCurrent()) return;
  let result = await flushEconomics(userId, token, isCurrent);
  // A concurrent append can land after the uploader took its snapshot.
  while (
    result.pending &&
    result.flushed &&
    !result.authRequired &&
    (!isCurrent || isCurrent())
  )
    result = await flushEconomics(userId, token, isCurrent);
  return result;
}
export const economicsActionId = () =>
  `eco-${Date.now().toString(36)}-${Math.random()
    .toString(36)
    .slice(2)}-${Math.random().toString(36).slice(2)}`;
