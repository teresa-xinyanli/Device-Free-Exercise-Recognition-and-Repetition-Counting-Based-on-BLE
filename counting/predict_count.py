"""Cumulative repetition count from 10 Hz dual-BLE + dual-ultrasound CSV.

Run: python counting/predict_count.py recording.csv Fly
Only load a model artifact from a trusted source.
"""
import argparse
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

from rssi_features import RSSIFeatures

CHANNELS = ("rx1", "rx2", "us1", "us2")
ACTIONS = ("Fly", "JumpingJack", "Squat")


def channel_features(frame, channel):
    column = f"{channel}_rssi_dbm" if channel.startswith("rx") else f"{channel}_mm"
    valid = frame[f"{channel}_valid"].to_numpy(dtype=bool)
    values = frame[column].to_numpy(dtype=float)
    if not np.isfinite(values).all():
        raise ValueError(f"Nonfinite values in {column}")
    observed = pd.Series(np.where(valid, values, np.nan)).ffill().fillna(0).to_numpy()
    windows = sliding_window_view(np.pad(observed, (19, 0), mode="edge"), 20)
    valid_windows = sliding_window_view(np.pad(valid.astype(float), (19, 0)), 20)
    return np.column_stack((RSSIFeatures().fit_transform(windows), observed,
                            valid.astype(float), valid_windows.mean(axis=1)))


def prefix_features(frame, cut_time_s=None):
    if len(frame) < 5:
        raise ValueError("At least five samples are required")
    times = frame.time_s.to_numpy(dtype=float)
    if not np.all(np.diff(times) > 0) or abs(np.median(np.diff(times)) - 0.1) > 0.005:
        raise ValueError("Expected a monotonic 10 Hz time_s series")
    observed = np.column_stack([channel_features(frame, c) for c in CHANNELS])
    # Evaluation checkpoints can fall between samples; pass their exact time
    # when reproducing reported scores. Live use defaults to the last sample.
    cut = float(times[-1] if cut_time_s is None else cut_time_s)
    if abs(cut - times[-1]) > .101:
        raise ValueError("cut_time_s must lie within one sampling interval of the prefix end")
    columns = [cut, float(len(observed)) / 10]
    for part in (observed, observed[:max(1, len(observed)//2)],
                 observed[len(observed)//2:]):
        columns.extend(np.mean(part, axis=0))
        columns.extend(np.std(part, axis=0))
    columns.extend(np.percentile(observed, (10, 50, 90), axis=0).ravel())
    return np.asarray(columns, dtype=np.float32)[None]


def predict(frame, action, model_path=None, cut_time_s=None):
    if action not in ACTIONS:
        raise ValueError(f"Action must be one of: {', '.join(ACTIONS)}")
    artifact = joblib.load(model_path or Path(__file__).with_name("model.joblib"))
    if tuple(artifact["channels"]) != CHANNELS:
        raise ValueError("Incompatible model channels")
    raw = float(artifact["models"][action]["model"].predict(prefix_features(frame, cut_time_s))[0])
    return {"action": action, "estimated_repetitions": max(0, int(np.rint(raw))),
            "raw_prediction": raw}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("action", choices=ACTIONS)
    parser.add_argument("--cut-time-s", type=float, default=None)
    args = parser.parse_args()
    print(predict(pd.read_csv(args.csv), args.action, cut_time_s=args.cut_time_s))
