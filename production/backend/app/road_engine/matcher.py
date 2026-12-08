"""Pure bounded current-position matcher. No I/O, database, native solve or network."""
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
import math
from .contract import EngineError, Point, utc_time
from .geometry import projection
from .network import Network
from .prepare import PreparedRoute, profile_hash


@dataclass(frozen=True)
class Fix:
    identity: str
    sequence: int
    captured_at: datetime
    point: Point
    accuracy_m: float


@dataclass(frozen=True)
class Observation:
    fix: Fix
    earliest_m: float
    latest_m: float
    earliest_step: int


@dataclass(frozen=True)
class MatchState:
    route_id: str
    binding: str
    last_sequence: int = -1
    last_captured_at: datetime | None = None
    last_identity: str | None = None
    history: tuple[Observation,...] = ()
    recent_identities: tuple[str,...] = ()

    @classmethod
    def empty(cls,route:PreparedRoute,binding:str):
        return cls(route.route_id,binding)


@dataclass(frozen=True)
class DistanceEvidence:
    route_id: str
    graph_sha256: str
    profile: str
    source_at: datetime
    calculated_at: datetime
    fix_identity: str
    fix_sequence: int
    captured_at: datetime
    evaluated_at: datetime
    expires_at: datetime
    earliest_progress_m: float
    remaining_road_m: float
    kind: str = 'engineering_road_distance'
    source: str = 'osm_geofabrik_valhalla'


@dataclass(frozen=True)
class MatchResult:
    reason: str | None
    state: MatchState
    evidence: DistanceEvidence | None = None


def match_position(route:PreparedRoute,network:Network,state:MatchState,fix:Fix,now:datetime,binding:str) -> MatchResult:
    """State must be durably CAS-bound to an authorized generation by Task7.

    Any unavailable result withdraws evidence and clears continuity. The caller
    must recheck actor/epoch/fault/authority at delivery, including a 200ms issue
    limit; this engine cannot make that authorization decision.
    """
    cleared=replace(state,history=())
    def no(reason): return MatchResult(reason,cleared)
    try:
        if not binding or len(binding)>256 or state.binding!=binding or state.route_id!=route.route_id: return no('binding_mismatch')
        if network.dataset!=route.dataset or route.profile_sha256!=profile_hash(route.profile): return no('dataset_mismatch')
        reason=route.dataset.unavailable(now)
        if reason: return no(reason)
        if not utc_time(route.calculated_at) or route.calculated_at>now: return no('calculation_future')
        if not isinstance(fix.identity,str) or not 1<=len(fix.identity)<=128 or type(fix.sequence) is not int or not 0<=fix.sequence<2**63 or not utc_time(fix.captured_at) or not fix.point.valid(): return no('fix_malformed')
        if len(state.recent_identities)>64: return no('matcher_input_limit')
        if fix.sequence<=state.last_sequence or fix.identity==state.last_identity or fix.identity in state.recent_identities or (state.last_captured_at is not None and fix.captured_at<=state.last_captured_at): return no('fix_replayed_or_out_of_order')
        cleared=replace(cleared,last_sequence=fix.sequence,last_captured_at=fix.captured_at,last_identity=fix.identity,recent_identities=(*state.recent_identities,fix.identity)[-64:])
        age=(now-fix.captured_at).total_seconds()
        if age < 0: return no('fix_future')
        if age >= 5: return no('fix_stale')
        if not isinstance(fix.accuracy_m,(int,float)) or isinstance(fix.accuracy_m,bool) or not math.isfinite(fix.accuracy_m) or not 0<fix.accuracy_m<=20: return no('fix_accuracy_invalid')
        if not fix.point.inside(): return no('outside_service_area')
        if len(route.pieces)>20000 or len(state.history)>3: return no('matcher_input_limit')
        radius=fix.accuracy_m+2 # source geometry/receiver rounding allowance
        nearby=network.nearby(fix.point,radius)
        plausible=[]
        identities={p.source.identity for p in route.pieces}
        if any(s.identity not in identities for s in nearby): return no('competing_road_ambiguous')
        for p in route.pieces:
            d,t=projection(fix.point,p.a,p.b)
            if d<=radius:
                along=p.progress_m+t*p.length_m
                slack=math.sqrt(max(0.,radius*radius-d*d))
                plausible.append((max(p.progress_m,along-slack),min(p.progress_m+p.length_m,along+slack),p.step))
        if not plausible: return no('off_route')
        earliest=min(v[0] for v in plausible);latest=max(v[1] for v in plausible)
        if latest-earliest>2*radius+4: return no('route_progress_ambiguous')
        obs=Observation(fix,earliest,latest,min(v[2] for v in plausible))
        history=state.history
        if history:
            previous=history[-1]
            elapsed=(fix.captured_at-previous.fix.captured_at).total_seconds()
            if elapsed>5: history=()
            elif latest<previous.earliest_m or earliest<previous.earliest_m-2: return no('reverse_or_inconsistent_motion')
            elif earliest-previous.latest_m>35*elapsed+3: return no('motion_speed_unresolved')
        history=(*history,obs)[-3:]
        next_state=replace(cleared,history=history)
        if len(history)<3: return MatchResult('continuity_pending',next_state)
        if history[-1].earliest_m-history[0].latest_m<2: return MatchResult('motion_unresolved',next_state)
        remaining=sum(route.step_lengths[obs.earliest_step:])
        evidence=DistanceEvidence(route.route_id,route.dataset.graph_sha256,route.profile,route.dataset.source_at,route.calculated_at,fix.identity,fix.sequence,fix.captured_at,now,min(route.dataset.expires_at,fix.captured_at+timedelta(seconds=5)),earliest,remaining)
        return MatchResult(None,next_state,evidence)
    except EngineError as error: return no(str(error))
    except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError): return no('matcher_input_invalid')
