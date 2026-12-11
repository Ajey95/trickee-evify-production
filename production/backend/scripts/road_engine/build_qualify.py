"""Pinned offline build and real native qualification. No serving credentials or journeys."""
import argparse, hashlib, json, resource, sqlite3, subprocess, sys, tarfile, time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from app.road_engine import *
from app.road_engine.native import PolygonContext, NativeEngine, graph_digest, sha256_file
from app.road_engine.geometry import distance
from app.road_engine.prepare import profile_hash

PINNED_CLIP='edc82f8cae04d2b4efd5238a6b9eb5a5b8d2825b8176a973b2662688e4dbcb12'
PINNED_ADMIN='191514d68146326a7af365697cd4c20ad09075646284b890e2fe01af5170ff55'
PINNED_TZ='1e9829c867229c1cbc9ebd20a3d77211e63e54e20376583b056f642802dcc3d3'
CUTOFF=datetime(2026,12,7,21,21,35,tzinfo=timezone.utc)
IMAGE='sha256:09474155aa81dbda1b6bfa7bd32917040dcdf5c7a9a9a6322915fe4703ae19c2'


def run(args,root,name,timeout=600):
    with (root/name).open('w') as log:
        subprocess.run(args,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=timeout)


def main():
    p=argparse.ArgumentParser();p.add_argument('--input',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    src=a.input;out=a.output;out.mkdir(exist_ok=False)
    start=time.monotonic();now=datetime.now(timezone.utc)
    for filename,digest in [('surat.osm.pbf',PINNED_CLIP),('admin-geometry.osm.gz',PINNED_ADMIN),('timezones-2026f.zip',PINNED_TZ)]:
        assert sha256_file(src/filename)==digest,filename+' hash mismatch'
    assert sha256_file(src/'boundary-roots.json.gz')=='7c062d2b03935173a7d20a1ae534384724b80dbe65904837f8de4bb4d618591f'
    assert json.loads((src/'manifest.json').read_text())['cutoff_utc']=='2026-12-07T21:21:35Z'
    run(['python3',str(Path(__file__).with_name('verify_admin_source.py')),str(src)],out,'source-verification.log')
    run(['osmium','check-refs',str(src/'surat.osm.pbf')],out,'road-reference.log')
    # Retain EVERY highway (including foot/private/proposed roads), ferries and
    # complete restriction member topology. Exclude unrelated buildings/landuse
    # before XML decoding, without dropping node tags or candidate roads.
    run(['osmium','tags-filter',str(src/'surat.osm.pbf'),'w/highway','w/route=ferry,shuttle_train','r/type=restriction','-o',str(out/'network.osm.pbf')],out,'network-filter.log')
    run(['osmium','check-refs',str(out/'network.osm.pbf')],out,'network-reference.log')
    run(['osmium','cat',str(out/'network.osm.pbf'),'-f','osm','-o',str(out/'roads.osm')],out,'road-xml.log')
    run(['osmium','cat',str(src/'admin-geometry.osm.gz'),'-o',str(out/'admin.osm.pbf')],out,'admin-convert.log')
    run(['osmium','check-refs','-r',str(out/'admin.osm.pbf')],out,'admin-reference.log')
    import zipfile,stat
    extract=out/'timezone-source';extract.mkdir()
    with zipfile.ZipFile(src/'timezones-2026f.zip') as archive:
        assert sum(i.file_size for i in archive.infolist())<1024**3
        for i in archive.infolist():
            assert not Path(i.filename).is_absolute() and '..' not in Path(i.filename).parts and stat.S_IFMT(i.external_attr>>16)!=stat.S_IFLNK
        archive.extractall(extract)
    shapes=list(extract.rglob('combined-shapefile-with-oceans-1970.shp'));assert len(shapes)==1
    tzdb=out/'timezones.sqlite';admin=out/'admins.sqlite'
    run(['spatialite_tool','-i','-shp',str(shapes[0].with_suffix('')),'-d',str(tzdb),'-t','tz_world','-s','4326','-g','geom','-c','UTF-8'],out,'timezone-import.log')
    run(['spatialite',str(tzdb),"SELECT CreateSpatialIndex('tz_world','geom');"],out,'timezone-index.log')
    config=json.loads(subprocess.run(['valhalla_build_config'],check=True,capture_output=True,text=True).stdout)
    config['mjolnir'].update(tile_dir=str(out/'tiles'),tile_extract='',admin=str(admin),timezone=str(tzdb),max_cache_size=134217728)
    config['mjolnir']['data_processing'].update(use_admin_db=True,apply_country_overrides=True)
    cfg=out/'valhalla.json';cfg.write_text(json.dumps(config,sort_keys=True,indent=2))
    run(['valhalla_build_admins','-c',str(cfg),str(out/'admin.osm.pbf')],out,'admin-build.log')
    tile_start=time.monotonic()
    run(['valhalla_build_tiles','-c',str(cfg),'--concurrency','2',str(src/'surat.osm.pbf')],out,'tile-build.log',1200)
    tile_seconds=time.monotonic()-tile_start
    graph=graph_digest(out/'tiles')
    ds=Dataset('surat-20261207-engine-v1',graph,PINNED_CLIP,sha256_file(admin),sha256_file(tzdb),CUTOFF,datetime.now(timezone.utc),'2026f')
    now=datetime.now(timezone.utc)
    n=Network.from_xml((out/'roads.osm').read_bytes(),ds)
    from audit_network import audit_network
    network_audit=audit_network(src/'surat.osm.pbf',n)
    context=PolygonContext(admin,tzdb,ds)
    for lon in (72.735,72.910):
        for lat in (21.125,21.245): context.lookup(Point(lon,lat))
    engine=NativeEngine(n,config,context)
    # Independent arbitrary non-preset pins, plus discover ordinary interior
    # source segments for positive controls without dropping any competitors.
    controls=[]
    pairs=[(Point(72.835,21.185),Point(72.842,21.205)),(Point(72.825,21.176),Point(72.851,21.201))]
    for profile in ('motor_scooter','motorcycle','auto'):
        for origin,destination in pairs:
            t=time.monotonic();r=engine.solve(origin,destination,profile,now)
            controls.append({'profile':profile,'kind':'arbitrary_public_pins','status':r.reason if isinstance(r,Unavailable) else 'prepared','solve_ms':(time.monotonic()-t)*1000})
    positives=[];attempts=0;matcher_ms=[]
    # Long ordinary road interiors give a checkable continuous approach. The
    # search is build-time bounded and never substitutes a new endpoint for a user.
    for segment in n.segments:
        if len(positives)>=3 or attempts>=120: break
        if n.access(segment.way_id,'motor_scooter',True) is not None or distance(segment.a,segment.b)<80: continue
        origin=Point(segment.a.lon*.8+segment.b.lon*.2,segment.a.lat*.8+segment.b.lat*.2)
        dest=Point(segment.a.lon*.2+segment.b.lon*.8,segment.a.lat*.2+segment.b.lat*.8)
        if not origin.inside() or not dest.inside(): continue
        if any(s.way_id!=segment.way_id for s in n.nearby(origin,12)+n.nearby(dest,12)): continue
        attempts+=1
        t=time.monotonic();r=engine.solve(origin,dest,'motor_scooter',now);ms=(time.monotonic()-t)*1000
        if isinstance(r,Unavailable):
            controls.append({'profile':'motor_scooter','kind':'ordinary_source_segment','way_id':segment.way_id,'status':r.reason,'solve_ms':ms});continue
        state=MatchState.empty(r,'qualification-only');last=None
        length=distance(origin,dest)
        for i,advance in enumerate((5.,13.,21.)):
            fraction=advance/length
            fix=Fix('synthetic-public-'+str(i),i,now+__import__('datetime').timedelta(seconds=i),Point(origin.lon+(dest.lon-origin.lon)*fraction,origin.lat+(dest.lat-origin.lat)*fraction),2.)
            last=match_position(r,n,state,fix,fix.captured_at,'qualification-only');state=last.state
        if last.evidence is not None:
            classes=[]
            for profile in ('motor_scooter','motorcycle','auto'):
                class_route=engine.solve(origin,dest,profile,now)
                assert isinstance(class_route,PreparedRoute),(profile,class_route)
                classes.append(profile)
            for repetition in range(200):
                begin=time.perf_counter()
                benchmark_point=Point(origin.lon+(dest.lon-origin.lon)*29/length,origin.lat+(dest.lat-origin.lat)*29/length)
                measured=match_position(r,n,state,Fix('benchmark-'+str(repetition),10+repetition,fix.captured_at+__import__('datetime').timedelta(seconds=1),benchmark_point,fix.accuracy_m),fix.captured_at+__import__('datetime').timedelta(seconds=1),'qualification-only')
                matcher_ms.append((time.perf_counter()-begin)*1000)
                assert measured.evidence is not None,measured.reason
            positives.append({'way_id':segment.way_id,'route_id':r.route_id,'native_edges':[p.native_id for p in r.pieces],'route_m':r.length_m,'remaining_m':last.evidence.remaining_road_m,'solve_ms':ms,'actual_native_profiles':classes})
    from native_fixtures import qualify_fixtures
    fixture_results=qualify_fixtures(out/'fixtures',config,context,ds)
    context.close()
    manifest={'decision_qualified':False,'engine_primitives_qualified':len(positives)>0,'engine_image_digest':IMAGE,'road_source_at':CUTOFF.isoformat(),'built_at':ds.built_at.isoformat(),'graph_sha256':graph,'road_sha256':PINNED_CLIP,'admin_sha256':ds.admin_sha256,'timezone_db_sha256':ds.timezone_sha256,'timezone_source_sha256':PINNED_TZ,'timezone_version':'2026f','service_bounds':SERVICE_BOUNDS,'import_bounds':IMPORT_BOUNDS,'network_nodes':len(n.nodes),'network_ways':len(n.ways),'network_segments':len(n.segments),'network_restrictions':len(n.restrictions),'tile_seconds':tile_seconds,'total_seconds':time.monotonic()-start,'maximum_child_rss_kib':resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,'python_maximum_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'positive_controls':positives,'ordinary_attempts':attempts,'controls':controls,'limitations':['No actor/epoch/fault/current-journey authority','No hosted queue/deadline/mixed HTTP load or physical qualification']}
    manifest['native_fixture_results']=fixture_results
    manifest['network_audit']=network_audit
    manifest['filtered_pbf_sha256']=sha256_file(out/'network.osm.pbf')
    manifest['network_xml_sha256']=sha256_file(out/'roads.osm')
    manifest['profiles_sha256']={profile:profile_hash(profile) for profile in ('motor_scooter','motorcycle','auto')}
    ordered=sorted(matcher_ms)
    manifest['pure_matcher_ms']={'samples':len(ordered),'p90':ordered[int(len(ordered)*.9)],'p95':ordered[int(len(ordered)*.95)],'max':max(ordered)}
    backend=Path(__file__).resolve().parents[2]
    manifest['engine_source_sha256']={str(f.relative_to(backend)):sha256_file(f) for directory in (backend/'app/road_engine',backend/'scripts/road_engine') for f in sorted(directory.glob('*.py'))}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True))
    with tarfile.open(out/'graph.tar.gz','w:gz') as archive:
        for file in sorted((out/'tiles').rglob('*.gph')): archive.add(file,arcname='tiles/'+file.relative_to(out/'tiles').as_posix(),recursive=False)
    (out/'artifact-hashes.json').write_text(json.dumps({f.name:sha256_file(f) for f in (out/'graph.tar.gz',admin,tzdb,out/'roads.osm',cfg)},indent=2))
    print('ROAD_ENGINE_QUALIFICATION='+json.dumps(manifest,sort_keys=True))
    assert positives,'No genuine native road-backed positive; qualification failed'

if __name__=='__main__': main()
