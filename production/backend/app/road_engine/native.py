"""Worker-only adapter; imports native bindings lazily and performs no downloads."""
from datetime import datetime
import hashlib
from pathlib import Path
import sqlite3
from zoneinfo import ZoneInfo
from .contract import EngineError, Point
from .geometry import decode_polyline
from .prepare import TerminalContext, Unavailable, prepare_route, profile_options


def sha256_file(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''): h.update(block)
    return h.hexdigest()


def graph_digest(tile_dir):
    """Identity over sorted relative names and file bytes, independent of tar metadata."""
    root=Path(tile_dir); h=hashlib.sha256();files=sorted(root.rglob('*.gph'))
    if not files or len(files)>4096: raise EngineError('graph_missing_or_size_limit')
    total=0
    for path in files:
        if path.is_symlink(): raise EngineError('graph_file_invalid')
        total+=path.stat().st_size
        if total>150*1024*1024: raise EngineError('graph_size_limit')
        h.update(path.relative_to(root).as_posix().encode()+b'\0')
        h.update(bytes.fromhex(sha256_file(path)))
    return h.hexdigest()


class PolygonContext:
    """Verified native SpatiaLite sources. Off-path only; read-only databases."""
    def __init__(self,admin_path,timezone_path,dataset):
        if sha256_file(admin_path)!=dataset.admin_sha256 or sha256_file(timezone_path)!=dataset.timezone_sha256:
            raise EngineError('context_hash_mismatch')
        self.dataset=dataset
        self.admin=self._open(admin_path);self.timezone=self._open(timezone_path)

    @staticmethod
    def _open(path):
        db=sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True)
        db.enable_load_extension(True);db.load_extension('mod_spatialite');db.enable_load_extension(False)
        db.execute('PRAGMA query_only=ON')
        return db

    def lookup(self,p:Point):
        if not p.valid(): raise EngineError('context_geometry_invalid')
        rows=self.admin.execute('SELECT rowid,admin_level,iso_code,parent_admin,drive_on_right,ST_IsValid(geom) FROM admins WHERE ST_Contains(geom,MakePoint(?,?,4326))=1',(p.lon,p.lat)).fetchall()
        countries=[r for r in rows if r[1]==2 and r[2]=='IN' and r[4]==0 and r[5]==1]
        states=[r for r in rows if r[1]==4 and r[2]=='GJ' and r[4]==0 and r[5]==1]
        if len(countries)!=1 or len(states)!=1 or states[0][3]!=countries[0][0]: raise EngineError('admin_polygon_unresolved')
        zones=self.timezone.execute('SELECT tzid,ST_IsValid(geom) FROM tz_world WHERE ST_Contains(geom,MakePoint(?,?,4326))=1',(p.lon,p.lat)).fetchall()
        if zones!=[('Asia/Kolkata',1)]: raise EngineError('timezone_polygon_unresolved')
        return TerminalContext(p,'IN','GJ',False,zones[0][0],self.dataset.admin_sha256,self.dataset.timezone_sha256,'verified_polygon_contains')

    def close(self):
        self.admin.close();self.timezone.close()


class NativeEngine:
    """One preinitialized engine per bounded worker. Caller supplies a solve deadline.

    A thread timeout cannot cancel native C++; host this adapter in a killable
    worker process with one outstanding solve. There is no HTTP listener here.
    """
    def __init__(self,network,config,context):
        from valhalla import Actor, __version__
        if __version__!='3.9.3' or graph_digest(config['mjolnir']['tile_dir'])!=network.dataset.graph_sha256:
            raise EngineError('native_graph_mismatch')
        if context.dataset!=network.dataset: raise EngineError('dataset_mismatch')
        self.network=network;self.context=context;self.actor=Actor(config)

    def solve(self,origin:Point,destination:Point,profile:str,now:datetime):
        reason=self.network.dataset.unavailable(now)
        if reason: return Unavailable(reason)
        if not origin.inside() or not destination.inside(): return Unavailable('outside_service_area')
        try:
            options=profile_options(profile)
            zone=self.context.lookup(origin).timezone
            departure=now.astimezone(ZoneInfo(zone)).strftime('%Y-%m-%dT%H:%M')
            request={'locations':[{'lon':origin.lon,'lat':origin.lat,'radius':8,'search_cutoff':8},{'lon':destination.lon,'lat':destination.lat,'radius':8,'search_cutoff':8}],
                     'costing':profile,'costing_options':{profile:options},'date_time':{'type':1,'value':departure},'directions_options':{'units':'kilometers'},'alternates':0}
            result=self.actor.route(request)
            legs=result['trip']['legs']
            if len(legs)!=1: return Unavailable('native_leg_count_invalid')
            shape=legs[0]['shape']
            trace=self.actor.trace_attributes({'encoded_polyline':shape,'shape_match':'edge_walk','costing':profile,'costing_options':{profile:options},'date_time':request['date_time']})
            terminal=self.context.lookup(decode_polyline(shape)[-1])
            return prepare_route(network=self.network,profile=profile,graph_sha256=self.network.dataset.graph_sha256,route_shape=shape,trace=trace,origin=origin,destination=destination,calculated_at=now,terminal=terminal)
        except EngineError as error: return Unavailable(str(error))
        except Exception: return Unavailable('native_solve_unavailable')
