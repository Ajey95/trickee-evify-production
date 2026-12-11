"""Finite same-region mixed workload against the isolated private demo API.

Uses normal HTTP auth/ingest/inference/decision paths. Never fabricates model
predictions or road evidence. Writes every sample, including failures.
"""
import argparse
import asyncio
from collections import Counter
from datetime import datetime, timedelta
import importlib.metadata
import json
import logging
import os
from pathlib import Path
import sys
from time import perf_counter
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx
from google.auth.transport.requests import Request
from google.oauth2.id_token import fetch_id_token
from google.cloud import storage
from app.config import get_settings
from app.database import SessionLocal, engine
from app.models import User, Vehicle, Driver
from app.services.auth import create_access_token
from scripts.ev_demo_data import (SCENARIOS, DEMO_EMAIL, assert_demo_target, assert_demo_records,
                                  frame, iso, summarize_samples, workload_integrity, unsafe_approvals, decision_selection)


class Workload:
    def __init__(self, url):
        self.url = url.rstrip('/')
        assert_demo_target(get_settings().environment, engine.url.database)
        if not self.url.startswith('https://trickee-ev-supervisor-demo-') or not self.url.endswith('.run.app'):
            raise ValueError('Refusing a target other than the private demo Cloud Run service')
        self.samples, self.aux, self.background_errors = [], [], []
        self.started = datetime.utcnow()
        self.run_id = self.started.strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8]
        self.start = self.started-timedelta(seconds=100)
        with SessionLocal() as db:
            assert_demo_records(db)
            self.cars = []
            for index, car in enumerate(db.query(Vehicle).order_by(Vehicle.vehicle_code)):
                driver = db.query(Driver).filter_by(driver_code=f'DEMO-DRV-{index:03d}').one()
                user = db.query(User).filter_by(driver_id=driver.id).one()
                self.cars.append({'index': index, 'vehicle_id': car.id, 'driver_id': driver.id,
                    'scenario': SCENARIOS[index % len(SCENARIOS)],
                    'token': create_access_token({'sub': user.id}, expire_minutes=30)})
        if len(self.cars) != 50:
            raise ValueError('Expected exactly 50 demo vehicles')
        self.phase = 'warmup'
        self.operator_token = None
        self.inference_limit = asyncio.Semaphore(2)
        self.gps_limit = asyncio.Semaphore(2)

    async def call(self, client, operation, method, path, *, car=None, payload=None, measured=False):
        started = perf_counter()
        token = car['token'] if operation == 'gps' else self.operator_token
        try:
            response = await client.request(method, path, json=payload,
                headers={'Authorization': 'Bearer '+token} if token else {})
            elapsed = (perf_counter()-started)*1000
            data = response.json().get('data') or {}
            if not isinstance(data, dict):
                data = {}
            state = data.get('supervision') or (data if 'mode' in data else {})
            mode = state.get('mode', 'no_decision')
            raw_server = response.headers.get('server-timing')
            server_ms = float(raw_server.split('dur=')[-1]) if raw_server else None
            scenario = car['scenario'] if car else 'control'
            blocked = scenario in {'charging', 'stale_bms', 'bms_fault', 'missing_optional', 'invalid_core'}
            # CAN loss can recover only after a complete continuous new window.
            if scenario == 'can_loss' and (datetime.utcnow()-self.started).total_seconds() < 150:
                blocked = True
            findings = unsafe_approvals(data, battery_must_block=blocked, now=datetime.utcnow())
            unsafe = bool(findings)
            sample = {'operation': operation, 'phase': self.phase, 'scenario': scenario,
                'status': response.status_code, 'server_ms': server_ms, 'client_ms': elapsed,
                'mode': mode, 'unsafe': unsafe, 'reason_codes': state.get('reason_codes', []),
                'inference_status': data.get('inference_status'),
                'error': response.json().get('error'), 'request_id': response.headers.get('x-request-id'),
                'elapsed_seconds': round((datetime.utcnow()-self.started).total_seconds(), 3)}
            if findings:
                sample.update(unsafe_findings=findings, unsafe_response=data)
            (self.samples if measured else self.aux).append(sample)
            return response
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            (self.samples if measured else self.aux).append({'operation': operation, 'phase': self.phase,
                'scenario': car['scenario'] if car else 'control', 'status': 0, 'server_ms': None,
                'client_ms': (perf_counter()-started)*1000, 'mode': 'transport_error',
                'unsafe': False, 'error_class': type(exc).__name__})
            return None

    async def infer(self, client, car):
        async with self.inference_limit:
            await self.call(client, 'inference', 'POST', '/api/v1/predictions/infer/'+car['vehicle_id'], car=car)

    async def gps(self, client, car, payload):
        if car['scenario'] == 'gps_loss':
            return
        async with self.gps_limit:
            await self.call(client, 'gps', 'POST', '/api/v1/mobile/location', car=car, payload={
                'vehicle_id': car['vehicle_id'], 'lat': payload['Latitude'], 'lng': payload['Longitude'],
                'captured_at': payload['eventTime'], 'accuracy_m': 5+car['index'] % 6,
                'speed_mps': payload['MCU Speed']/3.6, 'tracking_state': 'ready',
                'idempotency_key': self.run_id+'-'+str(car['index'])+'-'+payload['eventTime']})

    async def initial_seed(self, client):
        rows = []
        for car in self.cars:
            scenario = car['scenario']
            if scenario == 'invalid_core':
                continue
            for tick in range(21):
                offset = -timedelta(seconds=40) if scenario == 'can_loss' else timedelta()
                rows.append(frame(car['index'], scenario, self.start+offset, tick))
        for offset in range(0, len(rows), 250):
            response = await self.call(client, 'initial_ingest', 'POST', '/api/v1/telemetry/evify/bulk', payload=rows[offset:offset+250])
            if response is None or response.status_code != 200:
                raise RuntimeError('Initial telemetry seed failed; inspect auxiliary samples')
        # Phone fixes cover the original 40-second CAN-loss anchor continuously.
        for offset in range(0, 9):
            await asyncio.gather(*(self.gps(client, car, frame(car['index'], car['scenario'],
                self.start-timedelta(seconds=40), 20+offset)) for car in self.cars if car['scenario'] == 'can_loss'))

    async def sensors(self, client, stop):
        last_tick = 20
        while not stop.is_set():
            tick = int((datetime.utcnow()-self.start).total_seconds()//5)
            if tick > last_tick:
                rows, locations, invalid = [], [], []
                for current in range(last_tick+1, tick+1):
                    for car in self.cars:
                        data = frame(car['index'], car['scenario'], self.start, current)
                        if car['scenario'] == 'invalid_core':
                            if current == tick: invalid.append((car, data))
                        elif car['scenario'] != 'can_loss' or current >= 32:
                            rows.append(data)
                        if current == tick:
                            locations.append((car, data))
                for offset in range(0, len(rows), 250):
                    await self.call(client, 'telemetry', 'POST', '/api/v1/telemetry/evify/bulk', payload=rows[offset:offset+250])
                for car, data in invalid:
                    await self.call(client, 'invalid_core_ingest', 'POST', '/api/v1/telemetry/evify', car=car, payload={'payload': data})
                await asyncio.gather(*(self.gps(client, car, data) for car, data in locations))
                await asyncio.gather(*(self.infer(client, car) for car in self.cars))
                last_tick = tick
            try:
                await asyncio.wait_for(stop.wait(), timeout=.25)
            except asyncio.TimeoutError:
                pass

    async def decisions(self, client, concurrency, seconds):
        self.phase = f'concurrency_{concurrency}'
        until = perf_counter()+seconds
        async def worker(number):
            count = number
            while perf_counter() < until:
                vehicle_index, operation = decision_selection(count, len(self.cars))
                car = self.cars[vehicle_index]
                if operation == 'status':
                    path, body, method = '/api/v1/predictions/'+car['vehicle_id']+'/status', None, 'GET'
                elif operation == 'route':
                    path, body, method = '/api/v1/routes/score', {'vehicle_id': car['vehicle_id'],
                        'destination': {'lat': 21.20, 'lng': 72.85}}, 'POST'
                elif operation == 'charging':
                    path, body, method = '/api/v1/chargers/recommend', {'vehicle_id': car['vehicle_id'],
                        'driver_id': car['driver_id'], 'lat': 21.17, 'lng': 72.83, 'soc': 100,
                        'destination_km': 8, 'available_time_min': 15}, 'POST'
                else:
                    path, body, method = '/api/v1/intelligence/drivers/'+car['driver_id']+'/live-decision', {
                        'destination': {'lat': 21.20, 'lng': 72.85}}, 'POST'
                await self.call(client, operation, method, path, car=car, payload=body, measured=True)
                count += concurrency
                await asyncio.sleep(.05)
        await asyncio.gather(*(worker(index) for index in range(concurrency)))

    async def exercise(self):
        # IAM is validated separately from the app bearer token.
        identity = fetch_id_token(Request(), self.url)
        stop = asyncio.Event()
        async with httpx.AsyncClient(base_url=self.url, timeout=20, headers={
                'X-Serverless-Authorization': 'Bearer '+identity}, limits=httpx.Limits(max_connections=24)) as client:
            cold = perf_counter(); health = await client.get('/health'); health.raise_for_status()
            self.health_data = health.json(); self.first_health_ms = (perf_counter()-cold)*1000
            auth_check = await client.get('/api/v1/vehicles')
            if auth_check.status_code != 401:
                raise RuntimeError('Demo API did not enforce application authentication')
            login = await client.post('/api/v1/auth/login', json={'email': DEMO_EMAIL, 'password': os.environ['DEMO_LOAD_PASSWORD']})
            login.raise_for_status(); self.operator_token = login.json()['data']['access_token']
            await self.initial_seed(client)
            sensor_task = asyncio.create_task(self.sensors(client, stop))
            try:
                await asyncio.sleep(15)
                for concurrency, seconds in ((1, 30), (4, 120), (8, 30)):
                    if sensor_task.done():
                        break
                    await self.decisions(client, concurrency, seconds)
            finally:
                stop.set()
                results = await asyncio.gather(sensor_task, return_exceptions=True)
                self.background_errors = [type(value).__name__ for value in results if isinstance(value, BaseException)]
            metric_response = await self.call(client, 'metrics', 'GET', '/api/v1/predictions/supervisor/metrics')
            self.metrics = metric_response.json().get('data') if metric_response is not None else None

    async def run(self):
        self.health_data, self.first_health_ms, self.metrics = {}, None, None
        self.terminal_errors = []
        try:
            await self.exercise()
        except Exception as exc:
            # Preserve partial samples on initial seed, sensor or client failure.
            self.terminal_errors.append(type(exc).__name__)
        grouped = {phase: summarize_samples([row for row in self.samples if row['phase'] == phase])
                   for phase in sorted({row['phase'] for row in self.samples})}
        unsafe = sum(row['unsafe'] for row in self.samples+self.aux)
        normal = grouped.get('concurrency_4', {})
        coverage = {mode: sum(row['mode'] == mode for row in self.samples) for mode in ('verified', 'estimated', 'unavailable', 'fault')}
        integrity = workload_integrity(self.aux)
        passed = set(normal) == {'status', 'route', 'charging', 'live'} and all(coverage.values()) and all(row['within_latency_targets'] and row['statuses'] == {'200': sum(row['statuses'].values())}
                for row in normal.values()) and unsafe == 0 and integrity['passed'] and not self.background_errors and not self.terminal_errors
        report = {'run_id': self.run_id, 'synthetic_only': True, 'service_url': self.url,
            'image_revision': os.getenv('DEMO_CODE_REVISION'), 'generated_at_utc': iso(datetime.utcnow()),
            'first_health_client_ms': round(self.first_health_ms, 3) if self.first_health_ms is not None else None,
            'cold_start_proven': False, 'health': self.health_data, 'vehicles': len(self.cars),
            'scenario_counts': dict(Counter(car['scenario'] for car in self.cars)),
            'workload': 'closed-loop clients, 50ms think time; 1x30s, 4x120s, 8x30s; 5s simulated sensors with actual HTTP ingest/inference/GPS',
            'targets': {'p90_ms': 100, 'p95_ms': 200, 'issuance_deadline_ms': 200},
            'phases': grouped, 'scenarios': {scenario: summarize_samples([row for row in self.samples if row['scenario'] == scenario])
                for scenario in sorted({row['scenario'] for row in self.samples})},
            'auxiliary': summarize_samples(self.aux), 'unsafe_approvals': unsafe,
            'inference_outcomes': dict(Counter(row.get('inference_status') for row in self.aux if row['operation'] == 'inference')),
            'mode_counts': dict(Counter(row['mode'] for row in self.samples)),
            'required_mode_coverage': coverage,
            'background_errors': self.background_errors, 'terminal_errors': self.terminal_errors,
            'mixed_workload_integrity': integrity, 'single_replica_metrics_snapshot': self.metrics,
            'strict_normal_load_passed': passed,
            'versions': {name: importlib.metadata.version(name) for name in ('fastapi', 'sqlalchemy', 'torch', 'scikit-learn', 'httpx')},
            'limitations': ['synthetic five-second cadence is not V4.1 training validation',
                'no verified road/charger provider context; approvals must remain withheld',
                'IAM and signed JWT/DB authorization included; external Google/Supabase interactive sign-in excluded',
                'Redis not configured; metrics snapshot is process-local',
                'no physical vehicle, accuracy, WAN or sustained open-loop capacity qualification']}
        bucket = storage.Client().bucket(os.environ['DEMO_REPORT_BUCKET'])
        prefix = 'ev-supervisor/'+self.run_id
        bucket.blob(prefix+'/samples.jsonl').upload_from_string('\n'.join(json.dumps(row) for row in self.samples+self.aux), content_type='application/x-ndjson')
        bucket.blob(prefix+'/report.json').upload_from_string(json.dumps(report, indent=2), content_type='application/json')
        print(json.dumps({'report_uri': 'gs://'+bucket.name+'/'+prefix+'/report.json',
            'strict_normal_load_passed': passed, 'unsafe_approvals': unsafe, 'samples': len(self.samples), 'phases': grouped}))
        # Findings are report results, not an excuse to lose the report by retrying.
        return 0


if __name__ == '__main__':
    logging.basicConfig(level=logging.WARNING)
    parser = argparse.ArgumentParser(); parser.add_argument('--url', required=True)
    raise SystemExit(asyncio.run(Workload(parser.parse_args().url).run()))
