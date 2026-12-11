import {subscribeOperationalWithdrawals, operationalRevision} from '../src/services/supervisorState';
import {api} from '../src/services/api';
import {
  startLiveMapSocket,
  stopLiveMapSocket,
} from '../src/services/liveMapSocket';

jest.mock('../src/config', () => ({
  WS_LIVE_MAP_URL: 'wss://example.test/ws/live-map',
}));
jest.mock('../src/services/api', () => ({api: {wsTicket: jest.fn()}}));

const pending = () => {
  let resolve;
  const promise = new Promise(done => {
    resolve = done;
  });
  return {promise, resolve};
};
const flush = async () => {
  await Promise.resolve();
  await Promise.resolve();
};
const snapshot = {
  generated_at: '2026-12-09T09:00:00Z',
  vehicle_points: [
    {
      driver_id: 'driver-a',
      vehicle_id: 'vehicle-a',
      lat: 10,
      lng: 76,
      soc: 0,
      source: 'android_app',
      recorded_at: '2026-12-09T09:00:00Z',
    },
  ],
  low_soc_zones: [],
  frequent_stop_zones: [],
  charger_points: [],
};
let sockets;
let originalWebSocket;
class TestSocket {
  constructor(url, protocols) {
    this.url = url;
    this.protocols = protocols;
    this.protocol = 'trickee.live.v1';
    this.close = jest.fn();
    sockets.push(this);
  }
  frame(value = snapshot) {
    this.onmessage?.({data: JSON.stringify({type: 'live_map', data: value})});
  }
}
const options = extras => ({
  token: 'ordinary-api-bearer',
  driverId: 'driver-a',
  onSnapshot: jest.fn(),
  onConnectionChange: jest.fn(),
  ...extras,
});

beforeEach(() => {
  jest.useFakeTimers({now: Date.parse('2026-12-09T09:00:00Z')});
  originalWebSocket = global.WebSocket;
  global.WebSocket = TestSocket;
  sockets = [];
  api.wsTicket.mockReset();
  api.wsTicket.mockResolvedValue({
    ticket: 'purpose-ticket-a',
    expires_in_seconds: 30,
  });
});
afterEach(() => {
  stopLiveMapSocket();
  global.WebSocket = originalWebSocket;
  jest.useRealTimers();
});

test('operational socket carries the purpose ticket only in offered subprotocols', async () => {
  const receiver = options();
  startLiveMapSocket(receiver);
  await flush();
  expect(sockets).toHaveLength(1);
  expect(sockets[0].url).toBe(
    'wss://example.test/ws/live-map?driver_id=driver-a',
  );
  expect(sockets[0].protocols).toEqual([
    'trickee.live.v1',
    'trickee.ticket.purpose-ticket-a',
  ]);
  expect(sockets[0].url).not.toContain('purpose-ticket');
  expect(sockets[0].protocols).not.toContain('ordinary-api-bearer');
  sockets[0].onopen?.();
  sockets[0].frame();
  expect(receiver.onSnapshot).toHaveBeenCalledWith(snapshot);
});

test('repeated poll starts coalesce a pending purpose-ticket request', async () => {
  const ticket = pending();
  api.wsTicket.mockReturnValue(ticket.promise);
  const receiver = options();
  startLiveMapSocket(receiver);
  startLiveMapSocket(receiver);
  expect(api.wsTicket).toHaveBeenCalledTimes(1);
  ticket.resolve({ticket: 'pending-ticket', expires_in_seconds: 30});
  await flush();
  expect(sockets).toHaveLength(1);
});

test('a retired ticket cannot open a socket after stop and restart with the same credentials', async () => {
  const oldTicket = pending();
  const currentTicket = pending();
  api.wsTicket
    .mockReturnValueOnce(oldTicket.promise)
    .mockReturnValueOnce(currentTicket.promise);
  startLiveMapSocket(options());
  stopLiveMapSocket();
  startLiveMapSocket(options());
  currentTicket.resolve({ticket: 'current-ticket', expires_in_seconds: 30});
  await flush();
  oldTicket.resolve({ticket: 'retired-ticket', expires_in_seconds: 30});
  await flush();
  expect(sockets).toHaveLength(1);
  expect(sockets[0].protocols).toContain('trickee.ticket.current-ticket');
});

test('a queued frame from a retired connection cannot publish into the next account', async () => {
  const previous = options();
  startLiveMapSocket(previous);
  await flush();
  const queuedMessage = sockets[0].onmessage;
  stopLiveMapSocket();
  startLiveMapSocket(options({token: 'next-account', driverId: 'driver-b'}));
  await flush();
  queuedMessage({data: JSON.stringify({type: 'live_map', data: snapshot})});
  expect(previous.onSnapshot).not.toHaveBeenCalled();
});

test('disconnect publishes withdrawal before any reconnect or new frame', async () => {
  const receiver = options();
  startLiveMapSocket(receiver);
  await flush();
  sockets[0].onopen?.();
  receiver.onConnectionChange.mockClear();
  sockets[0].onclose();
  expect(receiver.onConnectionChange).toHaveBeenCalledWith(false);
});

test('an already expired ticket never opens an operational connection', async () => {
  api.wsTicket.mockResolvedValue({
    ticket: 'expired-ticket',
    expires_in_seconds: 0,
  });
  startLiveMapSocket(options());
  await flush();
  expect(sockets).toHaveLength(0);
});

test('reconnect acquires another purpose ticket and stopping cancels the retry', async () => {
  const receiver = options();
  startLiveMapSocket(receiver);
  await flush();
  sockets[0].onclose();
  jest.advanceTimersByTime(2_000);
  await flush();
  expect(api.wsTicket).toHaveBeenCalledTimes(2);
  expect(sockets).toHaveLength(2);
  sockets[1].onclose();
  stopLiveMapSocket();
  jest.advanceTimersByTime(120_000);
  await flush();
  expect(api.wsTicket).toHaveBeenCalledTimes(2);
});

test('an unexpected selected subprotocol cannot activate the native stream', async () => {
  startLiveMapSocket(options());
  await flush();
  sockets[0].protocol = '';
  sockets[0].onopen?.();
  expect(sockets[0].close).toHaveBeenCalled();
});

test('a silent native stream withdraws after three missed full snapshots', async () => {
  const receiver = options();
  startLiveMapSocket(receiver);
  await flush();
  sockets[0].onopen?.();
  sockets[0].frame();
  receiver.onConnectionChange.mockClear();
  jest.advanceTimersByTime(15_000);
  await flush();
  expect(sockets[0].close).toHaveBeenCalled();
  expect(receiver.onConnectionChange).toHaveBeenCalledWith(false);
});


test('native fault publication and snapshot replay retire guidance exactly once per current revision', async () => {
  const seen = jest.fn();
  const unsubscribe = subscribeOperationalWithdrawals(seen);
  startLiveMapSocket(options({vehicleId: 'vehicle-a'}));
  await flush();
  sockets[0].onopen?.();
  const event = {version: 1, vehicle_id: 'vehicle-a', driver_id: 'driver-a', safety_revision: 4,
    reason: 'battery_fault_requires_review', invalidate: true};
  sockets[0].onmessage({data: JSON.stringify({type: 'operational_invalidation', data: event})});
  expect(seen).toHaveBeenCalledWith('safety_state_changed', expect.objectContaining({mode: 'fault'}), 'vehicle-a', 4);
  sockets[0].frame({...snapshot, operational_invalidations: [event]});
  expect(seen).toHaveBeenCalledTimes(1);
  expect(operationalRevision('vehicle-a')).toBe(4);
  sockets[0].onmessage({data: JSON.stringify({type: 'operational_invalidation', data: {...event, driver_id: 'foreign-driver', safety_revision: 5}})});
  expect(seen).toHaveBeenCalledTimes(1);
  unsubscribe();
});
