from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.models import ChargingDecisionRecord, NudgeEvent, OrderAssignmentDecision, User
from app.services.decision_latency import (
    decision_payload_authorizes,
    register_decision_delivery,
    withhold_evidence_authorization,
)
from app.services.guarded_decisions import recheck_decision_subject


def _driver_identifier(driver: dict[str, Any] | None) -> str | None:
    if not driver:
        return None
    return str(driver.get("id") or driver.get("driver_id") or driver.get("driver_code") or "") or None


def persist_order_assignment(
    db: Session,
    *,
    user: User,
    available_drivers: list[dict[str, Any]],
    order: dict[str, Any],
    result: dict[str, Any],
    request=None,
) -> OrderAssignmentDecision:
    authorizing = result.get("decision_authorized") is True
    assigned = {} if authorizing else result.get("assigned_driver") or {}
    request_drivers = [{key: value for key, value in item.items() if key != "supervision"} for item in available_drivers]
    record = OrderAssignmentDecision(
        fleet_id=user.fleet_id,
        order_id=order.get("order_id"),
        assigned_driver_id=_driver_identifier(assigned),
        strategy="awaiting_delivery" if authorizing else assigned.get("strategy") or result.get("reason"),
        restaurant_wait_min=order.get("restaurant_wait_min"),
        delivery_distance_km=order.get("delivery_distance_km"),
        required_range_km=assigned.get("required_range_km"),
        assignment_score=assigned.get("assignment_score"),
        request_payload={"available_drivers": request_drivers, "order": order},
        result_payload=(
            {"decision_authorized": False, "assigned_driver": None}
            if authorizing else withhold_evidence_authorization(result)
        ),
        outcome="pending_delivery" if authorizing else "withheld",
    )
    db.add(record)
    db.flush()
    if authorizing and request is not None:
        record_id = record.id

        def finalize(audit, issued_at, expires_at):
            delivered = audit.get(OrderAssignmentDecision, record_id)
            if delivered is None or delivered.outcome != "pending_delivery":
                return
            selected = result["assigned_driver"]
            delivered.assigned_driver_id = _driver_identifier(selected)
            delivered.strategy = selected.get("strategy") or result.get("reason")
            delivered.required_range_km = selected.get("required_range_km")
            delivered.assignment_score = selected.get("assignment_score")
            delivered.result_payload = _issued_result(result, issued_at, expires_at)
            delivered.outcome = "issued"

        selected = result["assigned_driver"]
        register_decision_delivery(
            request, db, finalize,
            verify=lambda audit: recheck_decision_subject(audit, selected["supervision"], selected.get("driver_id")),
        )
    return record


def _issued_result(result, issued_at, expires_at):
    return {**result, "issued_at": issued_at.isoformat() + "Z",
            "approval_expires_at": expires_at.isoformat() + "Z"}


def _add_charging_nudge(db, driver, result):
    if result.get("message"):
        db.add(NudgeEvent(
            driver_id=driver.get("id") or driver.get("driver_id"),
            vehicle_id=driver.get("vehicle_id"), nudge_type="charging_decision",
            channel="dashboard", message=result["message"], payload=result, status="created",
        ))


def persist_charging_decision(
    db: Session,
    *,
    driver: dict[str, Any],
    order: dict[str, Any],
    result: dict[str, Any],
    request=None,
) -> ChargingDecisionRecord:
    # A withheld charging recommendation can still carry a permitted road route.
    authorizing = decision_payload_authorizes(result)
    record = ChargingDecisionRecord(
        driver_id=_driver_identifier(driver),
        vehicle_id=driver.get("vehicle_id"),
        order_id=order.get("order_id"),
        chosen_option="UNAVAILABLE" if authorizing else result["chosen_option"],
        message="Decision delivery has not been confirmed." if authorizing else result["message"],
        selected_charger=None if authorizing else result.get("selected_charger"),
        wait_window=None if authorizing else result.get("wait_window"),
        request_payload={"driver": driver, "order": order},
        result_payload=(
            {"decision_authorized": False, "chosen_option": "UNAVAILABLE"}
            if authorizing else withhold_evidence_authorization(result)
        ),
        outcome="pending_delivery" if authorizing else "withheld",
    )
    db.add(record)
    db.flush()
    if authorizing and request is not None:
        record_id = record.id

        def finalize(audit, issued_at, expires_at):
            delivered = audit.get(ChargingDecisionRecord, record_id)
            if delivered is None or delivered.outcome != "pending_delivery":
                return
            delivered.chosen_option = result["chosen_option"]
            delivered.message = result["message"]
            delivered.selected_charger = result.get("selected_charger")
            delivered.wait_window = result.get("wait_window")
            delivered.result_payload = _issued_result(result, issued_at, expires_at)
            delivered.outcome = "issued"
            _add_charging_nudge(audit, driver, delivered.result_payload)

        register_decision_delivery(
            request, db, finalize,
            verify=lambda audit: recheck_decision_subject(audit, result["supervision"], driver.get("driver_id")),
        )
    elif not authorizing:
        _add_charging_nudge(db, driver, record.result_payload)
    return record
