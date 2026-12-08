"""Independent streaming completeness audit against the entire pinned source PBF."""
import subprocess
import xml.etree.ElementTree as ET


def audit_network(pbf,network):
    process=subprocess.Popen(['osmium','cat',str(pbf),'-f','osm'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    seen_ways=set();seen_nodes=set();seen_restrictions=set();objects=0
    restrictions={r.id:r for r in network.restrictions}
    try:
        events=ET.iterparse(process.stdout,events=('start','end'))
        event,root=next(events)
        for event,e in events:
            if event!='end' or e.tag not in ('node','way','relation'): continue
            objects+=1
            if objects>1000000: raise ValueError('source_audit_size_limit')
            ident=int(e.attrib['id']);tags={t.attrib['k']:t.attrib['v'] for t in e.findall('tag')}
            if e.tag=='node' and ident in network.nodes:
                node=network.nodes[ident]
                assert dict(node.tags)==tags and abs(node.point.lon-float(e.attrib['lon']))<1e-9 and abs(node.point.lat-float(e.attrib['lat']))<1e-9,'source_node_or_tag_missing'
                seen_nodes.add(ident)
            elif e.tag=='way' and ('highway' in tags or tags.get('route') in ('ferry','shuttle_train')):
                way=network.ways.get(ident)
                assert way is not None and tuple(int(n.attrib['ref']) for n in e.findall('nd'))==way.nodes and dict(way.tags)==tags,'source_road_or_tag_missing'
                seen_ways.add(ident)
            elif e.tag=='relation' and (tags.get('type')=='restriction' or any(k.startswith('restriction') for k in tags)):
                r=restrictions.get(ident)
                assert r is not None and tuple((m.attrib['type'],int(m.attrib['ref']),m.attrib['role']) for m in e.findall('member'))==r.members and dict(r.tags)==tags,'source_restriction_or_tag_missing'
                seen_restrictions.add(ident)
            root.clear()
        assert process.wait(timeout=30)==0,'source_decode_failed'
        assert seen_ways==set(network.ways),'source_road_identity_mismatch'
        assert seen_nodes==set(network.nodes),'source_node_identity_mismatch'
        assert seen_restrictions==set(restrictions),'source_restriction_identity_mismatch'
        for way in network.ways.values():
            assert set(way.nodes).issubset(seen_nodes),'source_references_missing'
        return {'complete_against_full_pbf':True,'source_objects':objects,'road_ways':len(seen_ways),'referenced_and_member_nodes':len(seen_nodes),'restrictions':len(seen_restrictions),'tag_presence_preserved':True,'selection':'all highway ways, ferry/shuttle_train ways, all restriction relations and referenced ways/nodes; no remove-tags'}
    finally:
        if process.poll() is None: process.kill();process.wait()
