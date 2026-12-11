"""Explainable pilot smoothness score; not a crash-risk or insurer-approved rating."""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

VERSION = 'driving-smoothness-v1'


def rate_components(braking_per_hour, acceleration_per_hour):
    """Shared arithmetic for qualified observations and explicitly assumed event rates."""
    components=[]
    for label,rate,weight,cap in [('Braking',braking_per_hour,12,60),('Acceleration',acceleration_per_hour,8,40)]:
        penalty=min(Decimal(cap),rate*weight).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)
        components.append(dict(label=label,per_hour=str(rate.quantize(Decimal('.0001'),rounding=ROUND_HALF_UP)),weight=weight,cap=cap,penalty=str(penalty)))
    value=(100-sum(Decimal(c['penalty']) for c in components)).quantize(Decimal('.1'),rounding=ROUND_HALF_UP)
    return dict(value=float(value),style='Smooth' if value>=80 else 'Normal' if value>=60 else 'Harsh',components=components)


def driving_score(braking, acceleration, moving_seconds, trips, *, qualified, provenance):
    result = dict(version=VERSION, value=None, out_of=100, style='Not scored',
                  provenance=provenance, state='insufficient_data',
                  reason='At least one hour of qualified moving exposure is required.',
                  moving_seconds=moving_seconds, eligible_trips=trips,
                  braking_events=braking, acceleration_events=acceleration,
                  components=[], method='100 − braking penalty − acceleration penalty, rounded to one decimal. Braking penalty = min(60, braking events/hour × 12). Acceleration penalty = min(40, acceleration events/hour × 8).',
                  limitations='Pilot smoothness indicator from braking and acceleration only; not an accident probability, overspeed judgement or insurer rating.')
    try:
        b, a, seconds, count = (Decimal(str(v)) for v in (braking, acceleration, moving_seconds, trips))
        if any(not v.is_finite() or v < 0 for v in (b, a, seconds, count)) or any(v != v.to_integral_value() for v in (b, a, count)):
            return result
    except (ValueError, TypeError, InvalidOperation):
        return result
    if not qualified:
        result['reason']='Driving evidence is incomplete, pending or not attributable to this driver.'
        return result
    if seconds < 3600 or count < 1:
        return result
    hours=seconds/3600
    calculated=rate_components(b/hours,a/hours)
    for component,events in zip(calculated['components'],(b,a)):component['events']=int(events)
    result.update(**calculated,state='available',reason='Qualified braking and acceleration exposure.')
    return result
