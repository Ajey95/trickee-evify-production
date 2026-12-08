"""Adversarial synthetic OSM topology exercised by the actual pinned native engine."""
from datetime import datetime, timezone
from pathlib import Path
import json, subprocess
from dataclasses import replace
from app.road_engine import *
from app.road_engine.native import NativeEngine, graph_digest


def qualify_fixtures(root,config,context,base_dataset):
    root.mkdir();parts=['<osm version="0.6" generator="road-engine-qualification">']; next_node=1;rows=[]
    cases=[('ordinary',{}),('moped_denied',{'moped':'no'}),('motorcycle_denied',{'motorcycle':'no'}),('auto_denied',{'motorcar':'no'}),('oneway',{'oneway':'yes'}),('conditional',{'motor_vehicle:conditional':'no @ (Mo-Fr)'}),('node_conditional',{})]
    for i,(name,tags) in enumerate(cases):
        lat=21.15+i*.002;ids=[]
        for j in range(3):
            ident=next_node;next_node+=1;ids.append(ident)
            extra='<tag k="access:conditional" v="no @ (sunrise-sunset)"/>' if name=='node_conditional' and j==1 else ''
            parts.append(f'<node id="{ident}" version="1" lat="{lat}" lon="{72.8+j*.001}">{extra}</node>')
        wid=100+i
        parts.append(f'<way id="{wid}" version="1">'+''.join(f'<nd ref="{n}"/>' for n in ids)+'<tag k="highway" v="residential"/>'+''.join(f'<tag k="{k}" v="{v}"/>' for k,v in tags.items())+'</way>')
        rows.append((name,wid,Point(72.8002,lat),Point(72.8018,lat)))
    # Two exact, disconnected decks must not become a unique strict path.
    for way in (200,201):
        ids=[]
        for j in range(2):
            ident=next_node;next_node+=1;ids.append(ident)
            parts.append(f'<node id="{ident}" version="1" lat="21.17" lon="{72.8+j*.002}"/>')
        parts.append(f'<way id="{way}" version="1"><nd ref="{ids[0]}"/><nd ref="{ids[1]}"/><tag k="highway" v="residential"/><tag k="bridge" v="yes"/><tag k="layer" v="{way-200}"/></way>')
    turns=[]
    for number,base_lat,via_way,conditional_turn in ((300,21.175,False,False),(400,21.180,True,False),(500,21.185,False,True)):
        coords=((72.8,base_lat),(72.801,base_lat),(72.802,base_lat),(72.802,base_lat+.001)) if via_way else ((72.8,base_lat),(72.801,base_lat),(72.801,base_lat+.001))
        ids=[]
        for lon,lat in coords:
            ident=next_node;next_node+=1;ids.append(ident)
            parts.append(f'<node id="{ident}" version="1" lat="{lat}" lon="{lon}"/>')
        way_ids=[]
        for j in range(len(ids)-1):
            wid=number+j;way_ids.append(wid)
            parts.append(f'<way id="{wid}" version="1"><nd ref="{ids[j]}"/><nd ref="{ids[j+1]}"/><tag k="highway" v="residential"/></way>')
        members=f'<member type="way" ref="{way_ids[0]}" role="from"/>'
        members+=f'<member type="way" ref="{way_ids[1]}" role="via"/>' if via_way else f'<member type="node" ref="{ids[1]}" role="via"/>'
        members+=f'<member type="way" ref="{way_ids[-1]}" role="to"/>'
        restriction='<tag k="restriction:conditional" v="no_left_turn @ (Su 01:00-02:00)"/>' if conditional_turn else '<tag k="restriction" v="no_left_turn"/>'
        parts.append(f'<relation id="{number}">{members}<tag k="type" v="restriction"/>{restriction}</relation>')
        turns.append(('conditional_turn_inactive' if conditional_turn else 'via_way_no_turn' if via_way else 'node_no_turn',Point(72.8002,base_lat),Point(coords[-1][0],base_lat+.0008),tuple(way_ids)))
    parts.append('</osm>');xml=''.join(parts).encode();(root/'fixtures.osm').write_bytes(xml)
    subprocess.run(['osmium','cat',str(root/'fixtures.osm'),'-o',str(root/'fixtures.osm.pbf')],check=True,capture_output=True,timeout=60)
    cfg=json.loads(json.dumps(config));cfg['mjolnir']['tile_dir']=str(root/'tiles')
    (root/'valhalla.json').write_text(json.dumps(cfg))
    with (root/'native-fixture-build.log').open('w') as log:
        subprocess.run(['valhalla_build_tiles','-c',str(root/'valhalla.json'),'--concurrency','2',str(root/'fixtures.osm.pbf')],check=True,stdout=log,stderr=subprocess.STDOUT,timeout=180)
    ds=replace(base_dataset,graph_sha256=graph_digest(root/'tiles'))
    n=Network.from_xml(xml,ds)
    # Context source identities are unchanged; only this test graph differs.
    fixture_context=type('FixtureContext',(),{'dataset':ds,'lookup':context.lookup})()
    engine=NativeEngine(n,cfg,fixture_context);now=datetime.now(timezone.utc);out=[]
    for name,wid,origin,destination in rows:
        for profile in ('motor_scooter','motorcycle','auto'):
            result=engine.solve(origin,destination,profile,now)
            denied=(name=='moped_denied' and profile=='motor_scooter') or (name=='motorcycle_denied' and profile=='motorcycle') or (name=='auto_denied' and profile=='auto') or name in ('conditional','node_conditional')
            positive=isinstance(result,PreparedRoute)
            assert positive != denied,(name,profile,result)
            out.append({'case':name,'profile':profile,'prepared':positive,'reason':result.reason if not positive else None})
        if name=='oneway':
            result=engine.solve(destination,origin,'motor_scooter',now)
            assert isinstance(result,Unavailable),result
            out.append({'case':'oneway_reverse','profile':'motor_scooter','prepared':False,'reason':result.reason})
    result=engine.solve(Point(72.8002,21.17),Point(72.8018,21.17),'motor_scooter',now)
    assert isinstance(result,Unavailable),result
    out.append({'case':'coincident_decks','profile':'motor_scooter','prepared':False,'reason':result.reason})
    for name,origin,destination,way_ids in turns:
        source_reason=n.check_turns(way_ids,'motor_scooter')
        assert source_reason in ('turn_restricted','conditional_unresolved'),source_reason
        result=engine.solve(origin,destination,'motor_scooter',now)
        assert isinstance(result,Unavailable),(name,result)
        out.append({'case':name,'profile':'motor_scooter','prepared':False,'reason':result.reason,'source_reason':source_reason})
    (root/'native-fixture-results.json').write_text(json.dumps(out,indent=2))
    return out
