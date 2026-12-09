"""Offline release assembly. Run at build/qualification time, never serving startup."""

from pathlib import Path
import sys
import tarfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from app.road_engine.native import graph_digest, sha256_file
from app.services.road_release import GRAPH


def main(folder):
    folder = Path(folder).resolve()
    archive = folder / "graph.tar.gz"
    if (
        sha256_file(archive)
        != "392a2ca8e584e2e4f6c176dc80fe3badbacddcd31b80744b6f7b5d3143c8e352"
    ):
        raise ValueError("release_archive_hash_mismatch")
    with tarfile.open(archive) as source:
        members = source.getmembers()
        total = 0
        if len(members) > 4096:
            raise ValueError("release_archive_limit")
        for member in members:
            path = Path(member.name)
            if (
                path.is_absolute()
                or ".." in path.parts
                or not member.isfile()
                or path.parts[0] != "tiles"
                or path.suffix != ".gph"
            ):
                raise ValueError("release_archive_invalid")
            total += member.size
        if total > 150 * 1024**2:
            raise ValueError("release_archive_limit")
        source.extractall(folder, filter="data")
    if graph_digest(folder / "tiles") != GRAPH:
        raise ValueError("release_graph_hash_mismatch")
    print("OFFLINE_RELEASE_ASSEMBLY=PASS")


if __name__ == "__main__":
    main(sys.argv[1])
