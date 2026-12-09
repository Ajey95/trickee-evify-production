import React from 'react';
import {TextInput} from 'react-native';
import {act, create} from 'react-test-renderer';
import ProductScreen from '../src/screens/detail/ProductScreen';
let mockNetwork;
const mockOwner = {id: 'owner-a', role: 'driver', driver_id: 'driver-a'};
const mockKey = {};
jest.mock('../src/context/AuthContext', () => ({
  useAuth: () => ({
    user: mockOwner,
    token: 'access-a',
    sessionKey: mockKey,
    isCurrentSession: key => key === mockKey,
  }),
}));
jest.mock('@react-navigation/native', () => ({useIsFocused: () => true}));
jest.mock('@react-native-community/netinfo', () => ({
  addEventListener: callback => {
    mockNetwork = callback;
    callback({isConnected: true, isInternetReachable: true});
    return () => {};
  },
}));
jest.mock('../src/components/DetailHeader', () => () => null);
jest.mock('../src/config', () => ({
  API_BASE_URL: 'https://example.test/api/v1',
}));
jest.mock('react-native', () => {
  const native = jest.requireActual('react-native');
  return new Proxy(native, {
    get: (target, key) =>
      key === 'AppState'
        ? {currentState: 'active', addEventListener: () => ({remove: () => {}})}
        : Reflect.get(target, key),
  });
});
jest.mock('@trickee/driver-product/Driver', () => ({
  DriverProduct: () => {
    const {useRead} = require('@trickee/driver-product/ui');
    const read = useRead('/mobile/finance/economics/context');
    // Just as the real asset/period selector, removing a permitted read unmounts
    // the controlled form. Exercise that behavior through the native wrapper.
    return read.data ? <MockDraft /> : null;
  },
}));
function MockDraft() {
  const {useUI} = require('@trickee/driver-product/ui');
  const {Field} = useUI();
  const [draft, edit] = React.useState('');
  return <Field label="Private cash draft" value={draft} onChange={edit} />;
}
let tree;
const originalFetch = global.fetch;
afterEach(() => {
  if (tree) act(() => tree.unmount());
  tree = null;
  global.fetch = originalFetch;
});
test('the native hidden tree preserves controlled form state until same-scope reconnect completes', async () => {
  global.fetch = jest.fn(async url => ({
    ok: true,
    status: 200,
    json: async () => ({
      success: true,
      data: url.endsWith('/auth/me')
        ? mockOwner
        : {
            assets: [
              {
                id: 'asset-a',
                partner_id: 'partner-a',
                timezone: 'Asia/Kolkata',
                can_write: true,
              },
            ],
          },
    }),
  }));
  await act(async () => {
    tree = create(<ProductScreen route={{name: 'WorkPlan'}} />);
  });
  const input = () => tree.root.findByType(TextInput);
  act(() => input().props.onChangeText('42'));
  expect(input().props.value).toBe('42');
  await act(async () => {
    mockNetwork({isConnected: false, isInternetReachable: false});
  });
  await act(async () => {
    mockNetwork({isConnected: true, isInternetReachable: true});
  });
  expect(input().props.value).toBe('42');
  expect(JSON.stringify(tree.toJSON())).toContain('Retained draft from');
});
