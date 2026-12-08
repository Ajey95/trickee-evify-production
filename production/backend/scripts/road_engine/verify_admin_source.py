"""Validate the retained source bytes without network, native tools or database writes."""
import gzip
import hashlib
import json
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree as ET

folder = Path(sys.argv[1]) if len(sys.argv) == 2 else Path.cwd()
meta = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
def require(value, reason):
    if not value:
        raise ValueError(reason)

for name, expected in meta["files"].items():
    data = (folder / name).read_bytes()
    require(len(data) == expected["bytes"] and hashlib.sha256(data).hexdigest() == expected["sha256"], name)
with gzip.open(folder / "boundary-roots.json.gz", "rt", encoding="utf-8") as src:
    originals = json.load(src)
nodes = {}
ways = {}
roots = {}
with gzip.open(folder / "admin-geometry.osm.gz", "rb") as src:
    for event, obj in ET.iterparse(src, events=("end",)):
        if obj.tag not in ("node", "way", "relation"):
            continue
        oid = int(obj.attrib["id"])
        version = int(obj.attrib["version"])
        require(obj.attrib["timestamp"] <= meta["cutoff_utc"], "timestamp")
        require(not {"user", "uid", "changeset"} & obj.attrib.keys(), "contributor metadata")
        if obj.tag == "node":
            nodes[oid] = (version, int(Decimal(obj.attrib["lat"])*10**7), int(Decimal(obj.attrib["lon"])*10**7))
        elif obj.tag == "way":
            refs = [int(n.attrib["ref"]) for n in obj.findall("nd")]
            require(len(refs) >= 2 and all(n in nodes for n in refs), "way node reference")
            ways[oid] = (version, refs)
        else:
            members = [(int(m.attrib["ref"]),m.attrib["role"]) for m in obj.findall("member")]
            source = originals[str(oid)]
            require(source["version"] == version and source["timestamp"] == obj.attrib["timestamp"], "root identification")
            require(source["tags"] == {t.attrib["k"]:t.attrib["v"] for t in obj.findall("tag")}, "root tags")
            require(members == [(m["ref"],m["role"]) for m in source["members"] if m["type"] == "way"], "root members")
            for role in ("inner","outer"):
                ends = Counter()
                for way_id, direction in members:
                    if direction == role:
                        refs = ways[way_id][1]
                        ends.update((refs[0],refs[-1]))
                require(ends and all(n % 2 == 0 for n in ends.values()), "ring endpoints")
            roots[oid] = (version, members)
        obj.clear()
require({i for _, members in roots.values() for i,_ in members} == set(ways), "way closure")
require({i for _, refs in ways.values() for i in refs} == set(nodes), "node closure")
h = hashlib.sha256()
def row(s):
    h.update((s+"\n").encode("ascii"))
for i, (v, members) in sorted(roots.items()):
    row(f"r {i} {v} " + ",".join(f"{j}:{role}" for j,role in members))
for i, (v, refs) in sorted(ways.items()):
    row(f"w {i} {v} " + ",".join(map(str, refs)))
for i, (v, lat, lon) in sorted(nodes.items()):
    row(f"n {i} {v} {lat} {lon}")
require(len(ways)==2213 and len(nodes)==184425 and set(roots)=={304716,1949080}, "counts")
require(h.hexdigest() == meta["canonical_geometry_sha256"] == "058f9f8f63a47cdb8a9fb4e4ffce3f9919fbeaec83a42d8c4322c2797fa0e20b","geometry hash")
print(f"Verified {len(roots)} roots, {len(ways)} ways and {len(nodes)} nodes at {meta['cutoff_utc']}. Geometry SHA-256 {h.hexdigest()}")
