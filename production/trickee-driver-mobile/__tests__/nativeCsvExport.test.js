import React from 'react';
import {NativeModules, TouchableOpacity} from 'react-native';
import {act, create} from 'react-test-renderer';
import ProductScreen from '../src/screens/detail/ProductScreen';

let mockSession;
jest.mock('../src/context/AuthContext', () => ({
  useAuth: () => mockSession,
}));
jest.mock('@react-navigation/native', () => ({useIsFocused: () => true}));
jest.mock('@react-native-community/netinfo', () => ({
  addEventListener: callback => {
    callback({isConnected: true, isInternetReachable: true});
    return () => {};
  },
}));
jest.mock('react-native', () => {
  const native = jest.requireActual('react-native');
  const appState = {
    currentState: 'active',
    addEventListener: () => ({remove: () => {}}),
  };
  return new Proxy(native, {
    get: (target, key) =>
      key === 'AppState' ? appState : Reflect.get(target, key),
  });
});
jest.mock('../src/components/DetailHeader', () => () => null);
jest.mock('../src/config', () => ({
  API_BASE_URL: 'https://example.test/api/v1',
}));
// Keep the native callback, private adapter and actual shared export component;
// the unrelated programme forms do not participate in a platform share result.
jest.mock('@trickee/driver-product/Driver', () => ({
  DriverProduct: () => {
    const {Export} = require('@trickee/driver-product/Sharing');
    return <Export path="/mobile/programmes/carbon/export?asset_id=asset-a" />;
  },
}));

const csv = 'month,kg_co2\n2026-12,-1.25\n';
const deferred = () => {
  let resolve;
  let reject;
  const promise = new Promise((done, fail) => {
    resolve = done;
    reject = fail;
  });
  return {promise, resolve, reject};
};
let view;
let originalFetch;
let sharing;
const exportButton = () =>
  view.root
    .findAllByType(TouchableOpacity)
    .find(
      node => node.props.accessibilityLabel === 'Export monthly carbon CSV',
    );
const pageText = () => JSON.stringify(view.toJSON());
const press = async () => {
  await act(async () => {
    exportButton().props.onPress();
  });
};
beforeEach(() => {
  const sessionKey = {};
  mockSession = {
    token: 'account-a-token',
    user: {id: 'account-a', role: 'driver'},
    sessionKey,
    isCurrentSession: key => key === mockSession.sessionKey,
  };
  originalFetch = global.fetch;
  global.fetch = jest.fn(async url =>
    url.endsWith('/auth/me')
      ? {
          ok: true,
          status: 200,
          json: async () => ({success: true, data: mockSession.user}),
        }
      : {
          ok: true,
          status: 200,
          headers: {get: name => (name === 'content-type' ? 'text/csv' : null)},
          text: async () => csv,
        },
  );
  NativeModules.TrickeeReportModule = {chooseCsv: jest.fn(), writeCsv: jest.fn(async () => true)};
  sharing = NativeModules.TrickeeReportModule.chooseCsv;
});
afterEach(() => {
  if (view) {
    act(() => view.unmount());
  }
  view = null;
  global.fetch = originalFetch;
});
const mount = async () => {
  await act(async () => {
    view = create(<ProductScreen route={{name: 'Programmes'}} />);
  });
};

test('native export remains busy until the document picker settles', async () => {
  const result = deferred();
  sharing.mockReturnValue(result.promise);
  await mount();
  await press();
  expect(exportButton().props.disabled).toBe(true);
  await act(async () => {
    result.resolve('content://chosen');
  });
  expect(exportButton().props.disabled).toBe(false);
  expect(sharing).toHaveBeenCalledWith('trickee-monthly-carbon.csv');
  expect(NativeModules.TrickeeReportModule.writeCsv).toHaveBeenCalledWith('content://chosen', csv);
});

test('an asynchronous native share rejection appears in the existing export status', async () => {
  const result = deferred();
  // Keep the test renderer mounted to inspect feedback on the broken base,
  // where the native callback currently discards this promise altogether.
  result.promise.catch(() => {});
  sharing.mockReturnValue(result.promise);
  await mount();
  await press();
  await act(async () => {
    result.reject(new Error('The sharing app is unavailable.'));
  });
  expect(pageText()).toContain('The sharing app is unavailable.');
  expect(exportButton().props.disabled).toBe(false);
});

test.each(['content://chosen', null])(
  'successful or dismissed share action %s leaves no export error',
  async action => {
    sharing.mockResolvedValue(action);
    await mount();
    await press();
    expect(sharing).toHaveBeenCalledTimes(1);
    expect(pageText()).not.toContain('unavailable');
    expect(exportButton().props.disabled).toBe(false);
  },
);

test('an old account CSV response cannot open the next account share sheet', async () => {
  const response = deferred();
  const normalFetch = global.fetch.getMockImplementation();
  global.fetch.mockImplementation(url =>
    url.endsWith('/auth/me') ? normalFetch(url) : response.promise,
  );
  sharing.mockResolvedValue('content://chosen');
  await mount();
  await press();
  mockSession = {
    ...mockSession,
    token: 'account-b-token',
    user: {id: 'account-b', role: 'driver'},
    sessionKey: {},
  };
  await act(async () => {
    view.update(<ProductScreen route={{name: 'Programmes'}} />);
    response.resolve({
      ok: true,
      status: 200,
      headers: {get: () => 'text/csv'},
      text: async () => csv,
    });
  });
  expect(sharing).not.toHaveBeenCalled();
});
