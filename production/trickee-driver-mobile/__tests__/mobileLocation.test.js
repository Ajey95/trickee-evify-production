import Geolocation from 'react-native-geolocation-service';
import {
  getCurrentLocation,
  locationPayloadFor,
} from '../src/services/mobileLocation';

jest.mock('react-native-geolocation-service', () => ({
  getCurrentPosition: jest.fn(),
}));
jest.mock('../src/services/offlineQueue', () => ({enqueueLocation: jest.fn()}));
jest.mock('../src/services/api', () => ({api: {}}));

test('a cached Android position keeps its native capture time in the location payload', async () => {
  Geolocation.getCurrentPosition.mockImplementationOnce(success =>
    success({
      timestamp: Date.parse('2026-12-07T10:00:00Z'),
      coords: {latitude: 9.97, longitude: 76.28, accuracy: 15},
    }),
  );
  const position = await getCurrentLocation();
  expect(locationPayloadFor(position, {vehicle: {id: 'car-a'}})).toMatchObject({
    lat: 9.97,
    lng: 76.28,
    captured_at: '2026-12-07T10:00:00.000Z',
  });
});
