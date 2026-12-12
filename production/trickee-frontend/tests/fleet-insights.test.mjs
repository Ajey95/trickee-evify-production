import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import ts from 'typescript';
const exports={};new Function('exports',ts.transpileModule(readFileSync(new URL('../fleet-release/lib/fleet-insights.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText)(exports);
const trip={reference:'trip-1',km:'10',moving_minutes:20,starting_battery_kwh:'3',ending_battery_kwh:'2',origin:{latitude:10,longitude:76,name:'A'},destination:{latitude:10.1,longitude:76.1,name:'B'}};
const work={date:'2026-12-05',trip_count:1,payout:'200',operating_net:'170',charging_cash:'30',trips:[trip],charges:[{cost:'30',kwh:'2',duration_minutes:20,starting_battery_kwh:1,ending_battery_kwh:3}],battery_ledger:{usable_kwh:'8.4'}};
const source={vehicle_id:'v1',source_vehicle:'one',days:[work,{...work,date:'2026-12-06',trips:[],charges:[],trip_count:0}],totals:{payout:'200',operating_net:'170',charging_cash:'30',aligned_km:'10'}};
const vehicle={id:'v1',vehicle_code:'one',latest:{soc:35},latest_dynamic_range_km:28,latest_driver:{style_label:'Smooth'},dataset_quality:source};
const data={start:'2026-12-05',end:'2026-12-06',vehicles:[source],totals:source.totals};
test('battery questions get range guidance and ask for missing distance, not a payout dump',()=>{
 const answer=exports.answerFromLedger(data,vehicle,'Can I reach my next stop?');
 assert.match(answer.answer,/distance|destination/i);assert.match(answer.answer,/28/);assert.doesNotMatch(answer.answer,/payout|operating earnings/i);
 const short=exports.answerFromLedger(data,vehicle,'Can I drive 5 km with this battery?');
 assert.match(short.answer,/5 km/);assert.notEqual(short.answer,answer.answer);
});
test('financial questions return ledger amounts for the selected period',()=>{
 const answer=exports.answerFromLedger(data,vehicle,'What was my payout?');assert.match(answer.answer,/200/);assert.match(answer.answer,/2026-12-05/);
 const charging=exports.answerFromLedger(data,vehicle,'What was my charging cost?');assert.match(charging.answer,/charging purchases/);assert.doesNotMatch(charging.answer,/What is the destination/);
});
test('decision example uses the selected vehicle and last working day, including zero coordinates',()=>{
 const other={...source,vehicle_id:'v2',source_vehicle:'two',days:[{...work,trips:[{...trip,reference:'trip-2',origin:{latitude:0,longitude:0}}]}]};
 const order=exports.makeSeedOrder({...data,vehicles:[source,other]},'v2');assert.equal(order.orderId,'trip-2');assert.equal(order.pickupLat,'0');assert.equal(exports.makeSeedOrder(data,'v1').orderId,'trip-1');
 assert.equal(exports.makeSeedOrder({...data,vehicles:[{...source,days:[{...work,trips:[trip,{...trip,reference:'last-trip'}]}]}]},'v1').orderId,'last-trip');
});
test('report marks aggregate by day and speed bands without losing charging or trip counts',()=>{
 const days=Array.from({length:20},()=>({...work,vehicle_id:'v1'}));const charges=Array.from({length:40},(_,i)=>({created_at:'2026-12-05T12:00',cost:i+1}));
 const report=exports.summarizeReportMarks(days,charges);assert.equal(report.daily_activity.length,1);assert.equal(report.daily_activity[0].charging_sessions,40);assert.equal(report.daily_activity[0].trips,20);assert.ok(report.speed_energy.length<=30);assert.equal(report.speed_energy.reduce((n,r)=>n+r.samples,0),20);assert.equal(report.energy_distribution.reduce((n,r)=>n+r.trips,0),20);
});
test('unsupported benefit summaries are withheld and no browser impact calculator remains',()=>{
 assert.equal(exports.modelledImpactRows,undefined);
 const workspace=readFileSync(new URL('../fleet-release/lib/fleet-workspace.ts',import.meta.url),'utf8');assert.doesNotMatch(workspace,/evidenceActivity\?backendRead\(`\/fleet\/dataset\/(?:impact|charts)/);
 const answer=exports.answerFromLedger(data,vehicle,'What is my useful charging and time saved?');assert.match(answer.answer,/unavailable without recorded intervention outcomes/);assert.doesNotMatch(answer.answer,/170|30 minutes saved/);
});
