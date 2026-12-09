import {NativeModules} from 'react-native';

export async function saveReport(csv: string, filename: string, current: () => boolean, refresh?:()=>Promise<string>) {
  if (!current()) return false;
  const module = NativeModules.TrickeeReportModule;
  if (!module) throw new Error('Install the updated Android build to save CSV reports.');
  const uri = await module.chooseCsv(filename);
  // Choosing a destination can outlive an account switch or consent check.
  if (!uri) return false;
  if (refresh) {
    // The system picker backgrounds Android; allow the same workspace to reauthorize.
    const until=Date.now()+5000;
    while (!current() && Date.now()<until) await new Promise<void>(resolve=>setTimeout(resolve,100));
    if (!current()) return false;
    csv=await refresh();
  }
  if (!current()) return false;
  await module.writeCsv(uri, csv);
  return true;
}
