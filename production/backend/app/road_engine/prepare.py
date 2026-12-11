"""Bounded off-path strict-native proof validation; never invoked by the matcher."""
from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
import math
from .contract import Dataset, EngineError, Point, PROFILES, IMPORT_BOUNDS, utc_time
from .geometry import decode_polyline, distance, projection
from .network import Network, Segment

# Source coordinates are OSM precision7, graph/trace wire geometry precision6.
# Half a polyline6 cell is <0.077m at Surat; retain 0.12m for source/graph
# encoding rounding. A GPS-sized envelope here falsely joins short junction
# segments to adjacent or merging roads. GPS competition uses its own envelope.
SOURCE_TRACE_PRECISION_M = .12


@dataclass(frozen=True)
class Unavailable:
    reason: str


@dataclass(frozen=True)
class TerminalContext:
    point: Point
    country: str
    state: str
    drive_on_right: bool
    timezone: str
    admin_sha256: str
    timezone_sha256: str
    provenance: str


@dataclass(frozen=True)
class RoutePiece:
    source: Segment
    a: Point
    b: Point
    native_id: int
    step: int
    progress_m: float
    length_m: float


@dataclass(frozen=True)
class PreparedRoute:
    route_id: str
    dataset: Dataset
    profile: str
    profile_sha256: str
    calculated_at: datetime
    origin: Point
    destination: Point
    pieces: tuple[RoutePiece,...]
    step_lengths: tuple[float,...]
    length_m: float
    terminal: TerminalContext | None


def profile_options(profile):
    if profile not in PROFILES: raise EngineError('unknown_class')
    # Speed is a test profile, not an inferred vehicle model. No bypass flags.
    options={'use_ferry':0.0,'use_highways':0.0,'use_tolls':0.0}
    if profile=='motor_scooter': options.update(top_speed=45)
    return options


def profile_hash(profile):
    return hashlib.sha256(json.dumps({'engine':'3.9.3','costing':profile,'options':profile_options(profile)},sort_keys=True,separators=(',',':')).encode()).hexdigest()


def prepare_route(*,network:Network,profile:str,graph_sha256:str,route_shape:str,trace:dict,
                  origin:Point,destination:Point,calculated_at:datetime,
                  terminal:TerminalContext | None = None) -> PreparedRoute | Unavailable:
    """Only same-actor strict edge_walk output with the solver's identical shape.

    The caller must supply trusted graph identity and capture native output directly.
    This function does not authenticate a caller or validate vehicle ownership.
    """
    try:
        return _prepare(network,profile,graph_sha256,route_shape,trace,origin,destination,calculated_at,terminal)
    except EngineError as error: return Unavailable(str(error))
    except (ValueError,TypeError,KeyError,IndexError,AttributeError,OverflowError):
        return Unavailable('native_evidence_malformed')


def require(condition,reason):
    if not condition: raise EngineError(reason)


def _prepare(n,profile,graph,shape,trace,origin,destination,calc,terminal):
    reason=n.dataset.unavailable(calc)
    require(reason is None,reason or 'dataset_invalid')
    require(profile in PROFILES,'unknown_class')
    require(graph==n.dataset.graph_sha256,'dataset_mismatch')
    require(origin.inside() and destination.inside(),'outside_service_area')
    require(trace['shape']==shape,'trace_shape_mismatch')
    points=decode_polyline(shape)
    require(all(p.inside(IMPORT_BOUNDS,margin=.0001) for p in points),'cut_edge_unresolved')
    require(distance(points[0],origin)<=8 and distance(points[-1],destination)<=8,'endpoint_unresolved')
    edges=trace['edges'];admins=trace['admins']
    require(isinstance(edges,list) and 0<len(edges)<=4096 and isinstance(admins,list) and len(admins)<=32,'native_evidence_size_limit')
    require(n.complete,'index_incomplete')
    if terminal is not None:
        require(terminal.provenance=='verified_polygon_contains' and terminal.admin_sha256==n.dataset.admin_sha256 and terminal.timezone_sha256==n.dataset.timezone_sha256 and terminal.country=='IN' and terminal.state=='GJ' and terminal.drive_on_right is False and terminal.timezone=='Asia/Kolkata' and distance(terminal.point,points[-1])<=.2,'terminal_context_invalid')
    pieces=[];step_lengths=[];offset=0;position=0.;seen=set();ways=[]
    for step,e in enumerate(edges):
        ident,way=e['id'],e['way_id']
        require(type(ident) is int and ident>0 and ident not in seen and type(way) is int and way>0,'native_identity_invalid')
        seen.add(ident);ways.append(way)
        begin,end=e['begin_shape_index'],e['end_shape_index']
        require(type(begin) is int and type(end) is int and begin==offset and begin<end<len(points),'native_path_disconnected')
        require(e.get('drive_on_right') is False,'driving_side_unresolved')
        node=e['end_node'];ai=node['admin_index']
        require(type(ai) is int and 0<=ai<len(admins),'admin_unresolved')
        require(admins[ai].get('country_code')=='IN' and admins[ai].get('state_code')=='GJ','admin_unresolved')
        tz=node.get('time_zone')
        if tz is None and step==len(edges)-1:
            require(terminal is not None,'terminal_context_missing')
        else: require(tz=='Asia/Kolkata','timezone_unresolved')
        native_length=e['length']*1000
        require(isinstance(native_length,(float,int)) and math.isfinite(native_length) and 0<native_length<100000,'native_length_invalid')
        step_geometry=0.;prev_source=None;prev_forward=None
        for a,b in zip(points[begin:end],points[begin+1:end+1]):
            length=distance(a,b)
            require(length>.01,'native_geometry_invalid')
            midpoint=Point((a.lon+b.lon)/2,(a.lat+b.lat)/2)
            candidates=[]
            for s in n.nearby(midpoint, min(100.,length/2+3),limit=512):
                da,ta=projection(a,s.a,s.b);db,tb=projection(b,s.a,s.b)
                if da<=SOURCE_TRACE_PRECISION_M and db<=SOURCE_TRACE_PRECISION_M and abs(ta-tb)>1e-6:
                    candidates.append((s,ta,tb))
            own=[c for c in candidates if c[0].way_id==way]
            require(len(own)==1,'source_edge_association_unresolved')
            require(len(candidates)==1,'strict_path_ambiguous')
            s,ta,tb=own[0];forward=tb>ta
            reason=n.access(way,profile,forward)
            require(reason is None,reason or 'class_access_unresolved')
            if prev_source is not None and s.identity!=prev_source.identity:
                require(prev_forward==forward and s.offset==prev_source.offset+(1 if forward else -1),'source_path_disconnected')
            prev_source=s;prev_forward=forward
            pieces.append(RoutePiece(s,a,b,ident,step,position,length))
            position+=length;step_geometry+=length
        # Native lengths are rounded to metres; local projection has sub-percent
        # error on this rectangle. Keep the full current native step plus later
        # steps, with explicit rounding/projection slack rather than an ETA.
        require(abs(native_length-step_geometry)<=max(5.,step_geometry*.06),'native_length_mismatch')
        step_lengths.append(max(native_length,step_geometry*1.01)+2)
        offset=end
    require(offset==len(points)-1,'native_path_disconnected')
    for left,right in zip(pieces,pieces[1:]):
        require(distance(left.b,right.a)<.2,'native_path_disconnected')
        if left.source.way_id!=right.source.way_id:
            common=set((left.source.start_node,left.source.end_node)).intersection((right.source.start_node,right.source.end_node))
            require(bool(common),'source_path_disconnected')
    reason=n.check_turns(tuple(ways),profile)
    require(reason is None,reason or 'turn_restriction_unresolved')
    # Both endpoints must be supported by exactly the requested road, without a
    # hidden nearby carriageway/deck. A curb selection needs a future explicit API.
    for p,piece in ((origin,pieces[0]),(destination,pieces[-1])):
        require(all(s.way_id==piece.source.way_id for s in n.nearby(p,8)),'endpoint_ambiguous')
    canonical={'graph':graph,'source':n.dataset.road_sha256,'profile':profile_hash(profile),'shape':shape,'ids':[e['id'] for e in edges], 'origin':(origin.lon,origin.lat),'destination':(destination.lon,destination.lat)}
    route_id=hashlib.sha256(json.dumps(canonical,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return PreparedRoute(route_id,n.dataset,profile,profile_hash(profile),calc,origin,destination,tuple(pieces),tuple(step_lengths),sum(step_lengths),terminal)
