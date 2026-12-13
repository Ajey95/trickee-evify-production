from copy import deepcopy
from hashlib import sha256
import json
from types import SimpleNamespace
import pytest
from app.services.fleet_evidence import deployment_activation, source_history_digest


def fixture(tmp_path, monkeypatch):
    asset = SimpleNamespace(id='a', partner_id='p', source='dealer-demo-history', external_asset_id='vehicle', operational_vehicle_id='fleet-vehicle',
                            mapping={'oem_history': {'dataset_version': 'provider-v1'}, 'dealer_profile': {'loan': 100}})
    activation = {'revision': 'revision', 'vehicle': 'vehicle', 'source_sha256': 'source'}
    data = {'version': 'fleet-read-evidence-v1', 'revision': 'revision', 'accounts': {'a': {
        'partner_id': 'p', 'vehicle': 'vehicle', 'source': asset.source, 'operational_vehicle_id': asset.operational_vehicle_id,
        'source_history_sha256': source_history_digest(asset.mapping), 'activation': activation}}}
    path = tmp_path / 'bindings.json'
    encoded = json.dumps(data).encode(); path.write_bytes(encoded)
    monkeypatch.setenv('FLEET_EVIDENCE_BINDINGS_FILE', str(path))
    monkeypatch.setenv('FLEET_EVIDENCE_BINDINGS_SHA256', sha256(encoded).hexdigest())
    return asset, activation, path


def test_read_projection_preserves_all_stored_mapping_and_financial_terms(tmp_path, monkeypatch):
    asset, expected, _ = fixture(tmp_path, monkeypatch); before = deepcopy(asset.mapping)
    assert deployment_activation(asset) == expected and asset.mapping == before
    asset.mapping['dealer_profile']['loan'] = 200
    assert deployment_activation(asset) == expected
    asset.id = 'another-account'
    assert deployment_activation(asset) is None


@pytest.mark.parametrize('field,value', [('partner_id', 'another-company'), ('external_asset_id', 'another-vehicle'), ('source', 'manual'), ('operational_vehicle_id', 'another-fleet-vehicle')])
def test_binding_rejects_company_vehicle_and_source_changes(tmp_path, monkeypatch, field, value):
    asset, _, _ = fixture(tmp_path, monkeypatch); setattr(asset, field, value)
    with pytest.raises(ValueError): deployment_activation(asset)


def test_changed_provider_revision_and_corrupt_artifact_are_rejected(tmp_path, monkeypatch):
    asset, _, path = fixture(tmp_path, monkeypatch)
    asset.mapping['oem_history']['dataset_version'] = 'changed'
    with pytest.raises(ValueError): deployment_activation(asset)
    path.write_text('{}')
    with pytest.raises(ValueError): deployment_activation(asset)
