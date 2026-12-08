# Acquisition decision for India and Gujarat administrative boundaries

**Use the official, versioned OSM objects.** I verified the complete native boundary geometry at the road graph's exact source timestamp, **2026-12-07T21:21:35Z**, using six read-only API requests and 3,394,958 compressed bytes in total. The union contains **2,213 ways and 184,425 distinct referenced nodes**. Every boundary way and every node it references resolved at that timestamp. Each root's inner and outer way-endpoint degrees were even. The canonical geometry/version digest is `058f9f8f63a47cdb8a9fb4e4ffce3f9919fbeaec83a42d8c4322c2797fa0e20b`. This verified acquisition used only memory. No admin DB was built or spatially qualified. [OSM API](https://wiki.openstreetmap.org/wiki/API_v0.6) · [ODbL and attribution](https://www.openstreetmap.org/copyright)

| Root | Immutable source | Last edit before graph cutoff | Boundary ways | Other direct members |
| --- | --- | --- | --- | --- |
| India, level 2, IN | [r304716 v1546](https://api.openstreetmap.org/api/0.6/relation/304716/1546.json) | 2026-12-07 17:48:01Z | 1,531 outer, 2 inner | 36 subarea relations, admin centre, label |
| Gujarat, level 4, IN-GJ | [r1949080 v184](https://api.openstreetmap.org/api/0.6/relation/1949080/184.json) | 2026-11-25 14:48:49Z | 688 outer, 3 inner | 33 subarea relations, admin centre, label |

**The existing Western Zone PBF cannot supply India.** Its manifest hash is `df8174ba89e42915774f7d71b66fe9a79ed42a00f88ea7921431154df49e89b2`. The archived `map-info.json` all-node data bounds end at 30.0523036° N. India's outer member w201989215 v13 references n2119833162 v2 at 30.970731° N. Both versions predate the target. The absence of that required node proves incompleteness even if the root relation exists. Gujarat's completeness *within that PBF alone* was not measured and is unnecessary for this two-source decision. [Way at cutoff](https://api.openstreetmap.org/api/0.6/way/201989215/13.json) · [Node at cutoff](https://api.openstreetmap.org/api/0.6/node/2119833162/2.json)

**Do not label the current full responses as the historical source.** India's current gzip response was 2,457,628 bytes; Gujarat's was 919,154 bytes. Their current union had 184,497 distinct nodes. At least one Indian and 74 Gujarati node/way records in those responses had edit times after the target. The acquisition below first resolves the versioned root membership, then rewinds changed ways, computes their true node references, and rewinds or adds only the required nodes. This order excludes newly introduced nodes and recovers removed references. The full OSM root membership and tags are preserved separately. The native geometry input retains all direct inner and outer ways and all their nodes; it intentionally omits the label, admin centre and subdivision relations from the derived geometry file. Valhalla's own admin parser consumes direct way members only. Recursive acquisition of the entire subdivision tree serves a different purpose. No polygons are hand-drawn. [Native parser](https://github.com/valhalla/valhalla/blob/3.9.3/src/mjolnir/pbfadminparser.cc#L103)

**Prebuilt DB option.** I found no verified publicly downloadable **standalone Valhalla admin SQLite covering India and Gujarat** with source vintage, compatible schema, checksum and applicable redistribution rights. Upstream documents building from OSM, and Interline advertises processed routing tilepacks. Neither establishes a usable existing admin SQLite for this graph. Paid access or a special agreement is unnecessary for the bounded ODbL route above. Keep the downloaded roots, derived network input, build attribution and resulting digest with the release so future reproductions need fewer external requests. [Upstream admin database](https://valhalla.github.io/valhalla/mjolnir/) · [Interline's actual product](https://www.interline.io/valhalla/tilepacks/) · [Source licence](https://www.openstreetmap.org/copyright)

## Retained public source and verification

The local evidence directory is `D:/codex-build/voice-road-trial-20261208/admin-acquisition/`. A second, capped acquisition reproduced the canonical digest using six requests and 3,394,960 compressed bytes. The retained `admin-geometry.osm.gz` is **2,998,133 bytes**, SHA-256 `191514d68146326a7af365697cd4c20ad09075646284b890e2fe01af5170ff55`. The separately retained complete root definitions are `boundary-roots.json.gz`, 15,067 bytes, SHA-256 `7c062d2b03935173a7d20a1ae534384724b80dbe65904837f8de4bb4d618591f`. Objects retain ID, version and timestamp; both root and native-way tags are retained, and contributor identity metadata is stripped. The manifest records the source URLs, cutoff, hashes and qualification limits. Attribution and ODbL terms are in `ATTRIBUTION.txt`.

Run these from that directory to verify the archived files completely offline. The second command regenerates fresh source evidence into an empty directory, with a 4 MiB aggregate cap across all HTTP responses. Use the archived artifact if public history changes prevent regeneration within that cap.

```sh
python verify_admin_source.py .
python acquire_admin_source.py /path/to/empty-reproduction-directory
python verify_admin_source.py /path/to/empty-reproduction-directory
```

## Next build sequence

Mount or copy the archived public input into a fresh scratch directory in the pinned Valhalla 3.9.3 Linux builder. Run the offline verifier before conversion and ensure `mjolnir.admin` points at the chosen `admins.sqlite` output. No build or DB command below was run in this preflight.

```sh
osmium cat /input/admin-geometry.osm.gz -o admin-geometry.osm.pbf
osmium check-refs -r admin-geometry.osm.pbf
osmium export --geometry-types=polygon --show-errors --stop-on-error admin-geometry.osm.pbf -o admin-boundaries.geojson
valhalla_build_admins -c valhalla.json admin-geometry.osm.pbf
sha256sum admin-geometry.osm.pbf admin-boundaries.geojson admins.sqlite
```

Verify both actual relation polygons in the export. Configure relation ID output if necessary; `osmium export --add-unique-id=type_id` emits an OSM-derived unique feature identifier. Use GEOS or SpatiaLite to validate nonempty polygon/multipolygon geometry and inner rings. Check actual native level-2 IN and level-4 Gujarat rows, the parent relationship, and point-in-polygon results at the service corners and on-road samples. Rebuild tiles and verify native node metadata before enabling positive guidance. Endpoint degree and reference closure are preliminary checks. [Osmium reference checks](https://docs.osmcode.org/osmium/latest/osmium-check-refs.html) · [Osmium export and error policy](https://docs.osmcode.org/osmium/latest/osmium-export.html) · [Valhalla builder](https://github.com/valhalla/valhalla/blob/3.9.3/src/mjolnir/valhalla_build_admins.cc)
