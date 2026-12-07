"""Offline, causal four-sensor action inference with the exploratory 4s pair."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

try:
    from .features import CLASSES, four_second_array, statistical_features
except ImportError:  # direct script invocation
    from features import CLASSES, four_second_array, statistical_features

HERE = Path(__file__).resolve().parent


def load_artifact():
    meta = json.loads((HERE / "model_manifest.json").read_text(encoding="utf-8"))
    path = HERE / meta["path"]
    if hashlib.sha256(path.read_bytes()).hexdigest() != meta["sha256"]:
        raise ValueError("Model checksum mismatch")
    artifact = joblib.load(path)  # Load only the trusted model shipped in this repository.
    for name in ("lightgbm", "minirocket_classifier", "minirocket_calibrator"):
        if tuple(artifact[name].classes_) != CLASSES:
            raise ValueError(f"Class order mismatch in {name}")
    if tuple(artifact["class_order"]) != CLASSES:
        raise ValueError("Artifact class order mismatch")
    return artifact


def predict_frame(frame: pd.DataFrame, artifact: dict, alpha: float = .3) -> pd.DataFrame:
    if not 0 < alpha <= 1:
        raise ValueError("EMA alpha must be in (0, 1]")
    frame = frame.reset_index(drop=True)
    windows = four_second_array(frame)
    light = artifact["lightgbm"].predict_proba(statistical_features(windows))
    ridge = artifact["minirocket_classifier"].decision_function(
        artifact["minirocket_transform"].transform(windows))
    rocket = artifact["minirocket_calibrator"].predict_proba(ridge)
    fused = .5 * light + .5 * rocket
    smoothed = fused.copy()
    starts = frame.window_start_source_s.to_numpy(float)
    for _, group in frame.groupby("source_session", sort=False):
        previous = None
        for i in sorted(group.index, key=lambda i: starts[i]):
            previous = fused[i] if previous is None else alpha * fused[i] + (1 - alpha) * previous
            smoothed[i] = previous
    out = frame[[c for c in ("window_id", "source_session", "window_start_source_s") if c in frame]].copy()
    out["prediction"] = np.asarray(CLASSES)[np.argmax(smoothed, axis=1)]
    for i, label in enumerate(CLASSES):
        out[f"score_{label}"] = smoothed[:, i]
    return out


def main():
    parser = argparse.ArgumentParser(description="Four-sensor Fly / JumpingJack / Squat classification")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--ema-alpha", type=float, default=.3)
    args = parser.parse_args()
    output = predict_frame(pd.read_csv(args.input), load_artifact(), args.ema_alpha)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    output.to_csv(args.output, index=False)
    print(f"Saved {len(output)} action predictions to {args.output}")


if __name__ == "__main__":
    main()
