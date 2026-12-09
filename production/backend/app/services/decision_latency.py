"""Bounded per-process diagnostic histograms; no vehicle/user metric labels."""
from collections import deque
import logging
from math import ceil
from threading import Lock
from time import perf_counter

from starlette.concurrency import run_in_threadpool

from app.config import get_settings


logger = logging.getLogger(__name__)


def register_decision_delivery(request, db, finalize, *, verify):
    # Use a fresh Session after ASGI delivery. Dependency teardown and the
    # decision worker's Session lifetime must not extend into delivery audit.
    bind = db.get_bind()
    from app.services.serving_access import copy_scope, scoped_session
    scope = copy_scope(db)

    def after_delivery(issued_at, expires_at):
        with scoped_session(bind, scope) as audit:
            finalize(audit, issued_at, expires_at)
            audit.commit()

    def before_delivery():
        with scoped_session(bind, scope) as audit:
            return verify(audit)

    request.state.decision_verify = before_delivery
    request.state.decision_delivered = after_delivery


def _decision_objects(value):
    if isinstance(value, dict):
        yield value
        for item in value.values():
            yield from _decision_objects(item)
    elif isinstance(value, list):
        for item in value:
            yield from _decision_objects(item)


def decision_payload_authorizes(value):
    return any(
        item.get("decision_authorized") is True or item.get("is_feasible") is True
        for item in _decision_objects(value)
    )


def withhold_evidence_authorization(value):
    """Keep informational audit evidence with no current permission to act."""
    if isinstance(value, dict):
        return {
            key: False if key == "can_authorize" else withhold_evidence_authorization(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [withhold_evidence_authorization(item) for item in value]
    return value


class DecisionLatency:
    def __init__(self):
        self._samples = {}
        self._counts = {}
        self._misses = {}
        self._capacity_rejections = 0
        self._lock = Lock()

    def observe(self, operation, elapsed_ms):
        if operation not in {'supervisor', 'route', 'charging', 'live', 'decision_http', 'decision_queue'}:
            return
        with self._lock:
            self._samples.setdefault(operation, deque(maxlen=4096)).append(elapsed_ms)
            self._counts[operation] = self._counts.get(operation, 0)+1
            self._misses[operation] = self._misses.get(operation, 0)+int(elapsed_ms > get_settings().decision_deadline_ms)

    def reject_capacity(self):
        with self._lock:
            self._capacity_rejections += 1

    def snapshot(self):
        settings = get_settings()
        with self._lock:
            result = {}
            for operation, samples in self._samples.items():
                values = sorted(samples)
                p90, p95 = (values[ceil(len(values)*q)-1] for q in (.9, .95))
                result[operation] = {'window_samples': len(values), 'total_samples': self._counts[operation],
                                     'p90_ms': round(p90, 3), 'p95_ms': round(p95, 3),
                                     'deadline_misses_total': self._misses[operation],
                                     'target_p90_ms': settings.decision_target_p90_ms,
                                     'target_p95_ms': settings.decision_target_p95_ms,
                                     'within_targets': p90 <= settings.decision_target_p90_ms and p95 <= settings.decision_target_p95_ms}
        return {'scope': 'process_local_rolling_4096', 'percentile_method': 'nearest_rank', 'capacity_rejections_total': self._capacity_rejections, 'operations': result}


decision_latency = DecisionLatency()


class DecisionLatencyMiddleware:
    """Withhold a late/expired HTTP decision; this cannot guarantee OS scheduling."""
    def __init__(self, app):
        self.app = app
        self._active = 0
        self._admission_lock = Lock()

    @staticmethod
    def _guarded(path):
        return ((path in {'/api/v1/routes/score','/api/v1/routes/reroute','/api/v1/routes/explain'} or path.startswith('/api/v1/routes/journeys/')) or path == '/api/v1/chargers/recommend'
                or path == '/api/v1/notifications/personalize' or path.endswith('/live-decision') or path.endswith('/charging/decision')
                or path.endswith('/orders/assign') or (path.startswith('/api/v1/predictions/') and path.endswith('/status')))

    async def __call__(self, scope, receive, send):
        import json
        # Admission has no waiting queue. The cap is per worker process.
        if scope['type'] != 'http' or not self._guarded(scope.get('path', '')):
            return await self.app(scope, receive, send)
        with self._admission_lock:
            admitted = self._active < get_settings().decision_concurrency_limit
            if admitted:
                self._active += 1
        if not admitted:
            decision_latency.reject_capacity()
            body = json.dumps({'success': False, 'data': None, 'message': 'Decision unavailable',
                               'error': 'decision_capacity_exceeded'}).encode()
            await send({'type': 'http.response.start', 'status': 503, 'headers': [
                (b'content-type', b'application/json'), (b'content-length', str(len(body)).encode()),
                (b'retry-after', b'1'), (b'server-timing', b'decision;dur=0'), (b'x-decision-deadline-missed', b'false')]})
            return await send({'type': 'http.response.body', 'body': body})
        try:
            return await self._handle(scope, receive, send)
        finally:
            with self._admission_lock:
                self._active -= 1

    async def _handle(self, scope, receive, send):
        import json
        from app.services.prediction_supervisor import timestamp, utcnow
        path = scope.get('path', '')
        guarded = self._guarded(path)
        if scope['type'] != 'http' or not guarded:
            return await self.app(scope, receive, send)
        started, messages, body_size = perf_counter(), [], 0

        async def capture(message):
            nonlocal body_size
            if message['type'] == 'http.response.body':
                body_size += len(message.get('body', b''))
            if body_size <= 2_000_000:
                messages.append(message)

        await self.app(scope, receive, capture)
        start_message = next((item for item in messages if item['type'] == 'http.response.start'), None)
        if start_message is None:
            return

        expired = body_size > 2_000_000
        expires_at = None
        fault = None
        if start_message['status'] < 400 and not expired:
            try:
                payload = json.loads(b''.join(item.get('body', b'') for item in messages if item['type'] == 'http.response.body'))
                for item in _decision_objects(payload):
                    if item.get("mode") == "fault" and fault is None:
                        fault = item
                    if item.get("can_authorize") is True:
                        limit = timestamp(item["expires_at"])
                        expires_at = min(expires_at, limit) if expires_at else limit
            except (KeyError, ValueError, TypeError, AttributeError, UnicodeDecodeError):
                expired = True

        request_state = scope.get("state", {})
        verify = request_state.pop("decision_verify", None)
        verification_failed = False
        if (verify and not expired and expires_at and expires_at > utcnow() and start_message["status"] < 400
                and (perf_counter() - started) * 1000 <= get_settings().decision_deadline_ms):
            try:
                state = await run_in_threadpool(verify)
            except Exception:
                logger.exception("Decision delivery safety check failed")
                state = {}
            verification_failed = state.get("can_authorize") is not True
            if state.get("mode") == "fault":
                fault = state

        issued_at = utcnow()
        expired = expired or (expires_at is not None and expires_at <= issued_at)
        elapsed_ms = (perf_counter() - started) * 1000
        decision_latency.observe('decision_http', elapsed_ms)
        late = elapsed_ms > get_settings().decision_deadline_ms
        headers = [(key, value) for key, value in start_message.get('headers', []) if key.lower() not in {b'server-timing', b'x-decision-deadline-missed'}]
        headers += [(b'server-timing', f'decision;dur={elapsed_ms:.3f}'.encode()),
                    (b'x-decision-deadline-missed', b'true' if late else b'false')]
        if (late or expired or verification_failed) and start_message['status'] < 400:
            data = None
            if fault is not None:
                vehicle_id = fault.get("vehicle_id")
                data = {
                    "mode": "fault",
                    "vehicle_id": vehicle_id[:64] if isinstance(vehicle_id, str) else None,
                    "can_authorize": False,
                    "decision_authorized": False,
                    "reason_codes": ["battery_fault_requires_review"],
                    "instruction": "Stop in a safe place and arrange a battery inspection before returning to service.",
                }
            body = json.dumps({'success': False, 'data': data,
                               'message': data["instruction"] if data else 'Decision unavailable',
                               'error': 'decision_deadline_exceeded' if late else 'decision_expired_or_invalid'}).encode()
            headers = [(key, value) for key, value in headers if key.lower() != b'content-length']
            headers.append((b'content-length', str(len(body)).encode()))
            await send({'type': 'http.response.start', 'status': 503, 'headers': headers})
            return await send({'type': 'http.response.body', 'body': body})

        start_message['headers'] = headers
        for message in messages:
            await send(message)

        finalize = request_state.pop("decision_delivered", None)
        if finalize and start_message["status"] < 400 and expires_at:
            try:
                await run_in_threadpool(finalize, issued_at, expires_at)
            except Exception:
                logger.exception("Decision delivered but its audit record could not be finalized")
