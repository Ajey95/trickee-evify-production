# Final qualified runtime source handoff

This is an internal Task7 release record. It identifies the seven approved Python runtime files from final practical-v4, independently reviewed at the commit below. It grants no actor/journey/fault authority and does not change graph/source timestamps or expiry.

The earlier qualification-v5 graph-build manifest contains the matcher hash from before the strict future/expired-fix correction. Keep the unchanged graph and source identities, but use this complete final runtime map when assembling the Task7 release manifest. Do not copy the old v5 runtime map wholesale.

SHA256 values below cover exact Git blob / qualified Linux source bytes (LF). Preserve those bytes when packaging; a Windows checkout may apply CRLF conversion. All seven approved Git blobs were compared byte-for-byte with the retained source used by the successful final Linux replay.

```json
{
  "approved_runtime_commit": "0dbf52b5391e627c3fe48ba3e58ebf2d70136d74",
  "final_qualification_build_id": "48d6acdb-b5dc-4230-8dad-81d3c43900f9",
  "final_qualification_status": "SUCCESS",
  "road_admin_source_cutoff": "2026-12-07T21:21:35Z",
  "runtime_sha256": {
    "app/road_engine/__init__.py": "3c9e3dce06cf046f86c51ce03ee73f4b5d4bcfb16c519416b9737007873f3a32",
    "app/road_engine/contract.py": "82a39f96987394c1dcb0de540f77e6aeb81093ced6c8edb83ea9ec2a03ad2d4f",
    "app/road_engine/geometry.py": "490441a29c59d33e6e1e6969203b6186ccf06743cf075c0ba061bd0bff55eb92",
    "app/road_engine/matcher.py": "a24a90172016233ca16f68dd0517b933661cbbe24124c605fc2deb4f9d7df9b8",
    "app/road_engine/native.py": "53a3d1649eb215be44c2e0fb3a87bc7e05f06441fbdd93f2f11f2fcf9c3ab49f",
    "app/road_engine/network.py": "72a7422c118608773f60da26376a884061a6bbb84d95210d3af95b14d3cebc27",
    "app/road_engine/prepare.py": "e63101aab11e49ca0f862bb7e32f5ca625d0d9e0a0822b8a8d227780c6e79345"
  },
  "source_archive_sha256": "4afcaf1adb39130a1d5ad7fcee19a557e6d51d06a5864cf40b63ab8ac3354759",
  "source_archive_uri": "gs://trickee-jaswanth-pilot_cloudbuild/source/1796750398.067869-bdbe2ef47d2b4d388eab249e87d128c3.tgz#1796750401891052",
  "source_expires_at": "2026-12-14T21:21:35Z",
  "unchanged_graph_content_sha256": "12c59c7fb48eec0de30989b5ae9c8b52e314aadbd9ecc772b4a3e0dbb1947603"
}
```

The immutable Cloud Build source archive contains these exact runtime files plus the practical qualification harness and build-time acquisition recipe. Its resolved object generation and SHA256 come from the retained final practical-v4 build receipt. The separate final matrix offered 24 routes: 17 ready, six shape mismatches withheld and one class-access case unresolved; 9,920 synthetic fixes produced 6,512 engineering positives, 1,580 ambiguity withdrawals and 1,828 continuity-pending observations. Final practical-v4 ready solve/preparation latency was 557.48–704.84 ms; the earlier practical-v3 range was 515.03–640.27 ms. Neither is a hosted or mixed-load percentile.

Task7 must verify these runtime hashes together with the trusted graph, complete network, configuration and source-context hashes, then add current server authority and delivery guards. Geometry is timezone-boundary-builder 2026f; native OS rules are 2026e. No graph rebuild, source-age reset, new routing permission or authority flag accompanies this documentation record.
