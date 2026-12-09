import {NativeModules} from 'react-native';
import {saveReport} from '../src/services/saveReport';

beforeEach(() => {
  NativeModules.TrickeeReportModule = {chooseCsv: jest.fn(async () => 'content://chosen'), writeCsv: jest.fn(async () => true)};
});
test('CSV is written to the chosen document only while the account scope is current', async () => {
  const module = NativeModules.TrickeeReportModule;
  expect(await saveReport('value\n-2\n', 'report.csv', () => true)).toBe(true);
  expect(module.writeCsv).toHaveBeenCalledWith('content://chosen', 'value\n-2\n');
  module.writeCsv.mockClear();
  let current = true;
  module.chooseCsv.mockImplementation(async () => { current = false; return 'content://chosen'; });
  expect(await saveReport('private', 'report.csv', () => current)).toBe(false);
  expect(module.writeCsv).not.toHaveBeenCalled();
});
test('cancelling the picker never writes a report', async () => {
  NativeModules.TrickeeReportModule.chooseCsv.mockResolvedValue(null);
  expect(await saveReport('private', 'report.csv', () => true)).toBe(false);
  expect(NativeModules.TrickeeReportModule.writeCsv).not.toHaveBeenCalled();
});


test('picker completion re-fetches the report and stops on revoked access', async () => {
  const refresh=jest.fn(async()=> 'fresh');
  expect(await saveReport('old','report.csv',()=>true,refresh)).toBe(true);
  expect(NativeModules.TrickeeReportModule.writeCsv).toHaveBeenLastCalledWith('content://chosen','fresh');
  NativeModules.TrickeeReportModule.writeCsv.mockClear();
  await expect(saveReport('old','report.csv',()=>true,async()=>{throw new Error('Access revoked');})).rejects.toThrow('Access revoked');
  expect(NativeModules.TrickeeReportModule.writeCsv).not.toHaveBeenCalled();
});
