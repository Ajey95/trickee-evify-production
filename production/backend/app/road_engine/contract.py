from dataclasses import dataclass
from datetime import datetime, timedelta
import math
import re

SERVICE_BOUNDS = (72.735, 21.125, 72.910, 21.245)
IMPORT_BOUNDS = (72.706, 21.098, 72.939, 21.272)
PROFILES = {'motor_scooter': 'moped', 'motorcycle': 'motorcycle', 'auto': 'motorcar'}


class EngineError(ValueError):
    """Closed reason codes only; never propagate native errors, URLs or public names."""


def utc_time(value: datetime) -> bool:
    return isinstance(value, datetime) and value.tzinfo is not None and value.utcoffset() is not None


@dataclass(frozen=True)
class Point:
    lon: float
    lat: float

    def valid(self) -> bool:
        return all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in (self.lon, self.lat)) and -180 <= self.lon <= 180 and -90 <= self.lat <= 90

    def inside(self, bounds=SERVICE_BOUNDS, margin=0.0) -> bool:
        return self.valid() and bounds[0]+margin < self.lon < bounds[2]-margin and bounds[1]+margin < self.lat < bounds[3]-margin


@dataclass(frozen=True)
class Dataset:
    version: str
    graph_sha256: str
    road_sha256: str
    admin_sha256: str
    timezone_sha256: str
    source_at: datetime
    built_at: datetime
    timezone_version: str
    engine: str = '3.9.3'
    license: str = 'ODbL-1.0'

    def unavailable(self, now: datetime) -> str | None:
        if not all(utc_time(t) for t in (now, self.source_at, self.built_at)):
            return 'dataset_time_invalid'
        if not self.version or len(self.version) > 128 or any(not re.fullmatch('[a-f0-9]{64}', h) for h in (self.graph_sha256,self.road_sha256,self.admin_sha256,self.timezone_sha256)):
            return 'dataset_identity_invalid'
        if self.engine != '3.9.3' or self.timezone_version != '2026f' or self.license != 'ODbL-1.0':
            return 'dataset_version_unsupported'
        if self.source_at > now or self.built_at > now or self.built_at < self.source_at:
            return 'source_future'
        if now >= self.source_at + timedelta(days=7):
            return 'source_expired'
        return None

    @property
    def expires_at(self):
        return self.source_at + timedelta(days=7)
