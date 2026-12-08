"""Public-data-only forensic association controls; no relaxed proof conditions."""
import importlib,json,sys,tarfile
from datetime import datetime,timezone
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from app.road_engine import *
from app.road_engine.native import NativeEngine,PolygonContext,sha256_file,graph_digest
from app.road_engine.geometry import distance,projection,decode_polyline
from app.road_engine.prepare import profile_options,prepare_route

folder=Path(sys.argv[1]);meta=json.loads((folder/'manifest.json').read_text());hashes=json.loads((folder/'artifact-hashes.json').read_text())
for name in ('graph.tar.gz','admins.sqlite','timezones.sqlite','roads.osm','valhalla.json'):assert sha256_file(folder/name)==hashes[name]
with tarfile.open(folder/'graph.tar.gz') as archive:archive.extractall(folder,filter='data')
ds=Dataset('surat-20261207-engine-v1',meta['graph_sha256'],meta['road_sha256'],meta['admin_sha256'],meta['timezone_db_sha256'],datetime.fromisoformat(meta['road_source_at']),datetime.fromisoformat(meta['built_at']),'2026f')
n=Network.from_xml((folder/'roads.osm').read_bytes(),ds);config=json.loads((folder/'valhalla.json').read_text());config['mjolnir'].update(tile_dir=str(folder/'tiles'),admin=str(folder/'admins.sqlite'),timezone=str(folder/'timezones.sqlite'))
context=PolygonContext(folder/'admins.sqlite',folder/'timezones.sqlite',ds);engine=NativeEngine(n,config,context);now=datetime.now(timezone.utc)
proof=importlib.import_module('app.road_engine.prepare');original_require=proof.require;detail={}

def point(p):return {'lon':p.lon,'lat':p.lat}
def segment(s,a,b):
    return {'way_id':s.way_id,'offset':s.offset,'node_ids':[s.start_node,s.end_node],'a':point(s.a),'b':point(s.b),'a_distance_fraction':projection(a,s.a,s.b),'b_distance_fraction':projection(b,s.a,s.b),'way_tags':{k:v for k,v in n.ways[s.way_id].tags.items() if k in ('highway','bridge','tunnel','layer','oneway','access','motor_vehicle','motorcar','motorcycle','moped') or 'conditional' in k}}
def diagnostic_require(condition,reason):
    if not condition and reason in ('source_edge_association_unresolved','strict_path_ambiguous'):
        loc=sys._getframe(1).f_locals;a,b=loc['a'],loc['b'];way=loc['way']
        candidates=loc['candidates']
        nearest=sorted(n.by_way.get(way,()),key=lambda s:projection(a,s.a,s.b)[0]+projection(b,s.a,s.b)[0])[:5]
        detail.update(reason=reason,step=loc['step'],native_id=loc['ident'],native_way=way,native_edge={k:loc['e'].get(k) for k in ('forward','begin_shape_index','end_shape_index','source_percent_along','target_percent_along','length','bridge','tunnel')},a=point(a),b=point(b),native_segment_length_m=distance(a,b),source_candidates=[segment(s,a,b) for s,ta,tb in candidates],nearest_same_way=[segment(s,a,b) for s in nearest],own_count=len(loc['own']))
    original_require(condition,reason)
proof.require=diagnostic_require
rows=[];origin=Point(72.83525545,21.1846591)
for destination in (Point(72.8511295,21.20120195),Point(72.85984335,21.17996505)):
    profile='auto';departure=now.astimezone(__import__('zoneinfo').ZoneInfo(context.lookup(origin).timezone)).strftime('%Y-%m-%dT%H:%M')
    request={'locations':[{'lon':origin.lon,'lat':origin.lat,'radius':8,'search_cutoff':8},{'lon':destination.lon,'lat':destination.lat,'radius':8,'search_cutoff':8}],'costing':profile,'costing_options':{profile:profile_options(profile)},'date_time':{'type':1,'value':departure},'directions_options':{'units':'kilometers'},'alternates':0}
    result=engine.actor.route(request);shape=result['trip']['legs'][0]['shape'];trace=engine.actor.trace_attributes({'encoded_polyline':shape,'shape_match':'edge_walk','costing':profile,'costing_options':request['costing_options'],'date_time':request['date_time']})
    detail.clear();r=prepare_route(network=n,profile=profile,graph_sha256=ds.graph_sha256,route_shape=shape,trace=trace,origin=origin,destination=destination,calculated_at=now,terminal=context.lookup(decode_polyline(shape)[-1]))
    rows.append({'profile':profile,'origin':point(origin),'destination':point(destination),'leg_trace_shape_identical':shape==trace['shape'],'leg_trace_decoded_identical':decode_polyline(shape)==decode_polyline(trace['shape']),'route_shape_points':len(decode_polyline(shape)),'trace_shape_points':len(decode_polyline(trace['shape'])),'polyline_precision':6,'route_generalization_requested':False,'result':r.reason if isinstance(r,Unavailable) else 'prepared','diagnostic':dict(detail)})
(folder/'diagnostic-results.json').write_text(json.dumps(rows,indent=2));print('ASSOCIATION_DIAGNOSTICS='+json.dumps(rows,sort_keys=True))
