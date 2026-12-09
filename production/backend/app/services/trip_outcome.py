"""Provider/fallback ETA is ineligible for first-party learning.

A future learned ETA needs qualified completed outcomes and comparable independent
route identity. The legacy personal_factor is retained as historical data only.
"""
from typing import Optional
from sqlalchemy.orm import Session
from app.models.entities import Trip


def update_personal_factor_from_trip(db: Session, trip: Trip, google_eta_min: Optional[float] = None) -> dict:
    return {"status":"skipped","reason":"qualified_first_party_route_outcome_required"}
