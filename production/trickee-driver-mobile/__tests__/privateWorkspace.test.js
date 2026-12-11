import React from 'react';
import {act, create} from 'react-test-renderer';
import {usePrivateWorkspace} from '@trickee/driver-product/usePrivateWorkspace';
import {useRead, ClientContext} from '@trickee/driver-product/ui';

const owner = {
  id: 'owner-a',
  role: 'driver',
  driver_id: 'driver-a',
  is_active: true,
};
let result, tree, asset, reads, facts;
const originalFetch = global.fetch;
const flush = async () => {
  await act(async () => {
    await Promise.resolve();
  });
};
function Records() {
  const record = useRead('/mobile/finance/economics/context');
  facts = record.data;
  return null;
}
function Workspace(props) {
  result = usePrivateWorkspace({
    base: 'https://example.test/api/v1',
    user: owner,
    reauthorizing: false,
    readOnly: false,
    credentialCurrent: () => true,
    exportCsv: () => {},
    ...props,
  });
  return result.everReady.current && result.phase !== 'blocked' ? (
    <ClientContext.Provider value={result.client}>
      <Records />
    </ClientContext.Provider>
  ) : null;
}
beforeEach(() => {
  asset = 'asset-a';
  reads = 0;
  facts = null;
  global.fetch = jest.fn(async url => ({
    ok: true,
    status: 200,
    json: async () => ({
      success: true,
      data: url.endsWith('/auth/me')
        ? owner
        : (reads++,
          {
            assets: [
              {
                id: asset,
                partner_id: 'partner-a',
                timezone: 'Asia/Kolkata',
                can_write: true,
              },
            ],
          }),
    }),
  }));
});
afterEach(() => {
  if (tree) act(() => tree.unmount());
  tree = null;
  global.fetch = originalFetch;
});
test('native reconnect retains the same uncertain command while withholding its old facts', async () => {
  await act(async () => {
    tree = create(<Workspace token="before" available />);
  });
  await flush();
  expect(result.phase).toBe('ready');
  expect(facts.assets[0].id).toBe('asset-a');
  const body = {revision: 4, amount: '120.00'};
  let ticket;
  act(() => {
    ticket = result.commands.begin('declare', 'asset-a', body);
    result.commands.finish(ticket, 'uncertain');
  });
  await act(async () => {
    tree.update(<Workspace token="before" available={false} />);
  });
  expect(result.phase).toBe('checking');
  expect(result.client.current()).toBe(false);
  await expect(
    result.client.request('/must-not-send', 'POST', body),
  ).rejects.toThrow();
  await act(async () => {
    tree.update(<Workspace token="after" available />);
  });
  await flush();
  expect(result.phase).toBe('ready');
  expect(result.retained).toBe(true);
  act(() => {
    expect(result.commands.begin('declare', 'asset-a', body)).toBe(ticket);
  });
  expect(() =>
    result.commands.begin('declare', 'asset-a', {...body, amount: '130.00'}),
  ).toThrow();
  expect(reads).toBeGreaterThanOrEqual(2);
});
test('changed assignment during native reauthorization clears the pending command and blocks the workspace', async () => {
  await act(async () => {
    tree = create(<Workspace token="before" available />);
  });
  await flush();
  act(() => {
    const ticket = result.commands.begin('declare', 'asset-a', {revision: 4});
    result.commands.finish(ticket, 'uncertain');
  });
  await act(async () => {
    tree.update(<Workspace token="before" available={false} />);
  });
  asset = 'asset-b';
  await act(async () => {
    tree.update(<Workspace token="after" available />);
  });
  await flush();
  expect(result.phase).toBe('blocked');
  expect(result.commands.entries.size).toBe(0);
  expect(result.client.current()).toBe(false);
});
