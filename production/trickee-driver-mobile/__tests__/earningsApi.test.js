const {api} = require('../src/services/api');
jest.mock('react-native', () => ({Platform: {OS: 'android'}}));

test('driver earnings requests reach the deployed finance backend', async () => {
  const previousFetch = global.fetch;
  global.fetch = jest.fn(async () => ({
    ok: true,
    status: 200,
    json: async () => ({
      success: true,
      data: {assets: [], automatic_bill_collection: 'blocked'},
    }),
  }));

  try {
    await api.economicsContext('test-driver-session');
    expect(global.fetch).toHaveBeenCalledWith(
      'https://trickee-backend-397358873357.asia-south1.run.app/api/v1/mobile/finance/economics/context',
      expect.objectContaining({
        headers: expect.objectContaining({
          Authorization: 'Bearer test-driver-session',
        }),
      }),
    );
  } finally {
    global.fetch = previousFetch;
  }
});

test('charging corrections use the encoded session route and keep the command payload', async () => {
  const previousFetch = global.fetch;
  const body = {
    asset_id: 'vehicle',
    action_id: 'action-1',
    expected_revision: 0,
    mode: 'exclude',
    note: 'Private charge',
  };
  global.fetch = jest.fn(async () => ({
    ok: true,
    status: 200,
    json: async () => ({
      success: true,
      data: {session_id: 'charge/a', asset_id: 'vehicle', revision: 1},
    }),
  }));
  try {
    await api.saveEconomicsCharging('driver', 'charge/a', body);
    expect(global.fetch).toHaveBeenCalledWith(
      expect.stringContaining(
        '/api/v1/mobile/finance/economics/charging/charge%2Fa',
      ),
      expect.objectContaining({method: 'POST', body: JSON.stringify(body)}),
    );
  } finally {
    global.fetch = previousFetch;
  }
});
