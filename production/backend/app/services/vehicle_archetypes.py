"""One presentation/planning archetype; financial scores and stored profiles stay intact."""
from decimal import Decimal as D, InvalidOperation
from app.services.driving_score import driving_score

VERSION = 'dataset-vehicle-archetypes-v1'
STYLE_FACTORS = {'smooth': D('1'), 'mixed': D('1.1'), 'harsh': D('1.25')}
LABELS = {'smooth': 'Smooth', 'mixed': 'Mixed', 'harsh': 'Harsh'}
# Retained 20-account planning profiles. Used only when exposure inputs are missing.
DATASET_STYLES = {
    'ckiv000000405': 'mixed', 'ckiv000000518': 'mixed', 'ckiv000000725': 'mixed',
    'ckiv000001287': 'mixed', 'ckiv000001346': 'smooth', 'ckiv000001374': 'mixed',
    'ckiv000001432': 'mixed', 'ckiv000001493': 'mixed', 'ckiv000001691': 'mixed',
    'ckiv000001710': 'smooth', 'ckiv000001804': 'mixed', 'ckiv000001968': 'harsh',
    'ckiv000002198': 'smooth', 'ckiv000002217': 'mixed', 'ckiv000002466': 'mixed',
    'ckiv000002742': 'mixed', 'ckiv000003175': 'mixed', 'ckiv000003338': 'mixed',
    'ckiv000003668': 'mixed', 'ckiv000003677': 'mixed',
}


def resolve(profile, code, score=None):
    """Prefer existing profile exposure; never hash a known vehicle into another style."""
    exposure = (profile.get('work_alignment') or {}).get('exposure') or (profile.get('scenario') or {}).get('insurance') or {}
    if score is None:
        trips = exposure.get('eligible_trips', 0)
        try:
            reference=D(str(trips))*720
            if not reference.is_finite() or reference<0:reference=D(0)
        except (ValueError, TypeError, InvalidOperation):reference=D(0)
        score = driving_score(exposure.get('braking_events', 0), exposure.get('acceleration_events', 0),
            exposure.get('moving_seconds', reference), trips, qualified=bool(trips), provenance='declared_scenario')
    key = {'Smooth': 'smooth', 'Normal': 'mixed', 'Mixed': 'mixed', 'Harsh': 'harsh'}.get(score.get('style')) if score.get('state') == 'available' else None
    basis = 'Retained estimated braking/acceleration exposure profile'
    if key is None:
        key = DATASET_STYLES.get(code, 'mixed')
        basis = 'Retained dataset planning profile; missing exposure inputs' if code in DATASET_STYLES else 'Estimated mixed-driving planning default; profile inputs are missing'
    return dict(version=VERSION, style=key, label=key, display_name=LABELS[key], evidence='estimated',
        basis=basis, energy_factor=str(STYLE_FACTORS[key]),
        attribution='Estimated vehicle-level profile; a verified individual-driver classification is not established.')
