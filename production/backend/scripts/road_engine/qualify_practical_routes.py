"""Narrow practical-route controls against already hashed v5 native assets."""
import hashlib,json,sys,tarfile,time
from dataclasses import asdict
from datetime import datetime,timedelta,timezone
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from app.road_engine import *
from app.road_engine.native import NativeEngine,PolygonContext,sha256_file,graph_digest
from app.road_engine.geometry import distance,projection
from app.road_engine.prepare import profile_options


def main(folder):
    meta=json.loads((folder/'manifest.json').read_text());hashes=json.loads((folder/'artifact-hashes.json').read_text())
    for name in ('graph.tar.gz','admins.sqlite','timezones.sqlite','roads.osm','valhalla.json'):
        assert sha256_file(folder/name)==hashes[name],name
    with tarfile.open(folder/'graph.tar.gz') as archive:
        for entry in archive:
            p=Path(entry.name)
            assert not p.is_absolute() and '..' not in p.parts and entry.isfile() and p.parts[0]=='tiles'
        archive.extractall(folder,filter='data')
    ds=Dataset('surat-20261207-engine-v1',meta['graph_sha256'],meta['road_sha256'],meta['admin_sha256'],meta['timezone_db_sha256'],datetime.fromisoformat(meta['road_source_at']),datetime.fromisoformat(meta['built_at']),'2026f')
    assert graph_digest(folder/'tiles')==ds.graph_sha256
    n=Network.from_xml((folder/'roads.osm').read_bytes(),ds)
    config=json.loads((folder/'valhalla.json').read_text());config['mjolnir'].update(tile_dir=str(folder/'tiles'),admin=str(folder/'admins.sqlite'),timezone=str(folder/'timezones.sqlite'))
    context=PolygonContext(folder/'admins.sqlite',folder/'timezones.sqlite',ds);engine=NativeEngine(n,config,context)
    def onroad(anchor):
        choices=[]
        for s in n.segments:
            length=distance(s.a,s.b)
            if length<35 or length>500 or not all(n.access(s.way_id,c,True) is None for c in ('motor_scooter','motorcycle','auto')):continue
            p=Point((s.a.lon+s.b.lon)/2,(s.a.lat+s.b.lat)/2)
            if not p.inside():continue
            delta=distance(p,anchor)
            if delta<350:choices.append((delta,s.way_id,p))
        for delta,wid,p in sorted(choices,key=lambda c:c[0]):
            if all(s.way_id==wid for s in n.nearby(p,10)):return p,wid
        raise AssertionError('no uniquely supported public anchor')
    anchor_values=[(72.835,21.185),(72.825,21.176),(72.842,21.205),(72.851,21.201),(72.86,21.18)]
    anchors=[onroad(Point(*p)) for p in anchor_values]
    results=[];ready={c:set() for c in ('motor_scooter','motorcycle','auto')};now=datetime.now(timezone.utc);destination_indices=[2,3,4]
    for oi in (0,1):
        for di in destination_indices:
            origin,ow=anchors[oi];destination,dw=anchors[di]
            assert ow!=dw and distance(origin,destination)>1000
            for profile in ready:
                start=time.monotonic();r=engine.solve(origin,destination,profile,now)
                row={'origin_anchor':oi,'destination_anchor':di,'origin_way':ow,'destination_way':dw,'profile':profile,'solve_ms':(time.monotonic()-start)*1000}
                if isinstance(r,Unavailable):row['reason']=r.reason
                else:
                    if len(anchors)==5:
                        total_geometry=sum(p.length_m for p in r.pieces)
                        for candidate in r.pieces:
                            middle=Point((candidate.a.lon+candidate.b.lon)/2,(candidate.a.lat+candidate.b.lat)/2)
                            if .35*total_geometry<candidate.progress_m<.7*total_geometry and candidate.length_m>=30 and candidate.source.way_id not in (ow,dw) and distance(middle,origin)>1000 and all(s.way_id==candidate.source.way_id for s in n.nearby(middle,10)):
                                anchors.append((middle,candidate.source.way_id));destination_indices.append(5);break
                    row.update(route_id=r.route_id,length_m=r.length_m,native_edges=len(r.step_lengths),ways=len(set(p.source.way_id for p in r.pieces)))
                    assert r.length_m>=1000 and len(r.step_lengths)>1 and row['ways']>1
                    # Trace synthetic fixes along the actual selected route, including
                    # junction approaches. Ambiguous junctions must withdraw then reacquire.
                    state=MatchState.empty(r,'practical-qualification');counts={};positives=[];progress=0.;i=0
                    total=sum(p.length_m for p in r.pieces)
                    for progress in range(15,int(total)-15,8):
                        piece=next(p for p in r.pieces if p.progress_m<=progress<=p.progress_m+p.length_m)
                        fraction=(progress-piece.progress_m)/piece.length_m
                        point=Point(piece.a.lon+(piece.b.lon-piece.a.lon)*fraction,piece.a.lat+(piece.b.lat-piece.a.lat)*fraction)
                        fix=Fix('public-practical-'+str(i),i,now+timedelta(seconds=i),point,2.)
                        matched=match_position(r,n,state,fix,fix.captured_at,'practical-qualification');state=matched.state
                        key=matched.reason or 'engineering_road_distance';counts[key]=counts.get(key,0)+1
                        if matched.evidence is not None:
                            positives.append({'step':piece.step,'progress_m':progress,'remaining_m':matched.evidence.remaining_road_m})
                        i+=1
                    row.update(fix_offered=i,fix_results=counts,positive_steps=len(set(p['step'] for p in positives)),positive_examples=positives[:2]+positives[-2:])
                    if positives:ready[profile].add(di)
                results.append(row)
    report={'graph_sha256':ds.graph_sha256,'source_at':ds.source_at.isoformat(),'decision_qualified':False,'anchors':[{'point':asdict(p),'way_id':w} for p,w in anchors],'offered_routes':len(results),'ready_routes':sum('reason' not in r for r in results),'ready_distinct_destinations':{c:sorted(v) for c,v in ready.items()},'results':results}
    (folder/'practical-results.json').write_text(json.dumps(report,indent=2))
    print('PRACTICAL_ROUTE_QUALIFICATION='+json.dumps(report,sort_keys=True))
    assert all(len(v)>=2 for v in ready.values()),'Practical multi-edge destination coverage insufficient; inspect withheld reasons'

if __name__=='__main__':main(Path(sys.argv[1]))
