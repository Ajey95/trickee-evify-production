"""Trusted immutable public release, configured by deployment, never by a client."""

from datetime import datetime
import json
import os
from pathlib import Path
from types import SimpleNamespace
from app.road_engine.contract import Dataset, EngineError
from app.road_engine.network import Network
from app.road_engine.native import sha256_file

GRAPH = "12c59c7fb48eec0de30989b5ae9c8b52e314aadbd9ecc772b4a3e0dbb1947603"
XML = "725e6655f1122da68ff3ef07fdabefdaffc08996ec9447f84c9f77777b7551d9"
ADMIN = "f7e47ccaccace6b042495419b92ed954654c99014b7a31ce0648d6cf1e141823"
ZONE = "62be65d072d3493ec5bf9ab2df2fed70c9a9d997faa2da88fee92596c535457c"
CONFIG = "6d33fe5f6d654da08f16f01cf98f1d87a247d3b4759a361d2b1ec18afd75f3ec"
RUNTIME = {
    "__init__.py": "3c9e3dce06cf046f86c51ce03ee73f4b5d4bcfb16c519416b9737007873f3a32",
    "contract.py": "82a39f96987394c1dcb0de540f77e6aeb81093ced6c8edb83ea9ec2a03ad2d4f",
    "geometry.py": "490441a29c59d33e6e1e6969203b6186ccf06743cf075c0ba061bd0bff55eb92",
    "matcher.py": "a24a90172016233ca16f68dd0517b933661cbbe24124c605fc2deb4f9d7df9b8",
    "native.py": "53a3d1649eb215be44c2e0fb3a87bc7e05f06441fbdd93f2f11f2fcf9c3ab49f",
    "network.py": "72a7422c118608773f60da26376a884061a6bbb84d95210d3af95b14d3cebc27",
    "prepare.py": "e63101aab11e49ca0f862bb7e32f5ca625d0d9e0a0822b8a8d227780c6e79345",
}


def load_release(folder, *, native=False, now=None):
    from datetime import timezone

    folder = Path(folder).resolve()
    now = now or datetime.now(timezone.utc)
    # Hashes are a reviewed server release policy. A manifest's own flag/digest
    # cannot grant authority, and its build date cannot renew source age.
    for name, want in RUNTIME.items():
        if sha256_file(Path(__file__).parents[1] / "road_engine" / name) != want:
            raise EngineError("release_runtime_hash_mismatch")
    path = folder / "roads.osm"
    if (
        path.is_symlink()
        or path.stat().st_size > 64 * 1024 * 1024
        or sha256_file(path) != XML
    ):
        raise EngineError("release_network_hash_mismatch")
    ds = Dataset(
        "surat-20261207-engine-v1",
        GRAPH,
        "edc82f8cae04d2b4efd5238a6b9eb5a5b8d2825b8176a973b2662688e4dbcb12",
        ADMIN,
        ZONE,
        datetime.fromisoformat("2026-12-07T21:21:35+00:00"),
        datetime.fromisoformat("2026-12-08T17:09:27.640089+00:00"),
        "2026f",
    )
    reason = ds.unavailable(now)
    if reason:
        raise EngineError(reason)
    network = Network.from_xml(path.read_bytes(), ds)
    result = SimpleNamespace(
        network=network, release_id="surat-20261207-authority-v1", folder=folder
    )
    if native:
        for name, want in (
            ("admins.sqlite", ADMIN),
            ("timezones.sqlite", ZONE),
            ("valhalla.json", CONFIG),
        ):
            if (folder / name).is_symlink() or sha256_file(folder / name) != want:
                raise EngineError("release_context_hash_mismatch")
        config = json.loads((folder / "valhalla.json").read_text())
        config["mjolnir"].update(
            tile_dir=str(folder / "tiles"),
            admin=str(folder / "admins.sqlite"),
            timezone=str(folder / "timezones.sqlite"),
        )
        result.config = config
    return result


def configure_serving():
    from app.services import road_authority

    folder = os.environ.get("ROAD_RELEASE_DIRECTORY")
    try:
        road_authority.runtime = load_release(folder) if folder else None
    except (EngineError, OSError, ValueError):
        import logging

        road_authority.runtime = None
        logging.getLogger(__name__).warning("Road release unavailable")
