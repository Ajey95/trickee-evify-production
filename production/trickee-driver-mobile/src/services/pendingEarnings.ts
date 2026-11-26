import AsyncStorage from '@react-native-async-storage/async-storage';
import {api,ApiError} from './api';
const KEY='trickee.pendingFinanceEarnings.v1';
export type PendingEarnings={sessionId:string;asset_id:string;ride_id:string;gross?:string;payout?:string;currency:string;source_reference:string};
let draining=false;
export async function queueEarnings(ownerId:string,entry:PendingEarnings){
  const storageKey=KEY+":"+ownerId;
  const rows:PendingEarnings[]=JSON.parse((await AsyncStorage.getItem(storageKey))||'[]');
  const next=rows.filter(r=>!(r.sessionId===entry.sessionId&&r.asset_id===entry.asset_id));next.push(entry);
  await AsyncStorage.setItem(storageKey,JSON.stringify(next));
}
export async function flushEarnings(token:string,ownerId:string){
  const storageKey=KEY+":"+ownerId;
  if(draining)return;draining=true;
  try{
    const rows:PendingEarnings[]=JSON.parse((await AsyncStorage.getItem(storageKey))||'[]');
    for(const entry of rows){
      try{
        const {sessionId,...body}=entry;await api.submitTripEarnings(token,sessionId,body);
        const latest:PendingEarnings[]=JSON.parse((await AsyncStorage.getItem(storageKey))||'[]');
        await AsyncStorage.setItem(storageKey,JSON.stringify(latest.filter(r=>JSON.stringify(r)!==JSON.stringify(entry))));
      }catch(error){
        // Keep failed submissions for a later authenticated retry; no silent amount loss.
        if(error instanceof ApiError)throw error;
        throw new Error('Earnings saved on this device; waiting for connectivity.');
      }
    }
  }finally{draining=false;}
}
