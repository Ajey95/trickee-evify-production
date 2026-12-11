"""Freeze actual registered methods/paths into the DB-free relay artifact."""
import json
from pathlib import Path
from app.main import app
from app.services.decision_latency import DecisionLatencyMiddleware
from fastapi.routing import iter_route_contexts


def main():
    rows = []
    for route in iter_route_contexts(app.routes):
        if not hasattr(route, "path_regex"):
            continue
        row = {"path": route.path, "regex": route.path_regex.pattern, "type": "http" if route.methods else "websocket"}
        if row["type"] == "http":
            row["methods"] = sorted(set(route.methods)|{"OPTIONS"})
            row["decision"] = DecisionLatencyMiddleware._guarded(route.path)
        rows.append(row)
    Path("app/relay_routes.json").write_text(json.dumps(rows, sort_keys=True, indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    main()
