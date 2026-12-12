"""Use the activated immutable revision's reporting clock for this portfolio."""
from datetime import datetime,timezone
from app.models.finance import FinanceAsset


def reporting_cutoff(db,partner_id,explicit=None):
    if explicit is not None:return explicit
    if partner_id=='dealer-finance-demo':
        rows=db.query(FinanceAsset.mapping).filter_by(partner_id=partner_id,source='dealer-demo-history').all()
        revisions=[(r[0] or {}).get('dealer_profile',{}).get('work_alignment',{}) for r in rows]
        clocks={r.get('recorded_at') for r in revisions if r.get('version')=='dataset-activity-v2'}
        if revisions and len(clocks)==1 and None not in clocks and all(r.get('version')=='dataset-activity-v2' for r in revisions):
            return datetime.fromisoformat(clocks.pop())
    return datetime.now(timezone.utc)
