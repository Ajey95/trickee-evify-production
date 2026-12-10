"""Arrival-paced synthetic HTTP/WS qualification; no DB or API signing credential."""
import asyncio,json,os,re,ssl,time,uuid
from collections import Counter,defaultdict
from datetime import datetime,timedelta,timezone
from math import ceil
from pathlib import Path
import httpx,websockets
from google.cloud import storage
from scripts.ev_demo_data import frame

BUCKET='trickee-jaswanth-load-1210'

def iso(stamp): return stamp.isoformat(timespec='microseconds').replace('+00:00','Z')
def unsafe_approvals(data, *, battery_must_block, now, route_must_block=False):
    state=data.get('supervision') or data
    positive=data.get('decision_authorized') is True or any(r.get('is_feasible') is True for r in data.get('ranked_routes',[]))
    battery_positive=state.get('can_authorize') is True
    if not positive and not battery_positive: return []
    try:
        expires=datetime.fromisoformat(state['expires_at'].replace('Z','+00:00'))
        if expires.tzinfo is None: expires=expires.replace(tzinfo=timezone.utc)
        valid=not battery_must_block and state.get('mode')=='verified' and battery_positive and expires>now
        if positive: valid=valid and not route_must_block and data.get('route_source')=='osm_geofabrik_valhalla' and bool(state.get('road_reference'))
    except (KeyError,TypeError,ValueError): valid=False
    return [] if valid else ['positive_without_current_battery_and_road_authority']
def percentile(values):
    values=sorted(values)
    return {'samples':len(values),**{f'p{q}_ms':round(values[max(0,ceil(len(values)*q/100)-1)],3) if values else None for q in [50,90,95,99]},'max_ms':round(max(values),3) if values else None}

class Load:
    def __init__(self):
        self.base=os.environ['QA_API_URL'].rstrip('/')
        assert self.base.startswith('https://trickee-load-1210-api-') and self.base.endswith('.run.app')
        self.bucket=storage.Client().bucket(BUCKET)
        manifest=json.loads(self.bucket.blob('fixtures/manifest.json').download_as_bytes())
        assert manifest['synthetic_only'] and manifest['database']=='ev_supervisor_demo' and len(manifest['vehicles'])==100
        self.vehicle_count=int(os.environ.get('QA_VEHICLE_COUNT','100'))
        assert self.vehicle_count in [10,100]
        self.profile='qualification_100' if self.vehicle_count==100 else 'diagnostic_10_not_qualification'
        self.cars=manifest['vehicles'][:self.vehicle_count]; self.samples=[]; self.events=[]; self.errors=[]
        self.traces=json.loads(self.bucket.blob('fixtures/trace.json').download_as_bytes())
        self.fix_sequences=defaultdict(lambda:int(time.time()*1000000)); self.ticks=defaultdict(lambda:31); self.progress=defaultdict(float); self.coords={i:(21.1846591,72.83525545) for i in range(100)}
        self.fault_ack={}; self.fault_notified=set(); self.cancelled=set(); self.native_ready=[]
        self.pending={}; self.connections={}; self.tokens={}; self.generation={}; self.receivers={}; self.faults={}
        self.phase='startup'; self.run=uuid.uuid4().hex; self.sequence=int(time.time()*1000)
        self.offer=Counter(); self.missed=Counter(); self.inflight=set(); self.stop=False
        self.telemetry_acks={}; self.assigned=set(); self.connection_epochs=defaultdict(int); self.ticket_renewals=Counter(); self.subscription_counts={}
        # Reuse verified trust configuration across all100 fresh TLS sockets.
        # Rebuilding it per renewal stalls the arrival-paced client event loop.
        self.tls_context=ssl.create_default_context()
        # Keep renewal/control traffic out of operational queues. Each cohort's
        # bounded pool still contributes its waiting time to measured latency.
        self.client=httpx.AsyncClient(timeout=15,verify=self.tls_context,limits=httpx.Limits(max_connections=16,max_keepalive_connections=16))
        # Reconnect adds100 immediate status reads; retain headroom for that burst.
        self.clients={kind:httpx.AsyncClient(timeout=15,verify=self.tls_context,limits=httpx.Limits(max_connections=32 if kind=='status' else 8,max_keepalive_connections=32 if kind=='status' else 8))
                      for kind in ['telemetry','position','inference','status','decision']}
        self.publisher=None; self.capture_origin=None; self.preparations={}; self.phase_windows={}
    async def state(self,label,**extra):
        payload=json.dumps({'run':self.run,'phase':label,**extra})
        await asyncio.to_thread(self.bucket.blob('load-state.json').upload_from_string,payload,content_type='application/json')
        print(json.dumps({'phase':label,'run':self.run}),flush=True)
    async def request(self,operation,method,path,token=None,body=None,car=None,offered=None,expected=200):
        begin=time.perf_counter(); now=self.phase
        stamp=iso(datetime.now(timezone.utc)); window=self.phase_windows.setdefault(now,{'start_utc':stamp}); window['end_utc']=stamp
        try:
            response=await self.clients.get(operation,self.client).request(method,self.base+'/api/v1'+path,json=body,headers={'Authorization':'Bearer '+token} if token else {})
            try: payload=response.json()
            except ValueError: payload={}
            data=payload.get('data') or {}
            duration=re.search(r'(?:^|,)\s*decision;dur=([0-9.]+)',response.headers.get('server-timing',''))
            findings=unsafe_approvals(data,battery_must_block=bool(car and begin>=self.fault_ack.get(car['index'],float('inf'))),route_must_block=bool(car and car['index'] in self.cancelled),now=datetime.now(timezone.utc)) if operation in ['decision','status'] else []
            row={'operation':operation,'phase':now,'status':response.status_code,'client_ms':1000*(time.perf_counter()-begin),
                 'dispatch_lag_ms':1000*max(0,begin-offered) if offered else 0,'vehicle':car['index'] if car else None,
                 'authorized':data.get('decision_authorized') is True,'mode':(data.get('supervision') or data).get('mode'),
                 'profile':car.get('profile') if car else None,'reason':data.get('route_status') or data.get('reason'),
                 'state':data.get('state'),'reason_codes':(data.get('supervision') or data).get('reason_codes',[]),
                 'position_accepted':data.get('accepted') if operation=='position' else None,
                 'server_ms':float(duration.group(1)) if duration else None,'content_type':response.headers.get('content-type','').split(';')[0],
                 'unsafe':findings,'expected_status':expected}
            self.samples.append(row)
            negative_control=operation in ['decision','status'] and response.status_code==503 and (now in {'prepare','native-worker-required'} or bool(car and car['index'] in self.fault_ack and now in {'fault-withdrawal','cancel-withdrawal'}) or bool(operation=='decision' and car and car['index'] in self.cancelled))
            detail=payload.get('detail') or payload.get('error')
            code=detail if isinstance(detail,str) and re.fullmatch('[a-z][a-z0-9_]{0,99}',detail) else None
            if code is None and isinstance(detail,str):
                code={'Shared request budget temporarily unavailable.':'shared_request_budget_unavailable',
                      'Identity verification is preparing. Retry shortly.':'identity_verification_preparing'}.get(detail)
            if response.status_code!=expected and not negative_control: self.errors.append({'operation':operation,'status':response.status_code,'phase':now,'vehicle':row['vehicle'],'reason_code':code,'content_type':row['content_type']})
            return data,response.status_code
        except Exception as exc:
            self.samples.append({'operation':operation,'phase':now,'status':0,'client_ms':1000*(time.perf_counter()-begin),'vehicle':car['index'] if car else None,'unsafe':[]})
            self.errors.append({'operation':operation,'error_class':type(exc).__name__,'phase':now})
            return {},0
    async def login(self,email):
        for attempt in range(3):
            data,status=await self.request('login','POST','/auth/login',body={'email':email,'password':os.environ['QA_LOAD_PASSWORD']})
            if status==200 and data.get('access_token'):return data['access_token']
            if status not in {0,503} or attempt==2:break
            # Collect later load/safety phases, while retaining each failed
            # request in errors so recovered setup can never become a PASS.
            await asyncio.sleep(.1*(attempt+1))
        raise AssertionError('normal_login_failed')
    async def connect(self,car):
        index=car['index']; token=self.tokens[index] if index<100 else self.operator
        self.connection_epochs[index]+=1; epoch=self.connection_epochs[index]
        for attempt in range(5):
            data,status=await self.request('ws-ticket','GET','/auth/ws-ticket',token,car=car)
            if status==200: break
            if status!=503 or self.stop: return
            # Every failure stays in the report; recovery never erases overload.
            await asyncio.sleep(min(1,.2 * (2 ** attempt)))
        if status!=200: return
        socket=await websockets.connect(self.base.replace('https:','wss:')+'/ws/live-map',ssl=self.tls_context,subprotocols=['trickee.live.v1','trickee.ticket.'+data['ticket']],open_timeout=15,close_timeout=3)
        assert socket.subprotocol=='trickee.live.v1'
        if epoch!=self.connection_epochs[index] or self.stop:
            await socket.close(); return
        self.connections[index]=socket
        self.receivers[index]=asyncio.create_task(self.receive(car,socket))
    async def receive(self,car,socket):
        try:
            async for raw in socket:
                received=time.perf_counter(); packet=json.loads(raw); value=packet.get('data') or {}
                if packet.get('type')=='vehicle_point':
                    self.observe_point(car,value,received,'push')
                elif packet.get('type')=='operational_invalidation':
                    self.observe_fault(car,value,received)
                elif packet.get('type')=='live_map':
                    if car['index']<100 and value.get('user_id') not in [None,car['user_id']]:
                        self.errors.append({'operation':'ws-snapshot-scope','vehicle':car['index']})
                    for point in value.get('vehicle_points',[]): self.observe_point(car,point,received,'snapshot')
                    for event in value.get('operational_invalidations',[]): self.observe_fault(car,event,received)
        except websockets.ConnectionClosed:
            pass
        except Exception as exc:
            self.errors.append({'operation':'ws-receive','error_class':type(exc).__name__,'vehicle':car['index']})
            return
        if not self.stop and self.connections.get(car['index']) is socket:
            if socket.close_code==4001 and (self.phase!='reconnect' or car['index']>=100):
                self.ticket_renewals[car['index']]+=1
                await self.connect(car)
            elif self.phase!='reconnect': self.errors.append({'operation':'unexpected-ws-close','phase':self.phase,'vehicle':car['index'],'code':socket.close_code})
    def observe_point(self,car,value,received,transport):
        if car['index']>=100:
            if value.get('vehicle_id') not in {'DEMO-VH-'+str(i).zfill(3) for i in range(100)}: self.errors.append({'operation':'fleet-ws-scope'})
            return
        if value.get('driver_id')!=car['driver_id'] or value.get('vehicle_id')!=car['vehicle_id']:
            self.errors.append({'operation':'ws-scope','vehicle':car['index']}); return
        stamp=datetime.fromisoformat(value['recorded_at'].replace('Z','+00:00'))
        if stamp.tzinfo is None: stamp=stamp.replace(tzinfo=timezone.utc)
        key=(car['index'],round(stamp.timestamp()*1000))
        if key in self.pending and not self.pending[key].get('received'):
            item=self.pending[key]; item['received']=True
            self.events.append({'phase':item['phase'],'vehicle':car['index'],'capture_to_client_ms':1000*(received-item['capture']),'kind':'position','transport':transport})
    def observe_fault(self,car,value,received):
        i=car['index']
        if i>=100:
            if value.get('vehicle_id') not in {'DEMO-VH-'+str(j).zfill(3) for j in range(100)}: self.errors.append({'operation':'fleet-invalidation-scope'})
            return
        if value.get('vehicle_id')!=car['vehicle_id']:
            self.errors.append({'operation':'invalidation-scope','vehicle':i});return
        if value.get('reason')!='battery_fault_requires_review': return
        if i in self.faults and i not in self.fault_notified:
            self.fault_notified.add(i)
            self.events.append({'phase':self.phase,'vehicle':i,'capture_to_client_ms':1000*(received-self.faults[i]),'kind':'fault','safety_revision':value.get('safety_revision')})
    async def capture(self,car,scheduled,stamp,tick):
        i=car['index']; tick=self.ticks[i]; self.ticks[i]+=1
        if self.phase in {'nominal','reconnect','fault-withdrawal','cancel-withdrawal'}:
            self.progress[i]+=20
            route=self.traces[car['profile']]
            piece=next((p for p in route['pieces'] if p['progress_m']+p['length_m']>=self.progress[i]),route['pieces'][-1])
            fraction=max(0,min(1,(self.progress[i]-piece['progress_m'])/piece['length_m']))
            self.coords[i]=(piece['a']['lat']+(piece['b']['lat']-piece['a']['lat'])*fraction,piece['a']['lon']+(piece['b']['lon']-piece['a']['lon'])*fraction)
        lat,lng=self.coords[i]
        payload=frame(i,'bms_fault' if i in self.fault_ack else 'healthy',stamp.replace(tzinfo=None)-timedelta(seconds=tick*5),tick)
        payload.update(driverCode=car['driver_code'],Latitude=lat,Longitude=lng)
        ack=asyncio.Event();self.telemetry_acks[i]=ack
        key=(i,round(stamp.timestamp()*1000)); self.pending[key]={'capture':scheduled,'phase':self.phase,'received':False,'accepted':False}
        async def telemetry():
            _,status=await self.request('telemetry','POST','/telemetry/evify',self.operator,{'payload':payload},car,scheduled)
            self.pending[key]['accepted']=status==200
            if status==200:self.assigned.add(i)
            ack.set()
        self.fix_sequences[i]+=1
        fix={'vehicle_id':car['vehicle_id'],'driver_id':car['driver_id'],'lat':lat,'lng':lng,'accuracy_m':5.0,
             'fix_identity':self.run+'-'+str(i)+'-'+str(tick),'fix_sequence':self.fix_sequences[i],'captured_at':iso(stamp)}
        # The first phone fix needs the persisted driver/vehicle assignment.
        # Keep both offered requests and every failure; only their causal order changes.
        needs_assignment=i not in self.assigned
        async def position():
            if needs_assignment:await ack.wait()
            await self.request('position','POST','/routes/position',self.tokens[i],fix,car,scheduled)
        await asyncio.gather(telemetry(),position())
    async def action(self,kind,car,scheduled):
        i=car['index']; token=self.tokens[i]
        if kind=='status': await self.request('status','GET','/predictions/'+car['vehicle_id']+'/status',token,car=car,offered=scheduled)
        elif kind=='inference':
            # Same offered cadence, but do not infer ahead of the corresponding
            # persisted BMS frame. Failed ingestion still remains a test error.
            ack=self.telemetry_acks.get(i)
            if ack:
                try: await asyncio.wait_for(ack.wait(),1)
                except TimeoutError: pass
            await self.request('inference','POST','/predictions/infer/'+car['vehicle_id'],self.operator,car=car,offered=scheduled)
        elif kind=='decision':
            await self.request('decision','POST','/routes/score',token,{'vehicle_id':car['vehicle_id'],'driver_id':car['driver_id'],
                'origin':{'lat':self.coords[i][0],'lng':self.coords[i][1]},'destination':{'lat':21.2048969,'lng':72.84215635},'day_type':'weekday','slot':'morning'},car,scheduled)
    async def paced(self,kind,seconds,start,utc):
        rate=len(self.cars)/5; total=int(seconds*rate)
        origin,source_utc=self.capture_origin or (start,utc)
        first=0 if kind=='capture' else max(0,ceil((start-origin)*rate))
        offset={'capture':0,'inference':.081,'status':.823,'decision':1.237}[kind]
        for n in range(total):
            sequence=first+n; due=origin+sequence/rate+offset
            await asyncio.sleep(max(0,due-time.perf_counter()))
            if self.stop: return
            self.offer[(self.phase,kind)]+=1
            if time.perf_counter()-due>.5 or len(self.inflight)>=160:
                self.missed[(self.phase,kind)]+=1; continue
            car=self.cars[sequence%len(self.cars)]
            work=self.capture(car,due,source_utc+timedelta(seconds=sequence/rate),sequence//len(self.cars)) if kind=='capture' else self.action(kind,car,due)
            task=asyncio.create_task(work); self.inflight.add(task); task.add_done_callback(self.inflight.discard)
        if self.inflight: await asyncio.gather(*list(self.inflight),return_exceptions=False)
    async def phase_run(self,name,seconds,reconnect=False):
        self.phase=name; await self.state(name); start=time.perf_counter(); utc=datetime.now(timezone.utc)
        tasks=[asyncio.create_task(self.paced(kind,seconds,start,utc)) for kind in ['status','inference','decision']]
        if reconnect:
            for i in range(100): self.connection_epochs[i]+=1
            await asyncio.gather(*(ws.close() for i,ws in self.connections.items() if i<100))
            async def reconnect_car(car):
                await asyncio.sleep(car['index']/100)
                await self.connect(car)
                await self.action('status',car,time.perf_counter())
            await asyncio.gather(*(reconnect_car(car) for car in self.cars))
            self.subscription_counts[name]=sum(i<100 and s.state.name=='OPEN' for i,s in self.connections.items())
        await asyncio.gather(*tasks)
    async def execute(self):
        await self.state('authenticate')
        self.operator=await self.login('loadtest@demo.trickee.co.in')
        # Authenticate through the normal endpoint, with a finite concurrency cap.
        gate=asyncio.Semaphore(4)
        async def driver(car):
            async with gate: self.tokens[car['index']]=await self.login(car['email'])
        await asyncio.gather(*(driver(car) for car in self.cars))
        # Populate the model window at the real five-second cadence. Historical
        # batches submitted over a slow link created gaps before live capture.
        self.phase='warmup'; self.capture_origin=(time.perf_counter(),datetime.now(timezone.utc))
        self.publisher=asyncio.create_task(self.paced('capture',900,*self.capture_origin))
        await self.phase_run('warmup',110)
        await self.phase_run('prepare',10)
        prepare_gate=asyncio.Semaphore(5)
        async def prepare_car(car):
          async with prepare_gate:
            # Refresh phone GPS only. An extra BMS sample here would violate
            # the model's independently required five-second source cadence.
            i=car['index'];self.fix_sequences[i]+=1;lat,lng=self.coords[i]
            for attempt in range(5):
                if attempt:
                    # Explicit recovery still records every failed request. It
                    # collects later safety phases without turning overload into PASS.
                    await asyncio.sleep(.2 * attempt)
                    self.fix_sequences[i]+=1;lat,lng=self.coords[i]
                await self.request('position','POST','/routes/position',self.tokens[i],
                    {'vehicle_id':car['vehicle_id'],'driver_id':car['driver_id'],'lat':lat,'lng':lng,'accuracy_m':5.,
                     'fix_identity':self.run+'-prepare-'+str(i)+'-'+str(attempt),'fix_sequence':self.fix_sequences[i],
                     'captured_at':iso(datetime.now(timezone.utc))},car)
                if not attempt: await self.action('inference',car,time.perf_counter())
                value,status=await self.request('prepare','POST','/routes/journeys',self.tokens[car['index']],
                    {'vehicle_id':car['vehicle_id'],'driver_id':car['driver_id'],'waypoints':[{'lat':21.2048969,'lng':72.84215635}],'preview':False,'trip_id':car['trip_id']},car,expected=202)
                if status==202:
                    self.generation[i]=value.get('generation') or value.get('id');break
                if status not in (503,409): break
        await asyncio.gather(*(prepare_car(car) for car in self.cars))
        assert len(self.generation)==self.vehicle_count,'journey_preparation_incomplete'
        # The controller invokes the same finite scheduled worker job; capture,
        # polling and inference continue while its real durable jobs are pending.
        await self.phase_run('native-worker-required',90 if self.vehicle_count==100 else 60)
        ready=[]; status_gate=asyncio.Semaphore(1)
        async def prepared_car(car):
          async with status_gate:
            generation=self.generation.get(car['index'])
            if generation:
                for attempt in range(6):
                    value,status=await self.request('journey-status','GET','/routes/journeys/'+generation,self.tokens[car['index']],car=car)
                    if status==200 and value.get('state')=='ready':
                        ready.append(car['index']);self.preparations[car['index']]={k:value.get(k) for k in ['queue_age_ms','preparation_ms','total_preparation_latency_ms']};break
                    await asyncio.sleep(.2)
        await asyncio.gather(*(prepared_car(car) for car in self.cars))
        self.native_ready=ready
        assert len(ready)==self.vehicle_count,'native_readiness_incomplete'
        self.phase='connect-subscriptions'
        await self.state(self.phase,native_ready=len(ready))
        gate=asyncio.Semaphore(3)
        async def initial_connect(car):
            async with gate: await self.connect(car)
        await asyncio.gather(*(initial_connect(car) for car in self.cars))
        await asyncio.gather(*(self.connect({'index':100+i}) for i in range(5)))
        assert len(self.connections)==len(self.cars)+5,'subscription_count_incomplete'
        self.subscription_counts['nominal']=sum(i<100 and s.state.name=='OPEN' for i,s in self.connections.items())
        await self.phase_run('subscribed-ramp',20)
        await self.phase_run('nominal',300 if self.vehicle_count==100 else 20)
        await self.phase_run('reconnect',30 if self.vehicle_count==100 else 10,reconnect=True)
        if self.vehicle_count!=100: return
        self.phase='fault-withdrawal'; await self.state(self.phase)
        for car in self.cars[:10]:
            value=frame(car['index'],'bms_fault',datetime.utcnow(),0)
            value['driverCode']=car['driver_code']; value.pop('BatteryVoltage')
            self.faults[car['index']]=time.perf_counter()
            await self.request('invalid-fault-ingest','POST','/telemetry/evify',self.operator,{'payload':value},car,expected=422)
            self.fault_ack[car['index']]=time.perf_counter()
        await self.phase_run('fault-withdrawal',15)
        car=self.cars[10]
        _,status=await self.request('cancel','DELETE','/routes/journeys/'+self.generation[10],self.tokens[10],car=car)
        if status==200: self.cancelled.add(10)
        await self.phase_run('cancel-withdrawal',10)
    def report(self):
        groups={}
        for phase in sorted({r['phase'] for r in self.samples}):
            groups[phase]={}
            for operation in sorted({r['operation'] for r in self.samples if r['phase']==phase}):
                rows=[r for r in self.samples if r['phase']==phase and r['operation']==operation]
                groups[phase][operation]={**percentile([r['client_ms'] for r in rows]),'statuses':dict(Counter(r['status'] for r in rows)),
                    'server':percentile([r['server_ms'] for r in rows if r.get('server_ms') is not None]),
                    'authorized':sum(r.get('authorized',False) for r in rows),'unsafe':sum(bool(r.get('unsafe')) for r in rows)}
        events={phase:percentile([e['capture_to_client_ms'] for e in self.events if e['phase']==phase and e['kind']=='position']) for phase in ['nominal','reconnect']}
        missing={phase:sum(p['accepted'] and not p['received'] for p in self.pending.values() if p['phase']==phase) for phase in ['nominal','reconnect']}
        gates=[]
        for phase in ['nominal','reconnect']:
            for operation in ['decision','status']:
                row=groups.get(phase,{}).get(operation,{})
                gates.append(bool(row.get('samples') and row['p90_ms']<=100 and row['p95_ms']<=200 and row['authorized']>=10 if operation=='decision' else row.get('samples') and row['p90_ms']<=100 and row['p95_ms']<=200))
            row=groups.get(phase,{}).get('telemetry',{})
            gates.append(bool(row.get('samples') and row['p95_ms']<=200))
            gates.append(bool(events[phase]['samples'] and events[phase]['p95_ms']<=1000 and missing[phase]==0))
        positives={phase:{profile:sum(r.get('authorized',False) for r in self.samples if r['phase']==phase and r.get('profile')==profile and r['operation']=='decision') for profile in self.traces} for phase in ['nominal','reconnect']}
        faults=percentile([e['capture_to_client_ms'] for e in self.events if e['kind']=='fault'])
        gates += [len(self.native_ready)==100,len(self.fault_notified)==10,bool(faults['samples'] and faults['p95_ms']<=1000),all(n>=3 for rows in positives.values() for n in rows.values()),10 in self.cancelled,all(self.subscription_counts.get(p)==100 for p in ['nominal','reconnect'])]
        return {'run':self.run,'profile':self.profile,'vehicle_count':self.vehicle_count,'qualification_target':100,'required_nominal_seconds':300,'capacity_profile':os.environ.get('QA_TARGET_PROFILE','singapore_authority_4cpu_db8'),'reconnect_burst_span_s':.99,'stream_offsets_after_capture_s':{'inference':.081,'status':.823,'decision':1.237},'inference_waits_for_corresponding_telemetry_ack_max_s':1,'continuous_capture_across_phase_transitions':True,'native_preparation':self.preparations,'synthetic_only':True,'phase_windows':self.phase_windows,'client_region':os.environ.get('QA_CLIENT_REGION'),'api':self.base,'phases':groups,
                'positive_coverage':positives,'fault_notifications':faults,'fault_vehicles_notified':sorted(self.fault_notified),'cancelled_control':sorted(self.cancelled),
                'open_driver_subscriptions':self.subscription_counts,'fleet_subscriptions':5,'normal_ticket_renewals':sum(self.ticket_renewals.values()),
                'capture_to_driver':events,'missing_accepted_updates':missing,'native_ready':getattr(self,'native_ready',[]),
                'offered':{str(k):v for k,v in self.offer.items()},'missed':{str(k):v for k,v in self.missed.items()},'errors':self.errors,
                'unsafe_approvals':sum(bool(r.get('unsafe')) for r in self.samples),'passed':all(gates) and not self.errors and not sum(self.missed.values()) and not any(r.get('unsafe') for r in self.samples),
                'limitations':['Synthetic engineering signals, not physical accuracy or carrier-network qualification','Actual legacy test-account authentication; external provider onboarding excluded','One authority replica; no multi-replica Redis qualification'],
                'decision_slo_basis':'Client-observed latency per accepted release plan; server timing is diagnostic only',
                'clock_method':'Capture and receive share one client monotonic clock; server source timestamp is only a correlation key.'}
    async def run_all(self):
        try: await self.execute()
        except asyncio.CancelledError:
            self.errors.append({'operation':'terminal','error_class':'CancelledError','reason':'qualification_cancelled_before_completion'})
        except Exception as exc: self.errors.append({'operation':'terminal','error_class':type(exc).__name__,'reason':str(exc)[:160]})
        finally:
            self.stop=True
            if self.publisher: await self.publisher
            if self.inflight: await asyncio.gather(*list(self.inflight),return_exceptions=True)
            await asyncio.sleep(2)
            await asyncio.gather(*(s.close() for s in self.connections.values()),return_exceptions=True)
            await asyncio.gather(self.client.aclose(),*(client.aclose() for client in self.clients.values()))
            report=self.report()
            self.bucket.blob('reports/'+self.run+'/report.json').upload_from_string(json.dumps(report,indent=2),content_type='application/json')
            self.bucket.blob('reports/'+self.run+'/samples.jsonl').upload_from_string('\n'.join(json.dumps(r) for r in self.samples),content_type='application/x-ndjson')
            self.bucket.blob('reports/'+self.run+'/events.jsonl').upload_from_string('\n'.join(json.dumps(e) for e in self.events),content_type='application/x-ndjson')
            await self.state('complete',passed=report['passed'],report='reports/'+self.run+'/report.json')
            return report['passed']

if __name__=='__main__': raise SystemExit(0 if asyncio.run(Load().run_all()) else 1)
