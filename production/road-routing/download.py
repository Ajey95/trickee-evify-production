"""Download an immutable extract in bounded, validated HTTP ranges."""
import concurrent.futures
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

SOURCE = "https://download.geofabrik.de/asia/india/india-261212.osm.pbf"
SIZE = 1722146008
CHUNK = 8 * 1024 * 1024


def part(start):
    end = min(start + CHUNK, SIZE) - 1
    path = Path(f"part-{start}")
    headers = Path(f"part-{start}.headers")
    # Bounded ranges avoid intermediary buffering of the entire 1.7 GB object.
    subprocess.run(["curl", "-4", "--fail", "--location", "--retry", "2",
                    "--connect-timeout", "15", "--max-time", "120",
                    "--silent", "--show-error", "--range", f"{start}-{end}",
                    "--dump-header", str(headers), "--output", str(path), SOURCE], check=True)
    if f"content-range: bytes {start}-{end}/{SIZE}" not in headers.read_text().lower():
        raise ValueError("Extract server returned a different range")
    if path.stat().st_size != end - start + 1:
        raise ValueError("Incomplete extract range")
    print(f"Downloaded bytes {start}-{end}", flush=True)
    return path


if __name__ == "__main__":
    subprocess.run(["curl", "-4", "--fail", "--location", "--connect-timeout", "15",
                    "--max-time", "40", "--silent", "--show-error", "--output",
                    "source.md5", SOURCE + ".md5"], check=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        paths = list(pool.map(part, range(0, SIZE, CHUNK)))
    with Path("india.osm.pbf").open("wb") as target:
        for path in paths:
            with path.open("rb") as chunk:
                while block := chunk.read(1024 * 1024):
                    target.write(block)
            path.unlink()
            path.with_suffix(".headers").unlink()
    with Path("india.osm.pbf").open("rb") as source:
        digest = hashlib.file_digest(source, "md5").hexdigest()
    if digest != Path("source.md5").read_text().split()[0]:
        raise ValueError("OSM extract checksum mismatch")
    Path("source.json").write_text(json.dumps(dict(source=SOURCE, md5=digest, bytes=SIZE,
        built_at=datetime.now(timezone.utc).isoformat(), attribution="OpenStreetMap contributors, ODbL 1.0; extract by Geofabrik",
        profile="OSRM car, generic motor vehicle; no vehicle-specific road permission")))
