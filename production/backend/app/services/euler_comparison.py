"""Scoped comparison derived from the Euler archive used by the charging projection."""
import json
from functools import lru_cache
from pathlib import Path

from app.services.charging_activity import recorded_for_asset


@lru_cache(maxsize=1)
def comparison_catalogue():
    return json.loads((Path(__file__).parents[1] / "data/euler_comparison_v1.json").read_text(encoding="utf8"))


def for_vehicle(asset, start, end):
    data = comparison_catalogue()
    days = data["vehicles"].get(asset.external_asset_id)
    if days is None:
        return None
    history = (asset.mapping or {}).get("oem_history") or {}
    directly_bound = (history.get("dataset") == "euler.parquet" and
                      history.get("source_file_hash") == data["source_sha256"])
    if not directly_bound:
        bound = recorded_for_asset(asset, start, end)
        if bound.get("source_sha256") != data["source_sha256"]:
            return None
    return {date: {**value, "route_pairs": [pair for pair in value["route_pairs"]
                                           if str(start) <= pair["previous"]["date"]]}
            for date, value in days.items() if str(start) <= date <= str(end)}
