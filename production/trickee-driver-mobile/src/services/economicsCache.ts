import AsyncStorage from '@react-native-async-storage/async-storage';
import {api, ApiError} from './api';
import type {DriverFinanceAsset, EconomicsData} from './economicsTypes';
const cacheKey = (user: string, key: string) =>
  `trickee.finance.view.v1:${user}:${key}`;
async function cached<T>(
  user: string,
  key: string,
  load: () => Promise<T>,
): Promise<{data: T; cached: boolean}> {
  try {
    const data = await load();
    await AsyncStorage.setItem(cacheKey(user, key), JSON.stringify(data));
    return {data, cached: false};
  } catch (error) {
    if (
      !(error instanceof ApiError) ||
      !(error.status === 0 || error.status >= 500)
    )
      throw error;
    const raw = await AsyncStorage.getItem(cacheKey(user, key));
    if (!raw) throw error;
    try {
      return {data: JSON.parse(raw) as T, cached: true};
    } catch {
      throw error;
    }
  }
}
export const loadEconomicsContext = (user: string, token: string) =>
  cached<{assets: DriverFinanceAsset[]; automatic_bill_collection: string}>(
    user,
    'context',
    () => api.economicsContext(token),
  );
export const loadEconomicsDay = (
  user: string,
  token: string,
  asset: string,
  day: string,
  endDay = day,
) =>
  cached<EconomicsData>(user, `${asset}:${day}:${endDay}`, () =>
    api.economicsDaily(token, asset, day, endDay),
  );
