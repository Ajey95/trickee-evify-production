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
