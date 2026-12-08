from pathlib import Path
from types import SimpleNamespace

from app.services import ai_engine


def test_rejected_weights_never_retry_using_pickle(monkeypatch, tmp_path):
    # An empty local sentinel exercises the failure path without loading any serialized data.
    asset = Path(tmp_path, "sentinel")
    asset.touch()
    settings = SimpleNamespace(model_path=asset, scaler_path=asset, y_scaler_path=asset, environment="development")
    monkeypatch.setattr(ai_engine, "get_settings", lambda: settings)
    attempts = []

    def reject(path, *, map_location, weights_only):
        attempts.append((map_location, weights_only))
        raise ValueError("invalid test checkpoint")

    monkeypatch.setattr(ai_engine.torch, "load", reject)
    instance = ai_engine.AiEngine()
    assert attempts == [("cpu", True)]
    assert not instance.ready
    assert instance.model is None
