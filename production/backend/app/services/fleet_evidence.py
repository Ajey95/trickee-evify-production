"""Read-only deployment binding for provider evidence; financial revisions stay intact."""
from functools import lru_cache
from hashlib import sha256
import json
import os
from pathlib import Path


def source_history_digest(mapping):
    history = (mapping or {}).get('oem_history')
    return sha256(json.dumps(history, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()).hexdigest()


@lru_cache(maxsize=4)
def _bindings(path, expected, size, modified):
    if not expected or size > 131072:
        raise ValueError('Fleet evidence deployment binding needs verification')
    encoded = Path(path).read_bytes()
    if sha256(encoded).hexdigest() != expected:
        raise ValueError('Fleet evidence deployment binding digest mismatch')
    data = json.loads(encoded)
    if data.get('version') != 'fleet-read-evidence-v1' or not isinstance(data.get('accounts'), dict):
        raise ValueError('Fleet evidence deployment binding format needs verification')
    return data


def deployment_activation(asset):
    path = os.environ.get('FLEET_EVIDENCE_BINDINGS_FILE')
    if not path:
        return None
    info = Path(path).stat()
    data = _bindings(path, os.environ.get('FLEET_EVIDENCE_BINDINGS_SHA256'), info.st_size, info.st_mtime_ns)
    binding = data['accounts'].get(getattr(asset, 'id', None))
    if not binding:
        return None
    if (binding.get('partner_id') != getattr(asset, 'partner_id', None)
            or binding.get('vehicle') != asset.external_asset_id
            or not binding.get('operational_vehicle_id')
            or binding['operational_vehicle_id'] != getattr(asset, 'operational_vehicle_id', None)
            or binding.get('source') != getattr(asset, 'source', None)
            or binding.get('source_history_sha256') != source_history_digest(asset.mapping)):
        raise ValueError('Fleet evidence account/source binding changed')
    activation = dict(binding['activation'])
    if activation.get('revision') != data.get('revision'):
        raise ValueError('Fleet evidence deployment revision mismatch')
    return activation
