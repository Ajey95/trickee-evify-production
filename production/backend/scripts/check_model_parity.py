"""Compare the committed V4.1 artifacts on deterministic synthetic inputs.

Run from production/backend with python -m scripts.check_model_parity [--output PATH].
The expected values came from the CPU Torch 2.2.2 runtime. This checks numerical
compatibility; the generated matrices have no field measurements or accuracy labels.
"""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import sklearn
import torch

from app.config import get_settings
from app.services.ai_engine import FEATURE_COLS, ai_engine

BASELINE = Path(__file__).with_name("model_parity_baseline222.json")
ABS_TOLERANCE = 0.000001


def check():
    expected = json.loads(BASELINE.read_text(encoding="utf-8"))
    settings = get_settings()
    assets = {"model": settings.model_path, "scaler": settings.scaler_path, "y_scaler": settings.y_scaler_path}
    hashes = {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in assets.items()}
    if hashes != expected["asset_sha256"] or list(FEATURE_COLS) != expected["feature_order"]:
        raise ValueError("V4.1 model, scaler, or feature order changed")
    if not ai_engine.ready:
        raise ValueError(f"Model failed to initialize: {ai_engine.load_error}")
    torch.load(settings.model_path, map_location="cpu", weights_only=True)
    torch.set_num_threads(1)
    results = []
    for case in expected["results"]:
        phase = np.arange(20, dtype=np.float32)[:, None] * 0.17
        cols = np.arange(len(FEATURE_COLS), dtype=np.float32)[None, :] * 0.11
        template = case["center"] + np.sin(phase + cols) * 0.05
        matrix = ai_engine.scaler.inverse_transform(template).astype(np.float32)
        matrix_hash = hashlib.sha256(matrix.tobytes()).hexdigest()
        if matrix_hash != case["matrix_sha256"]:
            raise ValueError(f"Synthetic matrix changed at center {case['center']}")
        scaled = ai_engine.scaler.transform(matrix).astype(np.float32)
        with torch.no_grad():
            output = ai_engine.model(torch.tensor(scaled).unsqueeze(0)).numpy().reshape(-1, 1)
        observed = {"scaled_output": float(output[0, 0]),
                    "soc_delta": float(ai_engine.y_scaler.inverse_transform(output)[0, 0])}
        errors = {key: abs(value - case[key]) for key, value in observed.items()}
        if any(not math.isfinite(error) or error > ABS_TOLERANCE for error in errors.values()):
            raise ValueError(f"Output drift at center {case['center']}: {errors}")
        results.append({"center": case["center"], "matrix_sha256": matrix_hash,
                        **observed, "absolute_error": errors})
    return {"purpose": expected["purpose"], "asset_sha256": hashes, "feature_order": list(FEATURE_COLS),
            "absolute_tolerance": ABS_TOLERANCE, "results": results,
            "runtime": {"python": sys.version.split()[0], "torch": torch.__version__,
                        "numpy": np.__version__, "sklearn": sklearn.__version__}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = json.dumps(check(), indent=2)
    if args.output:
        args.output.write_text(report + "\n", encoding="utf-8")
    print(report)
