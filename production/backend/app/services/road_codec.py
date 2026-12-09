"""Bounded JSON encoding of trusted worker results; never pickle private paths."""

from dataclasses import asdict
from datetime import datetime
from app.road_engine.contract import Dataset, Point
from app.road_engine.network import Segment
from app.road_engine.prepare import PreparedRoute, RoutePiece, TerminalContext
from app.road_engine.matcher import Fix, MatchState, Observation


def encode(value):
    def wire(item):
        if isinstance(item, datetime):
            return item.isoformat()
        if isinstance(item, dict):
            return {k: wire(v) for k, v in item.items()}
        if isinstance(item, (list, tuple)):
            return [wire(v) for v in item]
        return item

    return wire(asdict(value))


def route(data):
    d = dict(data)
    ds = dict(d["dataset"])
    for k in ("source_at", "built_at"):
        ds[k] = datetime.fromisoformat(ds[k])
    d["dataset"] = Dataset(**ds)
    d["calculated_at"] = datetime.fromisoformat(d["calculated_at"])
    for k in ("origin", "destination"):
        d[k] = Point(**d[k])
    pieces = []
    for p in d["pieces"]:
        p = dict(p)
        s = dict(p["source"])
        for k in ("a", "b"):
            s[k] = Point(**s[k])
            p[k] = Point(**p[k])
        p["source"] = Segment(**s)
        pieces.append(RoutePiece(**p))
    d["pieces"] = tuple(pieces)
    d["step_lengths"] = tuple(d["step_lengths"])
    if d["terminal"]:
        t = dict(d["terminal"])
        t["point"] = Point(**t["point"])
        d["terminal"] = TerminalContext(**t)
    return PreparedRoute(**d)


def state(data, r, binding):
    if not data:
        return MatchState.empty(r, binding)
    d = dict(data)
    if d["last_captured_at"]:
        d["last_captured_at"] = datetime.fromisoformat(d["last_captured_at"])
    history = []
    for o in d["history"]:
        o = dict(o)
        f = dict(o["fix"])
        f["point"] = Point(**f["point"])
        f["captured_at"] = datetime.fromisoformat(f["captured_at"])
        o["fix"] = Fix(**f)
        history.append(Observation(**o))
    d["history"] = tuple(history)
    d["recent_identities"] = tuple(d["recent_identities"])
    return MatchState(**d)
