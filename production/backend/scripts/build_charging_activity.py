"""Build a new immutable status projection from unchanged original Parquet files."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys
from collections import defaultdict

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.charging_observations import derive_vehicle, canonical, VERSION, POLICIES, UNSUPPORTED


def build(source, output, cutoff):
    import pyarrow.parquet as pq
    root, target = Path(source).resolve(strict=True), Path(output).resolve()
    if target.is_relative_to(root):
        raise ValueError('Write the derived catalogue outside the original source directory')
    index = list(csv.DictReader((root / 'vehicle_index.csv').open(encoding='utf-8-sig')))
    expected = {row['ckvid']: row for row in index}
    files, vehicles = [], {}
    for oem in ('bajaj', 'euler', 'jsa', 'mahindra', 'montra', 'piaggio'):
        path = root / (oem + '.parquet')
        fingerprint = sha256(path.read_bytes()).hexdigest()
        policy = POLICIES.get(oem)
        field = policy['field'] if policy else UNSUPPORTED[oem][0]
        columns = {'ckvid', 'recorded_at', field} | ({policy['clock']} if policy else set())
        table = pq.read_table(path, columns=sorted(columns))
        grouped = defaultdict(list)
        for ordinal, row in enumerate(table.to_pylist()):
            vehicle = str(row['ckvid'])
            if vehicle not in expected or expected[vehicle]['oem'] != oem:
                raise ValueError('Vehicle/OEM differs from original index')
            grouped[vehicle].append({**row, 'source_row': ordinal})
        for vehicle, rows in grouped.items():
            if len(rows) != int(expected[vehicle]['rows']):
                raise ValueError('Vehicle row count differs from original index')
            vehicles[vehicle] = derive_vehicle(oem, vehicle, rows, fingerprint, cutoff)
        if sha256(path.read_bytes()).hexdigest() != fingerprint:
            raise ValueError('Source changed during the read')
        files.append(dict(name=path.name, sha256=fingerprint, rows=table.num_rows))
    if set(vehicles) != set(expected) or len(vehicles) != 20:
        raise ValueError('Expected every supplied vehicle exactly once')
    result = dict(version=VERSION, dataset_version='provider-20261209-v1', evidence_cutoff=cutoff,
                  timezone='Asia/Kolkata', files=files,
                  source_fingerprint=sha256(''.join(f['sha256'] for f in files).encode()).hexdigest(),
                  vehicles=vehicles)
    result['projection_fingerprint'] = sha256(canonical(result).encode()).hexdigest()
    content = (canonical(result) + '\n').encode()
    if target.exists() and target.read_bytes() != content:
        raise ValueError('Changed calculations or inputs need a new immutable catalogue filename/version')
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--evidence-cutoff', required=True)
    args = parser.parse_args()
    data = build(args.source, args.output, args.evidence_cutoff)
    print(json.dumps(dict(version=data['version'], source_fingerprint=data['source_fingerprint'],
                          vehicles=len(data['vehicles']), periods=sum(len(v['periods']) for v in data['vehicles'].values()))))
