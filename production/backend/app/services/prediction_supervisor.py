"""Bounded, deterministic evidence gate shared by inference and decisions.

GPS fallback is informational: its uncertainty is heuristic, not calibrated.
This module never calls an external provider, LLM, or model inference.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import math
from time import perf_counter

from sqlalchemy import bindparam, select
from sqlalchemy.orm import Session, aliased

from app.config import get_settings
from app.models import MobileLocationPoint, Prediction, Telemetry, Vehicle
from app.services.geo import haversine_km
from app.services.soc_quality import is_plausible_soc_transition

POLICY_VERSION = 'ev-supervisor-v1'
MODEL_FIELDS = ('soc', 'current', 'battery_voltage', 'soh', 'power', 'speed', 'ignition_on',
                'charge_plug', 'regen_status', 'throttle_status', 'temp_max', 'temp_rise_rate',
                'cycle_count', 'cell_imbalance_mv', 'wh_throughput', 'r_internal_mohm',
                'voltage_sag_v', 'power_density', 'minute_of_day', 'day_of_week')
CORE_FIELDS = ('soc', 'current', 'battery_voltage', 'speed', 'temp_max', 'soh')


# Reuse statement shapes, never their results. Every execution reads current DB state.
_VEHICLE_ID = bindparam("supervised_vehicle_id")
_CACHED = aliased(Prediction)
_LATEST_PREDICTION_ID = (select(Prediction.id).where(Prediction.vehicle_id == _VEHICLE_ID)
                         .order_by(Prediction.predicted_at.desc()).limit(1).correlate(None).scalar_subquery())
_VEHICLE_SNAPSHOT = (select(Vehicle.id, Vehicle.safety_hold_reason, Vehicle.safety_hold_at,
    Vehicle.safety_reviewed_at, Vehicle.safety_revision, Vehicle.battery_capacity_kwh, Vehicle.max_range_km,
    Vehicle.is_active, Vehicle.deleted_at, _CACHED.id.label("cached_id"), _CACHED.predicted_at.label("cached_at"),
    _CACHED.input_quality.label("cached_quality"), _CACHED.predicted_range_km.label("cached_range"),
    _CACHED.predicted_next_soc.label("cached_soc"))
    .outerjoin(_CACHED, _CACHED.id == _LATEST_PREDICTION_ID).where(Vehicle.id == _VEHICLE_ID))
_WINDOW_SNAPSHOT = (select(*(getattr(Telemetry, field) for field in (*MODEL_FIELDS, 'id', 'recorded_at', 'input_quality', 'lat', 'lng')))
    .where(Telemetry.vehicle_id == _VEHICLE_ID).order_by(Telemetry.recorded_at.desc()).limit(20))
_SAFETY_SNAPSHOT = select(Vehicle.safety_hold_reason, Vehicle.safety_reviewed_at, Vehicle.safety_revision,
    Vehicle.is_active, Vehicle.deleted_at).where(Vehicle.id == _VEHICLE_ID)
_GPS_SNAPSHOT = (select(MobileLocationPoint.lat, MobileLocationPoint.lng, MobileLocationPoint.accuracy_m,
    MobileLocationPoint.source, MobileLocationPoint.tracking_state, MobileLocationPoint.captured_at)
    .where(MobileLocationPoint.vehicle_id == _VEHICLE_ID,
           MobileLocationPoint.captured_at >= bindparam("anchor_at"),
           MobileLocationPoint.captured_at <= bindparam("gps_cutoff"))
    .order_by(MobileLocationPoint.captured_at).limit(257))


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def timestamp(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace('Z', '+00:00'))
    return value.astimezone(timezone.utc).replace(tzinfo=None) if value.tzinfo else value


def finite(value):
    return isinstance(value, (float, int)) and math.isfinite(value)


def trusted(row):
    quality = row.input_quality or {}
    return quality.get('version') == 1 and quality.get('source') == 'evify'


def bms_observation_time(row):
    try:
        return timestamp((row.input_quality or {})["bms_observed_at"])
    except (KeyError, ValueError, TypeError, AttributeError):
        return None


def validate_window(rows, *, now=None):
    now, settings = now or utcnow(), get_settings()
    reasons = []
    if len(rows) != 20:
        return ['insufficient_window']
    age = (now - timestamp(rows[-1].recorded_at)).total_seconds()
    if age > settings.supervisor_max_age_seconds:
        reasons.append('stale_telemetry')
    if age < -settings.supervisor_clock_skew_seconds:
        reasons.append('future_telemetry')
    cadence = settings.supervisor_model_cadence_seconds
    if cadence is None:
        reasons.append('model_cadence_unconfigured')
    for index, row in enumerate(rows):
        bms_at = bms_observation_time(row)
        if bms_at is None:
            reasons.append("bms_observation_time_unknown")
        elif (bms_at-timestamp(row.recorded_at)).total_seconds() > settings.supervisor_clock_skew_seconds:
            reasons.append("future_bms_observation")
        elif (timestamp(row.recorded_at)-bms_at).total_seconds() > settings.supervisor_max_age_seconds or (index == len(rows)-1 and (now-bms_at).total_seconds() > settings.supervisor_max_age_seconds):
            reasons.append("stale_bms_signals")
        if not trusted(row):
            reasons.append('unverified_input_provenance')
        if (row.input_quality or {}).get('current_source') == 'mcu_dc':
            reasons.append('unvalidated_current_proxy')
        if any(not finite(getattr(row, field, None)) for field in MODEL_FIELDS):
            reasons.append('missing_or_nonfinite_model_input')
        if not (0 <= row.soc <= 100 and 0 < row.soh <= 100 and 0 < row.battery_voltage <= 2000
                and abs(row.current) <= 150 and 0 <= row.speed <= 180 and -60 <= row.temp_max <= 150):
            reasons.append('implausible_model_input')
        fault_active = (row.input_quality or {}).get("bms_fault_active")
        if row.temp_max >= settings.supervisor_hot_battery_c or fault_active is True:
            reasons.append("battery_fault")
        elif fault_active is not False:
            reasons.append("fault_status_unknown")
        if row.charge_plug is not False:
            reasons.append('charging_or_unknown_charge_state')
        if index:
            previous = rows[index-1]
            previous_bms_at = bms_observation_time(previous)
            if bms_at is not None and previous_bms_at is not None:
                bms_gap = (bms_at-previous_bms_at).total_seconds()
                if bms_gap <= 0 or bms_gap > settings.supervisor_max_gap_seconds:
                    reasons.append('discontinuous_bms_window')
                if cadence is not None and abs(bms_gap-cadence) > cadence * .2:
                    reasons.append('bms_cadence_mismatch')
            gap = (timestamp(row.recorded_at) - timestamp(previous.recorded_at)).total_seconds()
            if gap <= 0 or gap > settings.supervisor_max_gap_seconds:
                reasons.append('discontinuous_window')
            if cadence is not None and abs(gap-cadence) > cadence * .2:
                reasons.append('model_cadence_mismatch')
            if not is_plausible_soc_transition(previous.soc, row.soc, previous.recorded_at, row.recorded_at):
                reasons.append('implausible_soc_transition')
    return sorted(set(reasons))


def guard_decision(result, *, now=None, elapsed_ms=0):
    result = {**result, 'reason_codes': list(result.get('reason_codes', []))}
    if result.get('mode') == 'fault':
        # A fault has no positive permit to expire. Preserve the inspection
        # requirement instead of obscuring it as a generic expired estimate.
        return {**result, 'can_authorize': False, 'range_lower_km': None}
    try:
        expired = timestamp(result['expires_at']) <= (now or utcnow())
    except (ValueError, TypeError, KeyError, AttributeError):
        expired = True
    late = elapsed_ms > get_settings().decision_deadline_ms
    if expired or late:
        result.update(can_authorize=False, mode='unavailable', range_lower_km=None)
        result['reason_codes'] += ['decision_expired'] if expired else ['decision_deadline_exceeded']
    return result


def recheck_vehicle_safety(db, result, *, now=None):
    if result.get("mode") not in {"verified", "estimated"} or not result.get("vehicle_id"):
        return result
    road_valid=None
    if result.get('road_reference') and db.get_bind().dialect.name=='postgresql':
        from app.services.road_authority import delivery_snapshot
        current,road_valid=delivery_snapshot(db,result)
    else:
        current = db.execute(_SAFETY_SNAPSHOT, {"supervised_vehicle_id": result["vehicle_id"]}).first()
    reason = None
    if current is None or current.deleted_at is not None or not current.is_active:
        reason = "vehicle_unavailable"
    elif current.safety_hold_reason:
        reason = "battery_fault_requires_review"
    elif current.safety_revision != result.get("safety_revision"):
        reason = "safety_state_changed"
    elif (current.safety_reviewed_at.isoformat() if current.safety_reviewed_at else None) != result.get("safety_reviewed_at"):
        reason = "safety_review_changed"
    if not reason and result.get('road_reference'):
        from app.services.road_authority import verify_delivery
        if not (road_valid if road_valid is not None else verify_delivery(db,result)): reason='road_generation_or_fix_changed'
    if reason:
        return {**result, "mode": "fault" if current and current.safety_hold_reason else "unavailable",
                "can_authorize": False, "range_lower_km": None,
                "reason_codes": list(result.get("reason_codes", []))+[reason]}
    return guard_decision(result, now=now)


def _base(vehicle, now, reasons):
    return {'vehicle_id': vehicle.id, 'policy_version': POLICY_VERSION,
            'mode': 'unavailable', 'source': None, 'can_authorize': False,
            'evaluated_at': now.isoformat()+'Z', 'expires_at': now.isoformat()+'Z',
            'reason_codes': list(reasons), 'range_lower_km': None,
            'estimated_soc_pct': None, 'input_end_at': None, 'prediction_id': None,
            'confidence': 'unavailable'}


def _gps_fallback(db, vehicle, rows, now, result):
    settings = get_settings()
    anchors = [row for row in rows if trusted(row) and row.charge_plug is False
               and all(finite(getattr(row, field, None)) for field in CORE_FIELDS)
               and 0 <= row.soc <= 100 and row.temp_max < settings.supervisor_hot_battery_c
               and bms_observation_time(row) is not None
               and bms_observation_time(row) <= timestamp(row.recorded_at)+timedelta(seconds=settings.supervisor_clock_skew_seconds)
               and 0 <= (now-bms_observation_time(row)).total_seconds() <= settings.supervisor_anchor_max_age_seconds]
    if not anchors:
        result['reason_codes'].append('no_trusted_soc_anchor')
        return result
    anchor = max(anchors, key=bms_observation_time)
    anchor_at = bms_observation_time(anchor)
    # A known transition into charging/unknown state invalidates an older anchor.
    if any(row.recorded_at >= anchor_at and row.charge_plug is not False for row in rows):
        result['reason_codes'].append('charging_or_unknown_charge_state')
        return result
    if not (finite(vehicle.battery_capacity_kwh) and vehicle.battery_capacity_kwh > 0
            and finite(vehicle.max_range_km) and vehicle.max_range_km > 0):
        result['reason_codes'].append('invalid_vehicle_specs')
        return result
    points = db.execute(_GPS_SNAPSHOT, {"supervised_vehicle_id": vehicle.id, "anchor_at": anchor_at,
        "gps_cutoff": now+timedelta(seconds=settings.supervisor_clock_skew_seconds)}).all()
    if len(points) < 2 or len(points) > 256:
        result['reason_codes'].append('insufficient_or_excess_gps_coverage')
        return result
    if ((points[0].captured_at-anchor_at).total_seconds() > settings.supervisor_gps_max_gap_seconds
            or not 0 <= (now-points[-1].captured_at).total_seconds() <= settings.supervisor_gps_max_age_seconds):
        result['reason_codes'].append('stale_or_uncovered_gps')
        return result
    distance = 0.0
    for index, point in enumerate(points):
        if not (finite(point.accuracy_m) and 0 <= point.accuracy_m <= 30
                and finite(point.lat) and -90 <= point.lat <= 90
                and finite(point.lng) and -180 <= point.lng <= 180
                and point.source == 'android_app' and point.tracking_state == 'ready'):
            result['reason_codes'].append('unusable_gps')
            return result
        if index:
            previous = points[index-1]
            dt = (point.captured_at-previous.captured_at).total_seconds()
            km = haversine_km(previous.lat, previous.lng, point.lat, point.lng)
            if dt <= 0 or dt > settings.supervisor_gps_max_gap_seconds or km*1000/dt > 45:
                result['reason_codes'].append('gapped_or_implausible_gps')
                return result
            distance += km
    elapsed = (now-anchor_at).total_seconds()
    wh_per_km = vehicle.battery_capacity_kwh*1000/vehicle.max_range_km*1.5
    used_wh = distance*wh_per_km + elapsed/3600*40
    soc = max(0, anchor.soc-used_wh/(vehicle.battery_capacity_kwh*10))
    lower_soc = max(0, soc-2-elapsed/60)
    expiry = min(anchor_at+timedelta(seconds=settings.supervisor_anchor_max_age_seconds),
                 points[-1].captured_at+timedelta(seconds=settings.supervisor_gps_max_age_seconds))
    result.update(mode='estimated', source='gps_vehicle_baseline', estimated_soc_pct=round(soc, 3),
                  range_lower_km=round(lower_soc/100*vehicle.battery_capacity_kwh*1000/wh_per_km, 3),
                  expires_at=expiry.isoformat()+'Z', input_end_at=points[-1].captured_at.isoformat()+'Z',
                  confidence='heuristic_unvalidated', anchor_at=anchor_at.isoformat()+'Z')
    result['reason_codes'].append('fallback_informational_only')
    return result


def supervise_vehicle(db: Session, vehicle: Vehicle, *, now=None, _defer_recheck=False):
    from app.services.decision_latency import decision_latency
    started = perf_counter()
    now = timestamp(now) if now else utcnow()
    settings = get_settings()
    original_id = vehicle.id
    vehicle = db.execute(_VEHICLE_SNAPSHOT, {"supervised_vehicle_id": original_id}).first()
    if vehicle is None or vehicle.deleted_at is not None or not vehicle.is_active:
        from types import SimpleNamespace
        return _base(SimpleNamespace(id=original_id), now, ["vehicle_unavailable"])
    # Read only the window contract, not full ORM entities/relationships. This is
    # also immune to a request Session returning an older identity-map snapshot.
    rows = list(reversed(db.execute(_WINDOW_SNAPSHOT, {"supervised_vehicle_id": vehicle.id}).all()))
    reasons = validate_window(rows[-20:], now=now)
    result = _base(vehicle, now, reasons)
    result["safety_revision"] = vehicle.safety_revision
    result["safety_reviewed_at"] = vehicle.safety_reviewed_at.isoformat() if vehicle.safety_reviewed_at else None
    result["location"] = {"lat": rows[-1].lat, "lng": rows[-1].lng} if rows and finite(rows[-1].lat) and finite(rows[-1].lng) and -90 <= rows[-1].lat <= 90 and -180 <= rows[-1].lng <= 180 else None
    recent_fault = bool(vehicle.safety_hold_reason) or any((finite(row.temp_max) and row.temp_max >= settings.supervisor_hot_battery_c)
                       or (row.input_quality or {}).get('bms_fault_active') is True for row in rows)
    if recent_fault:
        result.update(mode='fault', reason_codes=['battery_fault_requires_review'])
    elif not reasons:
        from types import SimpleNamespace
        prediction = SimpleNamespace(id=vehicle.cached_id, predicted_at=vehicle.cached_at,
            input_quality=vehicle.cached_quality, predicted_range_km=vehicle.cached_range,
            predicted_next_soc=vehicle.cached_soc) if vehicle.cached_id else None
        quality = prediction.input_quality if prediction else None
        if not prediction or not quality or quality.get('policy_version') != POLICY_VERSION:
            result['reason_codes'].append('no_verified_prediction')
        elif not -settings.supervisor_clock_skew_seconds <= (now-prediction.predicted_at).total_seconds() <= settings.supervisor_prediction_max_age_seconds:
            result['reason_codes'].append('stale_prediction')
        elif quality.get('safety_revision', 0) != vehicle.safety_revision:
            result['reason_codes'].append('prediction_safety_revision_mismatch')
        elif vehicle.safety_reviewed_at and prediction.predicted_at < vehicle.safety_reviewed_at:
            result['reason_codes'].append('prediction_predates_safety_review')
        elif quality.get('sample_ids') != [row.id for row in rows[-20:]]:
            result['reason_codes'].append('prediction_input_mismatch')
        elif not (finite(prediction.predicted_range_km) and finite(prediction.predicted_next_soc)
                  and 0 <= prediction.predicted_range_km <= vehicle.max_range_km*prediction.predicted_next_soc/100*rows[-1].soh/100+.02
                  and 0 <= prediction.predicted_next_soc <= 100
                  and abs(prediction.predicted_next_soc-rows[-1].soc) <= 5):
            result['reason_codes'].append('implausible_prediction')
        else:
            expiry = min(rows[-1].recorded_at+timedelta(seconds=settings.supervisor_max_age_seconds),
                         bms_observation_time(rows[-1])+timedelta(seconds=settings.supervisor_max_age_seconds),
                         prediction.predicted_at+timedelta(seconds=settings.supervisor_prediction_max_age_seconds))
            # Engineering reserve, not a calibrated probabilistic interval.
            lower = max(0, prediction.predicted_range_km*.8 - vehicle.max_range_km*.1)
            result.update(mode='verified', source='v4.1', can_authorize=True,
                          range_lower_km=round(lower, 3), estimated_soc_pct=prediction.predicted_next_soc,
                          expires_at=expiry.isoformat()+'Z', input_end_at=rows[-1].recorded_at.isoformat()+'Z',
                          bms_observed_at=bms_observation_time(rows[-1]).isoformat()+'Z',
                          prediction_id=prediction.id, confidence='engineering_reserve')
    if result['mode'] == 'unavailable' and rows:
        # A broken time/physical sequence cannot supply a trusted fallback anchor.
        unsafe = {'future_telemetry', 'future_bms_observation', 'implausible_soc_transition', 'implausible_model_input'}
        if not unsafe.intersection(result['reason_codes']):
            result = _gps_fallback(db, vehicle, rows, now, result)
    if not _defer_recheck:
        result = recheck_vehicle_safety(db, result, now=now)
    elapsed_ms = (perf_counter()-started)*1000
    decision_latency.observe('supervisor', elapsed_ms)
    result['latency_ms'] = round(elapsed_ms, 3)
    # Preserve unavailable/fault reasons; only active results have an expiry to enforce.
    return guard_decision(result, now=now, elapsed_ms=elapsed_ms) if result['mode'] in {'verified', 'estimated'} else result
