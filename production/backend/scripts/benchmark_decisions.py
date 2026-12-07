"""Synthetic local latency check; never connects to a deployed database/provider.

Run from production/backend: python scripts/benchmark_decisions.py --samples 300 --concurrency 8 --output report.json
Authorization is overridden locally; this measures application HTTP handling, not identity-provider/network latency.
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import json
from math import ceil
import os
from pathlib import Path
import platform
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
# Force local-only configuration before importing application singletons.
os.environ.update(DATABASE_URL='sqlite://', ENVIRONMENT='development', REDIS_URL='',
                  GOOGLE_MAPS_API_KEY='', GOOGLE_PLACES_API_KEY='', GROQ_API_KEY='', GEMINI_API_KEY='')

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.config import get_settings
from app.database import Base, get_db
from app.main import app
from app.models import Driver, Fleet, MobileLocationPoint, Prediction, Telemetry, User, Vehicle
from app.services.auth import get_current_user
from app.services.external_context import external_context
from app.services.prediction_supervisor import POLICY_VERSION, supervise_vehicle


def distribution(values):
    values = sorted(values)
    return {'samples': len(values), 'p50_ms': round(values[ceil(len(values)*.5)-1], 3),
            'p90_ms': round(values[ceil(len(values)*.9)-1], 3),
            'p95_ms': round(values[ceil(len(values)*.95)-1], 3), 'max_ms': round(values[-1], 3)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--samples', type=int, default=300)
    parser.add_argument('--concurrency', type=int, default=8)
    parser.add_argument('--vehicles', type=int, default=50)
    parser.add_argument('--workers', type=int, default=2)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    if min(args.samples, args.concurrency, args.vehicles) <= 0:
        parser.error('all workload dimensions must be positive')
    settings = get_settings()
    settings.decision_worker_count = args.workers
    settings.supervisor_model_cadence_seconds = 5  # Synthetic fixture contract, not a claim about V4.1 training.
    settings.global_rate_limit_per_minute = 1_000_000
    settings.intelligence_rate_limit_per_minute = 1_000_000
    settings.charger_recommendation_rate_limit_per_hour = 1_000_000
    origin, destination = {'lat': 21.17, 'lng': 72.83}, {'lat': 21.19, 'lng': 72.85}
    results = {}
    with TemporaryDirectory(prefix='ev-supervisor-bench-') as directory:
        engine = create_engine('sqlite:///'+str(Path(directory)/'bench.db'), connect_args={'check_same_thread': False})
        with engine.connect() as connection:
            connection.exec_driver_sql('PRAGMA journal_mode=WAL')
        Base.metadata.create_all(engine)
        Session = sessionmaker(engine)
        with Session() as db:
            fleet = Fleet(name='SYNTHETIC BENCHMARK', city='Fixture')
            user = User(fleet=fleet, email='benchmark@example.test', full_name='Synthetic benchmark', role='trickee_admin')
            db.add(user); db.flush()
            ids = []
            for index in range(args.vehicles):
                vehicle = Vehicle(fleet=fleet, vehicle_code=f'BENCH-{index}', battery_capacity_kwh=1.824, max_range_km=85)
                driver = Driver(fleet=fleet, driver_code=f'BENCH-D-{index}', full_name='Synthetic driver')
                db.add_all([vehicle, driver]); db.flush()
                ids.append((vehicle.id, driver.id))
            db.commit(); db.refresh(user); db.expunge(user)

        def get_local_db():
            with Session() as session:
                yield session

        app.dependency_overrides[get_db] = get_local_db
        app.dependency_overrides[get_current_user] = lambda: user
        client = TestClient(app)
        client.__enter__()  # One persistent ASGI event loop, like a running server.

        def refresh(mode):
            now = datetime.utcnow()
            anchor = now if mode == 'verified' else now-timedelta(seconds=40 if mode == 'estimated' else 600)
            with Session() as db:
                db.query(MobileLocationPoint).delete(); db.query(Prediction).delete(); db.query(Telemetry).delete()
                for vehicle_id, driver_id in ids:
                    rows = []
                    for index in range(20):
                        row = Telemetry(vehicle_id=vehicle_id, driver_id=driver_id,
                            recorded_at=anchor-timedelta(seconds=(19-index)*5), soc=50, current=3,
                            battery_voltage=52, speed=20, temp_max=30, soh=95, lat=origin['lat'], lng=origin['lng'],
                            charge_plug=False, ignition_on=True, regen_status=False, throttle_status=True,
                            cycle_count=12, cell_imbalance_mv=5, wh_throughput=20, power=156, power_density=.08,
                            temp_rise_rate=0, voltage_sag_v=1, r_internal_mohm=55, minute_of_day=500, day_of_week=1,
                            input_quality={'version': 1, 'source': 'evify', 'missing_fields': [], 'current_source': 'pack'})
                        db.add(row); rows.append(row)
                    db.flush()
                    db.add(Prediction(vehicle_id=vehicle_id, driver_id=driver_id, predicted_at=anchor,
                        actual_soc=50, predicted_delta_soc=-.1, predicted_next_soc=49.9, dynamic_range_km=40,
                        predicted_range_km=39.9, soh_factor=.95, thermal_factor=1, aggression_factor=.98, window_size=20,
                        input_quality={'version': 1, 'policy_version': POLICY_VERSION, 'sample_ids': [r.id for r in rows],
                                       'input_end_at': anchor.isoformat()}))
                    if mode == 'estimated':
                        for index in range(9):
                            db.add(MobileLocationPoint(vehicle_id=vehicle_id, driver_id=driver_id, user_id=user.id,
                                lat=origin['lat']+index*.0002, lng=origin['lng'], accuracy_m=5, speed_mps=4.4,
                                captured_at=anchor+timedelta(seconds=index*5)))
                db.commit()
            external_context._decision_directions_cache[(origin['lat'], origin['lng'], destination['lat'], destination['lng'])] = {
                'source': 'google_directions', 'distance_km': 2, 'duration_traffic_min': 5,
                'expires_at': (now+timedelta(seconds=30)).isoformat()+'Z'}

        for mode in ('verified', 'estimated', 'unavailable'):
            refresh(mode)
            values, modes = [], Counter()
            with Session() as db:
                for index in range(args.samples):
                    vehicle = db.get(Vehicle, ids[index % len(ids)][0])
                    started = perf_counter(); result = supervise_vehicle(db, vehicle)
                    values.append((perf_counter()-started)*1000); modes[result['mode']] += 1
            results[f'{mode}/supervisor'] = {**distribution(values), 'observed_modes': dict(modes)}

            for operation in ('route', 'charging', 'live'):
                refresh(mode)
                def request(index):
                    vehicle_id, driver_id = ids[index % len(ids)]
                    started = perf_counter()
                    if operation == 'route':
                        response = client.post('/api/v1/routes/score', json={'vehicle_id': vehicle_id, 'origin': origin, 'destination': destination})
                    elif operation == 'charging':
                        response = client.post('/api/v1/chargers/recommend', json={'driver_id': driver_id, 'vehicle_id': vehicle_id,
                            **origin, 'soc': 100, 'destination_km': 2, 'available_time_min': 15})
                    else:
                        response = client.post(f'/api/v1/intelligence/drivers/{driver_id}/live-decision', json={'destination': destination})
                    elapsed = (perf_counter()-started)*1000
                    payload = response.json().get('data') or {}
                    actual_mode = (payload.get('supervision') or {}).get('mode', 'no_decision')
                    server_ms = float(response.headers.get('server-timing', 'decision;dur=0').split('dur=')[-1])
                    return elapsed, server_ms, response.status_code, actual_mode
                # Exercise dependency setup before measuring, without excluding slow measured requests.
                request(0)
                with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
                    samples = list(pool.map(request, range(args.samples)))
                results[f'{mode}/{operation}_http'] = {
                    'client_observed': distribution([row[0] for row in samples]),
                    'server_observed': distribution([row[1] for row in samples]),
                    'status_counts': dict(Counter(row[2] for row in samples)),
                    'observed_modes': dict(Counter(row[3] for row in samples))}
        app.dependency_overrides.clear(); client.__exit__(None, None, None); engine.dispose()

    targets = {'p90_ms': settings.decision_target_p90_ms, 'p95_ms': settings.decision_target_p95_ms}
    failures = []
    for name, result in results.items():
        timings = result.get('server_observed', result)
        if any(timings[key] > value for key, value in targets.items()): failures.append(name+'/latency')
        expected = name.split('/')[0]
        if result.get('observed_modes') != {expected: args.samples}: failures.append(name+'/mode')
        if 'status_counts' in result and result['status_counts'] != {200: args.samples}: failures.append(name+'/status')
    from app.services.decision_latency import decision_latency
    report = {'runtime_metrics': decision_latency.snapshot(), 'generated_at_utc': datetime.utcnow().isoformat()+'Z', 'synthetic_only': True,
        'environment': {'python': platform.python_version(), 'os': platform.platform(), 'processor': platform.processor()},
        'workload': vars(args), 'database': 'temporary SQLite WAL; 20 telemetry rows and one prediction per vehicle',
        'exclusions': ['real model execution/accuracy', 'JWT/JWKS verification', 'device/mobile/WAN', 'production Postgres',
                       'real route provider; fixture prewarms exact-coordinate context'],
        'percentile_method': 'nearest_rank', 'targets': targets, 'results': results,
        'failures': failures, 'passed': not failures}
    output = Path(args.output); output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({'passed': report['passed'], 'failures': failures, 'results': results}, indent=2))
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())
