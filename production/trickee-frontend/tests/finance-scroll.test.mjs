import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import React,{act} from 'react';
import {JSDOM} from 'jsdom';
import ts from 'typescript';
const dom=new JSDOM('<html><body></body></html>',{url:'https://finance.example/finance'});
globalThis.window=dom.window;globalThis.document=dom.window.document;globalThis.IS_REACT_ACT_ENVIRONMENT=true;
Object.defineProperty(globalThis,'navigator',{value:dom.window.navigator,configurable:true});
const {render,cleanup,fireEvent}=await import('@testing-library/react');test.afterEach(cleanup);test.after(()=>dom.window.close());
const Link=({children,...props})=>React.createElement('a',props,children);
const None=()=>null;const children=({children})=>React.createElement('div',null,children);
const times=Array.from({length:42},(_,i)=>new Date(Date.UTC(2026,9,26+i)).toISOString().slice(0,10));
const accounts=Array.from({length:20},(_,i)=>({asset_id:'a'+i,vehicle_ref:'V'+i,customer:'Account '+i,account_ref:'ACCOUNT-'+i,model:'Model',oem:'piaggio',status:'overdue',overdue_balance:'100',balance:'100',due_date:'2026-12-01',currency:'INR',work:{distance_km:42,payout:420,costs:42,net:378},days:times.map(date=>({date,km:'1',payout:'10',cost:'1',summary:{trip_count:1,gross:'11',fees:'1',charging_cash:'0',other_cost:'1',operating_net:'9'}}))}));
const data={demo:true,total_accounts:20,accounts,currency:'INR',month:'2026-12-01',has_statement:true,summary:{overdue:'2000',due_today:'0',due_soon:'0',collected:'100'},summary_counts:{overdue:20,due_today:0,due_soon:0,collected:1},counts:{overdue:20},ageing:[],daily:[]};
const history={total_assets:20,scope_fingerprint:'scope',assets:accounts.map(a=>({id:a.asset_id,external_asset_id:a.vehicle_ref,profile:{variant:'Model'},distance_km:42,fields:{},issues:[],daily:times.map(date=>({date,distance_km:1}))})),oems:[{key:'piaggio',vehicle_count:20,attention_count:0}]};
function harness(){let scope={partnerId:'mine',start:times[0],end:times.at(-1),query:'partner_id=mine',revision:0};let providerHistory=null;const mods={react:React,'next/link':{__esModule:true,default:Link},'next/navigation':{useSearchParams:()=>new URLSearchParams()},'./FinanceWorkspace':{useFinance:()=>scope},'@/hooks/useFinanceRead':{useFinanceRead:path=>({data:path.startsWith('/finance/dealer?')?data:providerHistory,error:''})},'@/hooks/useFinanceView':{useFinanceView:()=>React.useState('Collections')},'@/lib/api':{downloadAuthenticated(){}},'@/lib/chart-window':{chartBounds:n=>({start:0,end:n-1,count:n}),zoomChart:()=>null},recharts:new Proxy({},{get:()=>children}),'lucide-react':new Proxy({},{get:()=>None}),'./DealerAnalytics':{ActivityCharts:None,QualityCharts:None},'./DailyEarnings':{},'./RecordedVehicle':{},'./LoanEstimate':{},'./FinanceOutlook':{},'./InsuranceEstimate':{},'./RecordedInsurance':{},'./SocEnergyPlanning':{},'./WorkdayCharts':{},'./EmiCashExplanation':{CalculationInfo:children},'@/components/product/PartnerPage':{__esModule:true,default:None}};
 const cache={};function load(file){if(cache[file])return cache[file];const exports={};cache[file]=exports;const js=ts.transpileModule(readFileSync(new URL('../'+file,import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.React,target:ts.ScriptTarget.ES2022,esModuleInterop:true}}).outputText;new Function('require','exports','React',js)(name=>{if(name==='@/lib/archetype-label')return load('lib/archetype-label.ts');if(name==='./dealer'||name==='@/components/finance/dealer')return load('components/finance/dealer.tsx');if(name==='@/components/finance/FinanceWorkspace')return mods['./FinanceWorkspace'];return mods[name]||{};},exports,React);return exports;}
 return {load,mods,setHistory:value=>{providerHistory=value},setScope:value=>{scope={...scope,...value}}};}

test('summary and OEM cards prioritise account counts while retaining every amount',async()=>{
 const h=harness();h.setHistory(history);const Page=h.load('components/finance/DealerPage.tsx').DealerPage;let ui;await act(async()=>{ui=render(React.createElement(Page));});
 const cards=ui.container.querySelectorAll('.f-account-metrics .f-metric');assert.equal(cards.length,4);assert.equal(cards[0].querySelector('strong').textContent,'20 accounts');assert.match(cards[0].querySelector('small').textContent,/2,000/);assert.equal(cards[1].querySelector('strong').textContent,'0 accounts');assert.equal(cards[3].querySelector('strong').textContent,'1 account');assert.equal(ui.container.querySelector('.f-oem-balance strong').textContent,'20');assert.match(ui.container.querySelector('.f-oem-top small').textContent,/2,000/);
});

test('accounts and earnings expose all filtered rows without pagination',async()=>{
 const h=harness();const Lists=h.load('components/finance/DealerLists.tsx');let ui;await act(async()=>{ui=render(React.createElement(Lists.DealerAccounts));});assert.equal(ui.container.querySelectorAll('tbody tr').length,20);assert.equal(ui.queryByRole('button',{name:'Next',exact:true}),null);await act(async()=>fireEvent.change(ui.getByLabelText('Search accounts'),{target:{value:'ACCOUNT-19'}}));assert.equal(ui.container.querySelectorAll('tbody tr').length,1);assert.match(ui.container.textContent,/Account 19/);cleanup();
 await act(async()=>{ui=render(React.createElement(Lists.DealerEarnings));});assert.equal(ui.container.querySelectorAll('table')[0].querySelectorAll('tbody tr').length,42);await act(async()=>fireEvent.click(ui.getAllByRole('button',{name:'View accounts →'})[0]));assert.equal(ui.container.querySelectorAll('table')[1].querySelectorAll('tbody tr').length,20);assert.equal(ui.queryByRole('button',{name:'Next',exact:true}),null);
});

test('activity and graph value tables retain every date and source row',async()=>{
 const h=harness();const Heat=h.load('components/finance/DealerAnalytics.tsx').ActivityHeatmap;let ui;await act(async()=>{ui=render(React.createElement(Heat,{history}));});assert.equal(ui.container.querySelectorAll('thead th').length,44);assert.equal(ui.container.querySelectorAll('tbody tr').length,20);assert.equal(ui.queryByRole('button',{name:'Next',exact:true}),null);cleanup();
 const Chart=h.load('components/finance/dealer.tsx').DataChart;await act(async()=>{ui=render(React.createElement(Chart,{title:'Forty-two days',data:times.map(label=>({label,value:0}))}));});const details=ui.getByText('View values').closest('details');await act(async()=>{details.open=true;fireEvent(details,new dom.window.Event('toggle'));});assert.equal(ui.container.querySelectorAll('tbody tr').length,42);assert.equal(ui.queryByRole('button',{name:'Next',exact:true}),null);
});

test('recorded insurance scroll appends without duplicate requests, retries and clears old company data',async()=>{
 const h=harness();const calls=[];let fail=true;h.mods['@/lib/finance-api']={financeApi:{recommendations:async(partner,start,end,page)=>{calls.push([partner,page]);if(page===2&&fail)throw Error('Retry this request');return Array.from({length:page===1?25:5},(_,i)=>({id:partner+'-'+((page-1)*25+i),label:partner+'-'+((page-1)*25+i),assessment:{state:'review',currency:'INR',proposed_premium:0}}));}}};
 const Queue=h.load('components/finance/RecordedInsurance.tsx').RecordedInsuranceQueue;let ui;await act(async()=>{ui=render(React.createElement(Queue));});assert.equal(ui.container.querySelectorAll('tbody tr').length,25);const frame=ui.getByRole('region',{name:'Recorded insurance reviews table'});Object.defineProperties(frame,{scrollHeight:{value:1000,configurable:true},clientHeight:{value:300,configurable:true},scrollTop:{value:700,writable:true,configurable:true}});await act(async()=>{fireEvent.scroll(frame);fireEvent.scroll(frame);});assert.deepEqual(calls,[['mine',1],['mine',2]]);assert.equal(ui.container.querySelectorAll('tbody tr').length,25);assert.ok(ui.getByRole('alert'));fail=false;await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Retry loading reviews'})));assert.equal(ui.container.querySelectorAll('tbody tr').length,30);h.setScope({revision:1});await act(async()=>ui.rerender(React.createElement(Queue)));assert.equal(ui.container.querySelectorAll('tbody tr').length,30);assert.equal(ui.getByRole('region',{name:'Recorded insurance reviews table'}),frame);h.setScope({partnerId:'new-company'});await act(async()=>ui.rerender(React.createElement(Queue)));assert.equal(ui.container.querySelectorAll('tbody tr').length,25);assert.ok(!ui.container.textContent.includes('mine-'));assert.equal(ui.queryByRole('button',{name:'Next',exact:true}),null);
});

test('charging cost cards render in scroll batches while preserving edit actions',async()=>{
 const h=harness();h.mods['./CostExplanation']={CostCard:children};const Reports=h.load('components/charging/ChargingCosts.tsx').ReportList;const items=Array.from({length:24},(_,i)=>({session_id:'charge-'+i,local_date:'2026-12-06',location:{station_name:'Location '+i},amount:0,currency:'INR',duration_minutes:10,can_edit:true}));let edited;let ui;await act(async()=>{ui=render(React.createElement(Reports,{items,driver:true,onEdit:r=>{edited=r.session_id}}));});assert.equal(ui.getAllByRole('button',{name:'Add cost / bill to this stop'}).length,8);const frame=ui.getByRole('region',{name:'Charging cost records'});await act(async()=>fireEvent.scroll(frame));await act(async()=>fireEvent.scroll(frame));assert.equal(ui.getAllByRole('button',{name:'Add cost / bill to this stop'}).length,24);await act(async()=>fireEvent.click(ui.getAllByRole('button',{name:'Add cost / bill to this stop'}).at(-1)));assert.equal(edited,'charge-23');assert.equal(ui.queryByRole('button',{name:'Next',exact:true}),null);
});

test('legacy portfolio scroll appends pages, retries and preserves visible rows during refresh',async()=>{
 const h=harness();const calls=[];let fail=true;h.mods['./FinanceWorkspace'].panelClass='f-card';h.mods['./FinanceWorkspace'].EmptyChart=None;
 h.mods['@/lib/finance-api']={financeApi:{portfolio:async(partner,start,end,page)=>{calls.push([partner,page]);if(page===2&&fail)throw Error('Temporary asset read failure');return {assets:Array.from({length:page===1?25:5},(_,i)=>({id:partner+'-'+((page-1)*25+i),label:partner+'-'+((page-1)*25+i),source:'provider',archetype:{display_name:'EV'},metrics:{monthly_km:{value:1}},quality:{sample_count:1,last_reading:null},driver_verified:false})),total:30,page,page_size:25,metric_count:20,source_blocker:'No payout source configured'};}}};
 const Page=h.load('components/finance/LegacyPortfolio.tsx').default;let ui;await act(async()=>{ui=render(React.createElement(Page));});assert.equal(ui.container.querySelectorAll('tbody tr').length,25);const frame=ui.getByRole('region',{name:'Financed portfolio assets'});Object.defineProperties(frame,{scrollHeight:{value:1000,configurable:true},clientHeight:{value:300,configurable:true},scrollTop:{value:700,writable:true,configurable:true}});
 await act(async()=>{fireEvent.scroll(frame);fireEvent.scroll(frame);});assert.deepEqual(calls,[['mine',1],['mine',2]]);assert.equal(ui.container.querySelectorAll('tbody tr').length,25);assert.ok(ui.getByRole('alert'));fail=false;await act(async()=>fireEvent.click(ui.getByRole('button',{name:'Retry loading assets'})));assert.equal(ui.container.querySelectorAll('tbody tr').length,30);h.setScope({revision:1});await act(async()=>ui.rerender(React.createElement(Page)));assert.equal(ui.getByRole('region',{name:'Financed portfolio assets'}),frame);assert.equal(ui.container.querySelectorAll('tbody tr').length,30);assert.equal(ui.queryByRole('button',{name:'Next',exact:true}),null);assert.equal(ui.queryByRole('button',{name:'Previous',exact:true}),null);
});

test('legacy portfolio discards a pending previous-company response',async()=>{
 const h=harness();let finish;h.mods['./FinanceWorkspace'].panelClass='f-card';h.mods['./FinanceWorkspace'].EmptyChart=None;h.mods['@/lib/finance-api']={financeApi:{portfolio:async(partner)=>partner==='mine'?new Promise(resolve=>{finish=()=>resolve({assets:[{id:'PRIVATE-OLD-ASSET'}],total:1,page:1,page_size:25});}):{assets:[],total:0,page:1,page_size:25,source_blocker:'No records',metric_count:20}}};const Page=h.load('components/finance/LegacyPortfolio.tsx').default;let ui;await act(async()=>{ui=render(React.createElement(Page));});h.setScope({partnerId:'other'});await act(async()=>ui.rerender(React.createElement(Page)));await act(async()=>finish());assert.ok(!ui.container.textContent.includes('PRIVATE-OLD-ASSET'));assert.match(ui.container.textContent,/0 of 0 assets loaded/);
});


test('workday totals include overnight stops and stay visible through a refresh', async () => {
 const h=harness();
 let resolve;
 h.mods['@/lib/finance-api']={financeRead:()=>new Promise(done=>{resolve=done})};
 h.mods['@/hooks/useFinanceRead']=h.load('hooks/useFinanceRead.ts');
 const Chart=h.load('components/finance/WorkdayCharts.tsx').AccountWorkdayCharts;
 const account={asset_id:'vehicle',days:times.slice(0,2).map(date=>({date,detail_available:true}))};
 const view=()=>React.createElement(Chart,{account});
 const ui=render(view());
 const stop=(time,duration_minutes)=>({time,duration_minutes,costing:{inputs:{charger_type:'DC'}},starting_battery_kwh:2,ending_battery_kwh:4});
 const detail={date:times[1],battery_ledger:{usable_kwh:10},trips:[],charging:[stop('08:58',39),stop('23:50',20)]};
 await act(async()=>resolve(detail));
 const title=ui.getByText('2 charging stops · 59 min total');
 assert.match(ui.container.textContent,/08:58–09:37 · DC • 23:50–00:10 next day · DC/);
 h.setScope({revision:1});
 ui.rerender(view());
 assert.ok(title.isConnected);
 await act(async()=>resolve({...detail}));
 assert.ok(title.isConnected);
 fireEvent.change(ui.getByRole('combobox'),{target:{value:times[0]}});
 assert.equal(title.isConnected,false);
 await act(async()=>resolve({...detail,date:times[0],charging:[]}));
 assert.ok(ui.getByText('0 charging stops · 0 min total'));
});

test('overdue bars show only accounts in the selected interval',()=>{
 const h=harness();
 const Chart=h.load('components/finance/DealerPage.tsx').CollectionsCharts;
 const accounts=[7,8,30,31].map(days=>({vehicle:'EV'+days,asset_id:String(days),days_past_due:days,status:'overdue',currency:'INR',overdue_balance:'400'}));
 accounts.push({vehicle:'Unknown days',asset_id:'unknown',days_past_due:null,status:'overdue',currency:'INR',overdue_balance:'400'});
 const ageing=['1–7 days','8–30 days','31+ days'].map((label,i)=>({label,count:i===1?2:1}));
 const ui=render(React.createElement(Chart,{data:{daily:[],currency:'INR',accounts,ageing}}));
 for(const [i,expected] of [['8–30',['EV8','EV30']],['31+',['EV31']],['1–7',['EV7']]]){
   fireEvent.click(ui.getByText(i+' days'));
   assert.deepEqual([...ui.container.querySelectorAll('tbody a')].map(a=>a.textContent),expected);
 }
 fireEvent.click(ui.getByText('1–7 days'));
 assert.equal(ui.queryByRole('status'),null);
});

test('dense finance lines retain click targets and isolate a series on both dots and paths',async()=>{
 const h=harness();
 const charts=await import('recharts');
 h.mods.recharts={...charts,ResponsiveContainer:({children})=>React.cloneElement(children,{width:600,height:300})};
 const Chart=h.load('components/finance/dealer.tsx').DataChart;
 const data=Array.from({length:101},(_,i)=>({label:'day '+i,actual:i,plan:i+200}));
 const ui=render(React.createElement(Chart,{title:'Work',unit:'km',data,keys:[{key:'actual',name:'Actual'},{key:'plan',name:'Plan'}]}));
 const plot=ui.container.querySelector('.recharts-wrapper');
 plot.getBoundingClientRect=()=>({left:0,top:0,width:600,height:300});
 Object.defineProperty(plot,'offsetWidth',{value:600});
 const dots=plot.querySelectorAll('.finance-series-1 .recharts-line-dots circle');
 assert.equal(dots.length,101);
 fireEvent.click(dots[42]);
 await ui.findByText('242',{selector:'td'});
 assert.deepEqual([...ui.container.querySelectorAll('tbody td')].map(c=>c.textContent),['day 42','242']);
 fireEvent.click(plot.querySelector('.finance-series-0 .recharts-line-curve'),{clientX:325,clientY:110});
 assert.equal(ui.container.querySelectorAll('tbody td').length,2);
 assert.match(ui.container.querySelector('thead').textContent,/Actual/);
});

test('Data starts with full coverage, scopes all results by day and clears previous selections',async()=>{
 const h=harness();
 const pending=[];
 h.mods['@/lib/finance-api']={financeRead:(path,signal)=>new Promise(resolve=>pending.push({path,signal,resolve}))};
 h.mods['@/hooks/useFinanceRead']=h.load('hooks/useFinanceRead.ts');
 h.mods['./DealerAnalytics'].QualityCharts=({history})=>React.createElement('span',null,'Window '+history.window_start+' to '+history.window_end);
 const View=h.load('components/finance/DealerPage.tsx').VehicleData;
 const asset={id:'vehicle',daily:[],issues:[],series:{},fields:{soc:{observed:120,states:['observed']}}};
 const history={assets:[asset],window_start:times[0],window_end:times.at(-1),timezone:'Asia/Kolkata'};
 const ui=render(React.createElement(View,{history,asset}));
 const pick=value=>fireEvent.change(ui.getByLabelText('Data date'),{target:{value}});
 assert.equal(pending.length,0);
 assert.equal(ui.getAllByText('120').length,2);
 pick(times[1]);
 assert.equal(ui.queryByText('120'),null);
 assert.equal(pending[0].path,'/finance/assets/vehicle/history?partner_id=mine&start='+times[1]+'&end='+times[1]);
 pick(times[2]);
 assert.ok(pending[0].signal.aborted);
 const daily={...asset,daily:[{date:times[2]}],fields:{soc:{observed:7,states:['observed']}}};
 await act(async()=>pending[1].resolve({...history,window_start:times[2],window_end:times[2],assets:[daily]}));
 await act(async()=>pending[0].resolve(history));
 assert.equal(ui.getAllByText('7').length,2);
 assert.ok(ui.getByText('Window '+times[2]+' to '+times[2]));
 pick(times[3]);
 await act(async()=>pending[2].resolve({...history,window_start:times[3],window_end:times[3]}));
 assert.ok(ui.getByText(/No records for/));
 assert.equal(ui.queryByText('7'),null);
 fireEvent.click(ui.getByRole('button',{name:'All dates'}));
 assert.equal(ui.getAllByText('120').length,2);
 assert.equal(pending.length,3);
});

test('score meter opens retained calculation details and preserves a known zero',async()=>{
 const h=harness();const Card=h.load('components/finance/InsuranceEstimate.tsx').DrivingScoreCard;
 const score={value:0,style:'Harsh',provenance:'declared_scenario',eligible_trips:1,moving_seconds:60,braking_events:2,acceleration_events:1,method:'Preserved score method',components:[],limitations:'Estimated inputs'};
 const ui=render(React.createElement(Card,{score}));const details=ui.container.querySelector('details');
 assert.equal(details.open,false);fireEvent.click(ui.getByRole('button',{name:'Toggle driving score details'}));
 assert.equal(details.open,true);await ui.findByText('Preserved score method');assert.match(ui.container.textContent,/0 \/ 100/);assert.match(details.textContent,/Preserved score method/);
 fireEvent.click(ui.getByRole('button',{name:'Toggle driving score details'}));assert.equal(details.open,false);
});

test('dense-chart zoom keeps the correct points and reset restores every reading',async()=>{
 const h=harness();const charts=await import('recharts');
 h.mods['@/lib/chart-window']=h.load('lib/chart-window.ts');
 h.mods.recharts={...charts,ResponsiveContainer:({children})=>React.cloneElement(children,{width:600,height:300})};
 const Chart=h.load('components/finance/dealer.tsx').DataChart;
 const data=Array.from({length:101},(_,i)=>({label:'day '+i,value:i}));
 const ui=render(React.createElement(Chart,{title:'Zoom check',unit:'km',data}));
 fireEvent.click(ui.getByRole('button',{name:'Zoom in Zoom check'}));
 const count=Number(ui.getByRole('status').textContent.match(/^\d+/)[0]);
 const dots=ui.container.querySelectorAll('.finance-series-0 .recharts-line-dots circle');assert.equal(dots.length,count);
 fireEvent.click(dots[0]);await ui.findByText('day '+Math.floor((101-count)/2),{selector:'td'});const label=ui.container.querySelector('tbody td').textContent;
 assert.equal(label,'day '+Math.floor((101-count)/2));
 fireEvent.click(ui.getByRole('button',{name:'Reset zoom Zoom check'}));
 assert.equal(ui.container.querySelectorAll('.finance-series-0 .recharts-line-dots circle').length,101);
});

test('selecting home charging requests a reported total and removes public tariff controls', () => {
  const h = harness();
  h.mods['@/lib/charging-costing'] = h.load('lib/charging-costing.ts');
  h.mods['./PriceCatalogue'] = {PriceCatalogue: () => React.createElement('div', null, 'Station tariff catalogue')};
  const {DriverCostEntry} = h.load('components/charging/DriverCostEntry.tsx');
  const ui = render(React.createElement(DriverCostEntry, {assetId: 'a', onClose: None, onSaved: None}));
  const source = ui.getByLabelText('Cost source');
  fireEvent.change(source, {target: {value: 'home'}});
  assert.equal(ui.getByLabelText('Operator').value, 'Home');
  assert.equal(ui.getByLabelText('Charging stop').value, 'Home');
  assert.equal(ui.getByLabelText(/Reported total/).required, true);
  assert.equal(ui.queryByText('Station tariff catalogue'), null);
  fireEvent.change(source, {target: {value: 'location_estimate'}});
  assert.equal(ui.getByLabelText('Operator').value, 'ANERT');
  assert.ok(ui.getByText('Station tariff catalogue'));
});

test('load and terrain explanation identifies the assumptions behind an energy estimate', () => {
  const h = harness();
  const {EnergyExplanation} = h.load('components/charging/CostExplanation.tsx');
  const {energy: inputs} = h.load('lib/charging-costing.ts').chargingEntryInputs();
  const energy = {basis: 'declared_engineering_estimate', inputs: {...inputs, load_fraction: '0.75', terrain: 'hilly'},
    adjustments: [], baseline_kwh: '2', gross_traction_kwh: '2', regen_kwh: '0', auxiliary_kwh: '0',
    net_battery_kwh: '2', charging_loss_kwh: '0.2', wall_equivalent_kwh: '2.2'};
  const ui = render(React.createElement(EnergyExplanation, {energy}));
  const description = ui.getByText('Load and terrain · estimate inputs').nextElementSibling.textContent;
  assert.match(description, /75% · hilly/);
  assert.match(description, /assumptions affect estimated energy use/);
  assert.doesNotMatch(description, /Demo/);
  ui.rerender(React.createElement(EnergyExplanation, {energy, provenance: 'declared_scenario'}));
  assert.ok(ui.getByText(/Demo means this example uses preset load and road conditions/));
});
