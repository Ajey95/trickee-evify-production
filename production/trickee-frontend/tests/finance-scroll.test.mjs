import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import React,{act} from 'react';
import {JSDOM} from 'jsdom';
import ts from 'typescript';
globalThis.requestAnimationFrame=fn=>setTimeout(()=>fn(performance.now()),16);
globalThis.cancelAnimationFrame=clearTimeout;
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
function harness(){let scope={partnerId:'mine',start:times[0],end:times.at(-1),query:'partner_id=mine',revision:0};let providerHistory=null;const mods={'@/components/charts/SelectablePlot':{SelectablePlot:children},react:React,'next/link':{__esModule:true,default:Link},'next/navigation':{useSearchParams:()=>new URLSearchParams()},'./FinanceWorkspace':{useFinance:()=>scope},'@/hooks/useFinanceRead':{useFinanceRead:path=>({data:path.startsWith('/finance/dealer?')?data:providerHistory,error:''})},'@/hooks/useFinanceView':{useFinanceView:()=>React.useState('Collections')},'@/lib/api':{downloadAuthenticated(){}},recharts:new Proxy({},{get:()=>children}),'lucide-react':new Proxy({},{get:()=>None}),'./DealerAnalytics':{ActivityCharts:None,QualityCharts:None},'./DailyEarnings':{},'./RecordedVehicle':{},'./LoanEstimate':{},'./FinanceOutlook':{},'./InsuranceEstimate':{},'./RecordedInsurance':{},'./SocEnergyPlanning':{},'./WorkdayCharts':{},'./EmiCashExplanation':{CalculationInfo:children},'@/components/product/PartnerPage':{__esModule:true,default:None}};
 const cache={};function load(file){if(cache[file])return cache[file];const exports={};cache[file]=exports;const js=ts.transpileModule(readFileSync(new URL('../'+file,import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.React,target:ts.ScriptTarget.ES2022,esModuleInterop:true}}).outputText;new Function('require','exports','React',js)(name=>{if(name==='@/lib/chart-window')return load('lib/chart-window.ts');if(name==='./dealer'||name==='@/components/finance/dealer')return load('components/finance/dealer.tsx');if(name==='@/components/finance/FinanceWorkspace')return mods['./FinanceWorkspace'];return mods[name]||{};},exports,React);return exports;}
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

test('clicking a reading keeps only the clicked row even for duplicate times',async()=>{
 const h=harness();
 h.mods.recharts={...Object.fromEntries(['Brush','Bar','BarChart','CartesianGrid','XAxis','YAxis','Tooltip','Line'].map(k=>[k,None])),
   ResponsiveContainer:children, LineChart:({onClick,data})=>React.createElement('button',{onClick:()=>onClick({activeLabel:data[2].time,activeTooltipIndex:2})},'Inspect reading')};
 const Chart=h.load('components/finance/dealer.tsx').DataChart;
 const base=Date.parse('2026-11-01T00:00:00+05:30');
 const data=[0,60,61,61,120,1440,7199,7200,21600].map((m,i)=>({label:'sample '+i,time:base+m*60000,value:i===3?null:i}));
 const ui=render(React.createElement('div',null,
   React.createElement(Chart,{title:'Daily observed distance',bar:true,data:times.map(label=>({label,value:1}))}),
   React.createElement(Chart,{title:'Charge history',data})));
 const [left,right]=ui.container.querySelectorAll('section');
 const labels=()=>[...right.querySelectorAll('tbody tr')].map(row=>row.cells[0].textContent);
 const click=async()=>{await act(async()=>{fireEvent.click(ui.getByText('Inspect reading'));await new Promise(resolve=>setTimeout(resolve,5));});};
 await click();
 assert.equal(left.querySelector('details').open,false);
 assert.equal(right.querySelector('details').open,true);
 assert.deepEqual(labels(),['sample 2']);
 assert.equal(right.querySelector('tbody tr').cells[1].textContent,'2');
 fireEvent.click(ui.getByText('Show all values'));
 assert.equal(labels().length,data.length);
 fireEvent.click(ui.getByLabelText('Zoom in Charge history'));
 assert.equal(labels().length,5);
 fireEvent.click(ui.getByLabelText('Reset zoom Charge history'));
 assert.equal(labels().length,data.length);
});
test('driving score explains factors without exposing weights or deductions',async()=>{
 const h=harness();
 const Card=h.load('components/finance/InsuranceEstimate.tsx').DrivingScoreCard;
 const ui=render(React.createElement(Card,{score:{value:86,style:'Smooth',method:'private formula',components:[{label:'braking',weight:10}]}}));
 const details=ui.container.querySelector('details');
 fireEvent.click(ui.getByRole('button',{name:'Toggle driving score details'}));
 await ui.findByText(/brakes sharply/);
 assert.match(details.textContent,/brakes sharply.*accelerates quickly/);
 assert.doesNotMatch(details.textContent,/weight|deduction|private formula/i);
});

test('only clicks on a curve or point select a timestamp',async()=>{
 const h=harness();
 const charts=await import('recharts');
 h.mods.recharts={...charts,ResponsiveContainer:({children})=>React.cloneElement(children,{width:600,height:300})};
 const Chart=h.load('components/finance/dealer.tsx').DataChart;
 const data=[0,1,2].map(i=>({label:'reading '+i,time:Date.UTC(2026,11,3,i),value:50+i}));
 const ui=render(React.createElement(Chart,{title:'Charge history',data}));
 const plot=ui.container.querySelector('.recharts-wrapper');
 plot.getBoundingClientRect=()=>({left:0,top:0,width:600,height:300});
 Object.defineProperty(plot,'offsetWidth',{value:600});
 await act(async()=>{fireEvent.click(plot,{clientX:325,clientY:110});await new Promise(resolve=>setTimeout(resolve,10));});
 assert.equal(ui.container.querySelector('details').open,false);
 fireEvent.click(plot.querySelector('.recharts-line-curve'),{clientX:325,clientY:110});
 await ui.findByText('reading 1',{selector:'td'});
 assert.deepEqual([...ui.container.querySelectorAll('tbody tr')].map(row=>row.cells[0].textContent),['reading 1']);
});

test('speed and odometer filter independently and a daily bar filters its own table',async()=>{
 const h=harness();
 const charts=await import('recharts');
 h.mods.recharts={...charts,ResponsiveContainer:({children})=>React.cloneElement(children,{width:600,height:300})};
 const Chart=h.load('components/finance/dealer.tsx').DataChart;
 const readings=[0,1,2].map(i=>({label:'hour '+i,time:Date.UTC(2026,11,3,i),value:10+i}));
 const ui=render(React.createElement('div',null,
   React.createElement(Chart,{title:'Measured speed',unit:'km/h',data:readings}),
   React.createElement(Chart,{title:'Reported odometer',unit:'km',data:readings.map(r=>({...r,value:r.value+500}))}),
   React.createElement(Chart,{title:'Daily observed distance',totalColumns:['value'],bar:true,data:readings.map(r=>({label:r.label,value:r.value}))})));
 const [speed,odo,daily]=ui.container.querySelectorAll('section');
 async function click(section,x){
   const plot=section.querySelector('.recharts-wrapper');
   plot.getBoundingClientRect=()=>({left:0,top:0,width:600,height:300});
   Object.defineProperty(plot,'offsetWidth',{value:600,configurable:true});
   const target=plot.querySelector('.recharts-line-curve,.recharts-bar-rectangle path');
   await act(async()=>{fireEvent.click(target,{clientX:x,clientY:110});await new Promise(resolve=>setTimeout(resolve,10));});
 }
 const values=s=>[...s.querySelectorAll('tbody tr')].map(row=>row.cells[1].textContent);
 assert.match(speed.textContent,/X · Date and time/);
 assert.match(speed.textContent,/Y · Measured speed .km\/h./);
 assert.match(odo.textContent,/Y · Reported odometer .km./);
 await click(speed,325);
 assert.deepEqual(values(speed),['11']);
 assert.deepEqual(values(odo),[]);
 await click(odo,560);
 assert.deepEqual(values(odo),['512']);
 assert.deepEqual(values(speed),['11']);
 await click(daily,120);
 assert.deepEqual(values(daily),['10/33']);
 fireEvent.click(daily.querySelector('details button'));
 assert.equal(values(daily).length,3);
 assert.deepEqual(values(odo),['512']);
});

test('a standalone plot pins only displayed metrics and clears them',()=>{
 const h=harness();
 h.mods.recharts={ResponsiveContainer:children};
 const Plot=h.load('components/charts/SelectablePlot.tsx').SelectablePlot;
 const chart=({onClick})=>React.createElement('button',{onClick:()=>onClick({activeLabel:'Friday',activePayload:[{name:'Charge',value:0,unit:'%',payload:{internal:'hidden'}}]})},'Pick');
 const ui=render(React.createElement(Plot,{width:'100%',height:250},React.createElement(chart)));
 fireEvent.click(ui.getByText('Pick'));
 assert.match(ui.getByRole('status').textContent,/Friday.*Charge 0 %/);
 assert.doesNotMatch(ui.container.textContent,/hidden/);
 fireEvent.click(ui.getByText('Clear'));
 assert.equal(ui.queryByRole('status'),null);
});

test('a scatter point shows its own speed and energy readings',()=>{
 const h=harness();
 const Scatter=({onClick})=>React.createElement('button',{onClick:()=>onClick({tooltipPayload:[{name:'Speed',value:20},{name:'Energy',value:3}]})},'Point');
 h.mods.recharts={ResponsiveContainer:children,ScatterChart:children,Scatter};
 const Plot=h.load('components/charts/SelectablePlot.tsx').SelectablePlot;
 const ui=render(React.createElement(Plot,{width:'100%',height:250},React.createElement(children,null,React.createElement(Scatter))));
 fireEvent.click(ui.getByText('Point'));
 assert.match(ui.getByRole('status').textContent,/Speed 20.*Energy 3/);
});

test('clicking one series at a shared date exposes just its value and axis units',async()=>{
 const h=harness();
 const charts=await import('recharts');
 h.mods.recharts={...charts,ResponsiveContainer:({children})=>React.cloneElement(children,{width:600,height:300})};
 const Chart=h.load('components/finance/dealer.tsx').DataChart;
 const ui=render(React.createElement(Chart,{title:'Work',unit:'km',bar:true,
   keys:[{name:'Planned',key:'planned'},{name:'Actual',key:'actual'}],
   data:[{label:'Mon',planned:27,actual:12},{label:'Tue',planned:28,actual:13}]}));
 const bars=ui.container.querySelectorAll('.recharts-bar-rectangle');
 assert.equal(bars.length,4);
 await act(async()=>{fireEvent.click(bars[3].querySelector('path')||bars[3]);await new Promise(resolve=>setTimeout(resolve,15));});
 assert.deepEqual([...ui.container.querySelectorAll('tbody td')].map(el=>el.textContent),['Tue','13']);
 assert.match(ui.container.querySelector('thead').textContent,/Actual .km./);
});

test('only named additive columns show period totals and keep them after a click',async()=>{
 const h=harness();
 h.mods.recharts={...Object.fromEntries(['Brush','Bar','CartesianGrid','XAxis','YAxis','Tooltip'].map(k=>[k,None])),
   ResponsiveContainer:children,BarChart:({onClick})=>React.createElement('button',{onClick:()=>onClick({activeTooltipIndex:0})},'Choose first')};
 const Chart=h.load('components/finance/dealer.tsx').DataChart;
 const data=[400,300,200].map((amount,i)=>({label:String(i),amount,cost:[0.1,null,0.2][i],speed:15,zero:0}));
 const keys=['amount','cost','speed','zero'].map(key=>({key,name:key}));
 const ui=render(React.createElement(Chart,{title:'Daily',bar:true,data,keys,totalColumns:['amount','cost','zero']}));
 const details=ui.getByText('View values').closest('details');
 await act(async()=>{details.open=true;fireEvent(details,new dom.window.Event('toggle'));});
 const cells=()=>[...details.querySelectorAll('tbody tr')].map(row=>[...row.cells].slice(1).map(cell=>cell.textContent));
 assert.deepEqual(cells(),[['400/900','0.1/0.3','15','0'],['300/900','Not available','15','0'],['200/900','0.2/0.3','15','0']]);
 assert.match(details.querySelector('thead').textContent,/amountValue \/ total/);
 fireEvent.click(ui.getByText('Choose first'));
 assert.deepEqual(cells(),[['400/900','0.1/0.3','15','0']]);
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
 const battery=ui.getByText('Battery through trips & charging').closest('section').querySelector('details');
 await act(async()=>{battery.open=true;fireEvent(battery,new dom.window.Event('toggle'));});
 assert.match(ui.container.textContent,/00:10 next day · Charging end/);
 assert.match(ui.container.textContent,/minutes · estimated stop time/);
 assert.doesNotMatch(ui.container.textContent,/driver-reported time/);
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

test('battery review applies health boundaries and only configured temperature limits',()=>{
 const {temperatureLimit,batteryReview}=harness().load('components/finance/DealerPage.tsx');
 const config=JSON.stringify({'Example':41,'Example/Variant':42});
 assert.equal(temperatureLimit('example','variant',config),42);
 assert.equal(temperatureLimit('Example',null,config),41);
 assert.equal(temperatureLimit('Other',null,config),null);
 for(const [value,expected] of [[null,''],[-1,''],[69.99,'red'],[70,'orange'],[79.99,'orange'],[80,'yellow'],[89.99,'yellow'],[90,'green'],[95.1,'green'],[100,'green'],[101,'']]){
   assert.equal(batteryReview(value,null,null).health,expected);
 }
 assert.equal(batteryReview(90,42,42).heat,'green');
 assert.equal(batteryReview(90,43,null).heat,'');
 assert.equal(batteryReview(90,null,42).heat,'');
 const warning=batteryReview(69,42.01,42);
 assert.equal(warning.heat,'red');
 assert.match(warning.messages.join(' '),/service station immediately.*42 °C/);
});

test('isolated battery readings open the exact row across gaps',async()=>{
 const h=harness();
 const charts=await import('recharts');
 h.mods.recharts={...charts,ResponsiveContainer:({children})=>React.cloneElement(children,{width:600,height:300})};
 const Chart=h.load('components/finance/dealer.tsx').DataChart;
 const data=[95.1,null,68].map((value,i)=>({label:times[i],time:Date.parse(times[i]),value}));
 const ui=render(React.createElement(Chart,{title:'Battery health',unit:'%',data}));
 fireEvent.click(ui.container.querySelectorAll('.recharts-line-dots circle')[1]);
 await ui.findByText('68',{selector:'td'});
 assert.equal(ui.container.querySelectorAll('tbody tr').length,1);
 assert.match(ui.container.querySelector('tbody').textContent,/2026-10-2868/);
 assert.match(ui.container.querySelector('[aria-live="polite"]').textContent,/Battery health 68 %/);
});

test('overdue bars show only accounts in the selected interval',()=>{
 const h=harness();
 const Chart=h.load('components/finance/DealerPage.tsx').CollectionsCharts;
 const accounts=[7,8,30,31].map(days=>({vehicle:'EV'+days,asset_id:String(days),days_past_due:days,status:'overdue',currency:'INR',overdue_balance:'400'}));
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
 fireEvent.click(plot,{clientX:325,clientY:110});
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

test('overlapping line targets choose the nearest series and the legend switches series',async()=>{
 const h=harness();
 const charts=await import('recharts');
 h.mods.recharts={...charts,ResponsiveContainer:({children})=>React.cloneElement(children,{width:600,height:300})};
 const Chart=h.load('components/finance/dealer.tsx').DataChart;
 const data=[{label:'Today',low:200,high:201},{label:'Tomorrow',low:202,high:203}];
 const ui=render(React.createElement(Chart,{title:'EMI',data,keys:[{key:'low',name:'Lower'},{key:'high',name:'Higher'}]}));
 const dots=ui.container.querySelectorAll('circle[data-reading="0"]');
 dots.forEach((dot,i)=>{dot.getBoundingClientRect=()=>({top:100-i*3,height:6,left:-3,width:6});});
 fireEvent.click(dots[1],{clientY:103});
 await ui.findByText('200',{selector:'td'});
 assert.equal(ui.container.querySelectorAll('tbody td').length,2);
 fireEvent.click(ui.getByRole('button',{name:'Higher'}));
 assert.deepEqual([...ui.container.querySelectorAll('tbody td')].map(c=>c.textContent),['Today','201']);
});

test('trip energy bars isolate the selected measurement, including zero',()=>{
 const h=harness();
 const Energy=h.load('components/charging/CostExplanation.tsx').EnergyExplanation;
 const ui=render(React.createElement(Energy,{compact:true,energy:{net_battery_kwh:'1',regen_kwh:'0',charging_loss_kwh:'0.1',wall_equivalent_kwh:'1.1',inputs:{}}}));
 const buttons=ui.getAllByRole('button');
 for (const [i,label] of ['Battery used','Regen recovered','Charging loss'].entries()){
   fireEvent.click(buttons[i]);
   assert.equal(ui.container.querySelectorAll('[aria-pressed=true]').length,1);
   assert.ok(ui.container.querySelector('[aria-live]').textContent.startsWith(label));
 }
 fireEvent.click(buttons[2]);
 assert.equal(ui.container.querySelectorAll('[aria-pressed=true]').length,0);
});

test('dense samples on one line select the nearest timestamp instead of the last painted dot',async()=>{
 const h=harness();
 const charts=await import('recharts');
 h.mods.recharts={...charts,ResponsiveContainer:({children})=>React.cloneElement(children,{width:600,height:300})};
 const Chart=h.load('components/finance/dealer.tsx').DataChart;
 const data=Array.from({length:101},(_,i)=>({label:'sample '+i,value:95}));
 const ui=render(React.createElement(Chart,{title:'Health',data}));
 const dots=ui.container.querySelectorAll('circle[data-reading]');
 dots.forEach((dot,i)=>{dot.getBoundingClientRect=()=>({top:97,left:100+i-3,width:6,height:6});});
 fireEvent.click(dots[57],{clientX:155,clientY:100});
 await ui.findByText('sample 55',{selector:'td'});
 assert.equal(ui.container.querySelectorAll('tbody tr').length,1);
});
