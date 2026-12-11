"""Complete PBF-derived source index. Parsing and indexing occur off the fix path."""
from dataclasses import dataclass
from io import BytesIO
from math import floor
from types import MappingProxyType
from typing import Mapping
import xml.etree.ElementTree as ET
from .contract import Dataset, EngineError, Point, PROFILES, IMPORT_BOUNDS
from .geometry import projection

MAX_XML = 64*1024*1024
MAX_NODES,MAX_WAYS,MAX_SEGMENTS = 300000,50000,300000
CELL=.001
ORDINARY={'residential','unclassified','living_street','service','tertiary','tertiary_link','secondary','secondary_link','primary','primary_link','trunk','trunk_link','motorway','motorway_link'}


@dataclass(frozen=True)
class Node:
    id: int
    point: Point
    tags: Mapping[str,str]


@dataclass(frozen=True)
class Way:
    id: int
    nodes: tuple[int,...]
    tags: Mapping[str,str]


@dataclass(frozen=True)
class Restriction:
    id: int
    members: tuple[tuple[str,int,str],...]
    tags: Mapping[str,str]


@dataclass(frozen=True)
class Segment:
    way_id: int
    offset: int
    start_node: int
    end_node: int
    a: Point
    b: Point

    @property
    def identity(self): return self.way_id,self.offset


def conditional(tags):
    return any('conditional' in k.split(':') for k in tags)


class Network:
    def __init__(self, dataset, nodes, ways, restrictions):
        self.dataset=dataset
        self.nodes=MappingProxyType(nodes)
        self.ways=MappingProxyType(ways)
        self.restrictions=tuple(restrictions)
        segments=[];grid={};by_way={};memberships=0
        for way in ways.values():
            if len(way.nodes)<2 or any(n not in nodes for n in way.nodes):
                raise EngineError('source_references_missing')
            for i,(a,b) in enumerate(zip(way.nodes,way.nodes[1:])):
                s=Segment(way.id,i,a,b,nodes[a].point,nodes[b].point)
                if max(s.a.lon,s.b.lon)<IMPORT_BOUNDS[0] or min(s.a.lon,s.b.lon)>IMPORT_BOUNDS[2] or max(s.a.lat,s.b.lat)<IMPORT_BOUNDS[1] or min(s.a.lat,s.b.lat)>IMPORT_BOUNDS[3]:
                    # Complete ways can extend beyond the import rectangle. Preserve them
                    # without allocating an unbounded grid outside supported coverage.
                    continue
                cells=self._cells(min(s.a.lon,s.b.lon),min(s.a.lat,s.b.lat),max(s.a.lon,s.b.lon),max(s.a.lat,s.b.lat))
                for c in cells:
                    memberships+=1
                    if memberships>2000000: raise EngineError('index_membership_limit')
                    grid.setdefault(c,[]).append(s)
                segments.append(s);by_way.setdefault(way.id,[]).append(s)
                if len(segments)>MAX_SEGMENTS: raise EngineError('index_size_limit')
        self.segments=tuple(segments)
        self.by_way=MappingProxyType({k:tuple(v) for k,v in by_way.items()})
        self.grid=MappingProxyType({k:tuple(v) for k,v in grid.items()})
        # A relation may reference non-road ways; retain every relation, and fail a
        # route touching an unresolved restriction rather than invent its topology.
        self.complete=True

    @staticmethod
    def _cells(x1,y1,x2,y2):
        x1,x2=max(x1,IMPORT_BOUNDS[0]),min(x2,IMPORT_BOUNDS[2])
        y1,y2=max(y1,IMPORT_BOUNDS[1]),min(y2,IMPORT_BOUNDS[3])
        if (x2-x1)/CELL>250 or (y2-y1)/CELL>250: raise EngineError('index_geometry_limit')
        for x in range(floor(x1/CELL),floor(x2/CELL)+1):
            for y in range(floor(y1/CELL),floor(y2/CELL)+1): yield x,y

    @classmethod
    def from_xml(cls, data: bytes, dataset: Dataset):
        if len(data)>MAX_XML or b'<!DOCTYPE' in data.upper() or b'<!ENTITY' in data.upper():
            raise EngineError('source_size_or_xml_invalid')
        nodes={};ways={};restrictions=[]
        try:
            for event,e in ET.iterparse(BytesIO(data),events=('end',)):
                if e.tag not in ('node','way','relation'): continue
                tags={t.attrib['k']:t.attrib['v'] for t in e.findall('tag')}
                if len(tags)>256 or any(len(k)>256 or len(v)>4096 for k,v in tags.items()): raise EngineError('source_tag_limit')
                ident=int(e.attrib['id'])
                if ident<=0: raise EngineError('source_identity_invalid')
                if e.tag=='node':
                    p=Point(float(e.attrib['lon']),float(e.attrib['lat']))
                    if not p.valid() or ident in nodes: raise EngineError('source_geometry_invalid')
                    nodes[ident]=Node(ident,p,MappingProxyType(tags))
                elif e.tag=='way' and ('highway' in tags or tags.get('route') in ('ferry','shuttle_train')):
                    if ident in ways: raise EngineError('source_identity_invalid')
                    ways[ident]=Way(ident,tuple(int(n.attrib['ref']) for n in e.findall('nd')),MappingProxyType(tags))
                elif e.tag=='relation' and (tags.get('type')=='restriction' or any(k.startswith('restriction') for k in tags)):
                    restrictions.append(Restriction(ident,tuple((m.attrib['type'],int(m.attrib['ref']),m.attrib['role']) for m in e.findall('member')),MappingProxyType(tags)))
                if len(nodes)>MAX_NODES or len(ways)>MAX_WAYS or len(restrictions)>50000: raise EngineError('source_size_limit')
                e.clear()
        except (ET.ParseError,KeyError,ValueError) as error:
            if isinstance(error,EngineError): raise
            raise EngineError('source_xml_invalid') from None
        return cls(dataset,nodes,ways,restrictions)

    def nearby(self,p:Point,radius:float,limit=512):
        if not p.inside(IMPORT_BOUNDS) or not 0<radius<=100: raise EngineError('query_bounds_invalid')
        found={}
        # Longitude conversion rounded outward at the northern coverage boundary.
        for c in self._cells(p.lon-radius/103000,p.lat-radius/111000,p.lon+radius/103000,p.lat+radius/111000):
            for s in self.grid.get(c,()):
                if s.identity not in found and projection(p,s.a,s.b)[0]<=radius:
                    found[s.identity]=s
                    if len(found)>limit: raise EngineError('candidate_overflow')
        return tuple(found.values())

    def access(self,way_id:int,profile:str,forward:bool):
        mode=PROFILES.get(profile)
        if mode is None: return 'unknown_class'
        way=self.ways.get(way_id)
        if way is None: return 'source_way_missing'
        tags=way.tags
        if conditional(tags) or any(conditional(self.nodes[n].tags) for n in way.nodes): return 'conditional_unresolved'
        for n in way.nodes:
            nt=self.nodes[n].tags
            if 'barrier' in nt and nt['barrier'] not in ('no','entrance','cattle_grid','toll_booth'): return 'node_access_unresolved'
            for key in ('access','vehicle','motor_vehicle',mode):
                if key in nt and nt[key] not in ('yes','permissive','designated'): return 'node_access_unresolved'
        if tags.get('highway') not in ORDINARY or tags.get('area')=='yes' or tags.get('route')=='ferry': return 'road_class_unresolved'
        if profile=='motor_scooter' and tags.get('highway') in ('motorway','motorway_link','trunk','trunk_link'): return 'class_access_unresolved'
        access=None
        for key in ('access','vehicle','motor_vehicle',mode):
            if key in tags: access=tags[key]
        if access in ('no','private','agricultural','forestry'): return 'class_access_denied'
        if access is not None and access not in ('yes','permissive','designated'): return 'class_access_unresolved'
        direction=tags.get('oneway','yes' if tags.get('junction')=='roundabout' else 'no')
        for key in ('oneway:motor_vehicle','oneway:'+mode):
            if key in tags: direction=tags[key]
        if direction not in ('yes','1','true','no','0','false','-1'): return 'direction_unresolved'
        if (direction in ('yes','1','true') and not forward) or (direction=='-1' and forward): return 'wrong_direction'
        for key in (mode+(':forward' if forward else ':backward'),'motor_vehicle'+(':forward' if forward else ':backward')):
            if key in tags and tags[key] not in ('yes','permissive','designated'): return 'class_access_unresolved'
        return None

    def check_turns(self,way_ids:tuple[int,...],profile:str):
        mode=PROFILES.get(profile)
        if mode is None: return 'unknown_class'
        seq=tuple(w for i,w in enumerate(way_ids) if not i or w!=way_ids[i-1])
        touched=set(seq)
        for r in self.restrictions:
            member_ways={ref for kind,ref,role in r.members if kind=='way'}
            if not touched.intersection(member_ways): continue
            if conditional(r.tags): return 'conditional_unresolved'
            exceptions=set(r.tags.get('except','').split(';'))
            if mode in exceptions or 'motor_vehicle' in exceptions: continue
            value=r.tags.get('restriction:'+mode,r.tags.get('restriction:motor_vehicle',r.tags.get('restriction')))
            if value is None:
                # A relation for another expressly named class does not bind this class.
                if any(k.startswith('restriction:') for k in r.tags): continue
                return 'turn_restriction_unresolved'
            frm=[ref for kind,ref,role in r.members if kind=='way' and role=='from']
            to=[ref for kind,ref,role in r.members if kind=='way' and role=='to']
            via=[ref for kind,ref,role in r.members if kind=='way' and role=='via']
            nodes=[ref for kind,ref,role in r.members if kind=='node' and role=='via']
            if len(frm)!=1 or len(to)!=1 or (not via and len(nodes)!=1) or any(w not in self.ways for w in member_ways): return 'turn_restriction_unresolved'
            path=tuple(frm+via+to)
            if value.startswith('no_'):
                if any(seq[i:i+len(path)]==path for i in range(len(seq))): return 'turn_restricted'
                # Same-way u-turns are not distinguishable from collapsed IDs.
                if frm==to and frm[0] in touched: return 'turn_restriction_unresolved'
            elif value.startswith('only_'):
                # Every exit along a partially traversed via-way chain must
                # follow its next member, not merely the final via->to exit.
                for size in range(1,len(path)):
                    prefix=path[:size]
                    for i in range(len(seq)-size):
                        if seq[i:i+size]==prefix and seq[i+size]!=path[size]: return 'turn_restricted'
            else: return 'turn_restriction_unresolved'
        return None
