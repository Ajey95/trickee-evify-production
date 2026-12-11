from datetime import datetime
from app.models.finance import FinanceInsuranceDecision, FinanceAssessment
from app.services.finance_ingest import digest
from app.services.insurer_rules import supported as valid_rules, normalized, quote


def payment_summary(db, plan, as_of=None):
    if not plan:
        return None
    as_of = as_of or datetime.utcnow()
    decisions = (
        db.query(FinanceInsuranceDecision)
        .filter_by(partner_id=plan.partner_id, asset_id=plan.asset_id, plan_id=plan.id)
        .filter(FinanceInsuranceDecision.effective_at <= as_of)
        .order_by(
            FinanceInsuranceDecision.effective_at.desc(),
            FinanceInsuranceDecision.created_at.desc(),
        )
        .all()
    )
    approved = decisions[0] if decisions else None
    premium = approved.approved_premium if approved else plan.premium
    total = (
        plan.loan_monthly + premium
        if plan.frequency == "monthly"
        and plan.loan_monthly is not None
        and premium is not None
        and plan.effective_at <= as_of
        else None
    )
    return {
        "policy_id": plan.id,
        "policy_reference": plan.policy_reference,
        "policy_provenance": (plan.rules or {}).get("provenance", "supplied")
        if isinstance(plan.rules, dict)
        else "supplied",
        "provider_execution": False,
        "insurer": plan.insurer,
        "currency": plan.currency,
        "frequency": plan.frequency,
        "loan_monthly": float(plan.loan_monthly)
        if plan.loan_monthly is not None
        else None,
        "current_premium": float(plan.premium) if plan.premium is not None else None,
        "approved_premium": float(approved.approved_premium) if approved else None,
        "monthly_total": float(total) if total is not None else None,
        "effective_at": approved.effective_at.isoformat()
        if approved
        else plan.effective_at.isoformat(),
        "source_reference": plan.source_reference,
    }


def assess(db, scope, asset, metrics, plan, start, end):
    rules = plan.rules if plan else None
    state = (
        "review_required" if metrics["quality"]["sample_count"] else "insufficient_data"
    )
    reasons = ["Insurer recommendation rules have not been supplied"]
    proposed = None
    if rules and not valid_rules(rules, "finance_observations"):
        state = "insufficient_data"
        reasons = ["This policy requires a supported purpose and attributable evidence"]
    elif rules:
        rules = normalized(rules)
        attribution_ok = asset.driver_verified or not rules.get(
            "require_verified_driver", True
        )
        supported = []
        for rule in rules["conditions"]:
            metric = metrics["metrics"].get(rule["metric"], {})
            if (
                attribution_ok
                and metric.get("sample_count", 0) >= rules["min_samples"]
                and metric.get("observed_days", 0) >= rules["min_days"]
                and isinstance(metric.get("value"), (int, float))
            ):
                supported.append((rule, metric))
        if not supported:
            state = "insufficient_data"
            reasons = [
                "The rule-specific metric samples/days or verified driver attribution are insufficient"
            ]
        else:
            reasons = ["No insurer condition matched; review required"]
            for rule, metric in supported:
                value = metric["value"]
                matches = (
                    value >= rule["threshold"]
                    if rule["op"] == "gte"
                    else value <= rule["threshold"]
                )
                if matches:
                    state = rule["outcome"]
                    reasons = [rule["reason"]]
                    if (
                        plan.premium is not None
                        and rule.get("premium_multiplier") is not None
                    ):
                        proposed = str(quote(plan.premium, rule["premium_multiplier"]))
                    break
    # A rejected direct import can contain non-JSON numerics. Preserve a stable audit fingerprint without using them as evidence.
    if rules and not valid_rules(rules, "finance_observations"):
        rules = {
            "version": str(rules.get("version", "invalid"))[:80]
            if isinstance(rules, dict)
            else "invalid",
            "invalid_rule_digest": digest(str(rules)),
        }
    version = (
        str(rules.get("version", "invalid"))[:80]
        if isinstance(rules, dict)
        else "unconfigured"
    )
    h = digest(
        {
            "inputs": metrics["input_hash"],
            "assessment_semantics": "exact-premium-v3",
            "rules": rules,
            "plan": plan.id if plan else None,
            "start": start,
            "end": end,
        }
    )
    payload = {
        "state": state,
        "reasons": reasons,
        "rule_version": version,
        "proposed_premium": proposed,
        "currency": plan.currency if plan else None,
        "archetype": metrics["archetype"],
        "archetype_purpose": "battery_energy_context",
        "rule_provenance": rules.get("provenance", "supplied")
        if isinstance(rules, dict)
        else None,
        "quality": metrics["quality"],
        "evidence_event_ids": metrics["event_ids"],
        "input_hash": metrics["input_hash"],
    }
    row = (
        db.query(FinanceAssessment)
        .filter_by(
            partner_id=scope.partner_id,
            asset_id=asset.id,
            input_hash=h,
            rule_version=version,
        )
        .first()
    )
    if not row:
        row = FinanceAssessment(
            partner_id=scope.partner_id,
            asset_id=asset.id,
            start_at=start,
            end_at=end,
            input_hash=h,
            rule_version=version,
            payload=payload,
        )
        db.add(row)
        db.flush()
    return {
        **row.payload,
        "proposed_premium": float(row.payload["proposed_premium"])
        if row.payload.get("proposed_premium") is not None
        else None,
        "id": row.id,
        "computed_at": row.created_at.isoformat() + "Z",
        "superseded": row.superseded,
    }
