"""Causal preprocessing matching the four-second training run.

Each input row is a two-second window with 20 samples at 10 Hz. The preceding
two-second row from the same recording supplies the first half of the 4s input.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

CHANNELS = ("rx1", "rx2", "us1", "us2")
CLASSES = ("Fly", "JumpingJack", "Squat")


def required_columns():
    columns = ["source_session", "window_start_source_s"]
    for channel in CHANNELS:
        stem = f"{channel}_rssi_dbm" if channel.startswith("rx") else f"{channel}_mm"
        columns.extend(f"{stem}_{i:02d}" for i in range(20))
        columns.extend(f"{channel}_valid_{i:02d}" for i in range(20))
    return columns


def two_second_array(frame: pd.DataFrame) -> np.ndarray:
    blocks = []
    for channel in CHANNELS:
        stem = f"{channel}_rssi_dbm" if channel.startswith("rx") else f"{channel}_mm"
        values = frame[[f"{stem}_{i:02d}" for i in range(20)]].to_numpy(float)
        valid = frame[[f"{channel}_valid_{i:02d}" for i in range(20)]].to_numpy(bool)
        if not np.isfinite(values).all():
            raise ValueError(f"Nonfinite sensor values in {channel}")
        count = valid.sum(axis=1)
        median = np.array([np.median(values[i, valid[i]]) if count[i] else 0 for i in range(len(frame))])
        blocks.extend((np.where(valid, values, median[:, None]).astype(np.float32), valid.astype(np.float32)))
    return np.stack(blocks, axis=1)


def four_second_array(frame: pd.DataFrame) -> np.ndarray:
    frame = frame.reset_index(drop=True)
    missing = set(required_columns()) - set(frame.columns)
    if missing:
        raise ValueError(f"Missing input columns: {', '.join(sorted(missing)[:8])}")
    if frame.empty:
        raise ValueError("Input has no windows")
    if frame.source_session.isna().any() or frame.window_start_source_s.isna().any():
        raise ValueError("Recording ID and window start must be present")
    starts = frame.window_start_source_s.to_numpy(float)
    if not np.isfinite(starts).all():
        raise ValueError("Window starts must be finite")
    raw = two_second_array(frame)
    previous = np.arange(len(frame))
    for _, group in frame.groupby("source_session", sort=False):
        order = sorted(group.index, key=lambda i: starts[i])
        if len({starts[i] for i in order}) != len(order):
            raise ValueError("Duplicate window start within a recording")
        for current, prior in zip(order[1:], order[:-1]):
            if starts[current] < starts[prior]:
                raise ValueError("Windows out of order")
            if abs(starts[current] - starts[prior] - 2) < .05:
                previous[current] = prior
    past = raw[previous]
    first = previous == np.arange(len(previous))
    past[first] = np.repeat(raw[first, :, :1], 20, axis=2)
    return np.concatenate((past, raw), axis=2)


def statistical_features(raw: np.ndarray) -> np.ndarray:
    if raw.ndim != 3 or raw.shape[1:] != (8, 40):
        raise ValueError("Expected four channels with values and validity, 40 samples each")
    n = 40
    t = np.linspace(-1, 1, n)
    blocks = []
    for k in (0, 2, 4, 6):
        x = raw[:, k, :].astype(float)
        valid = raw[:, k + 1, :] > 0
        count = valid.sum(axis=1)
        median = np.array([np.median(x[i, valid[i]]) if count[i] else 0 for i in range(len(x))])
        x = np.where(valid, x, median[:, None])
        centered = x - x.mean(axis=1, keepdims=True)
        diff = np.diff(x, axis=1)
        energy = np.abs(np.fft.rfft(centered, axis=1)) ** 2
        cols = [x.mean(1), x.std(1), x.min(1), x.max(1), np.ptp(x, axis=1),
                *np.quantile(x, [.25, .5, .75], axis=1), np.mean(np.abs(centered), axis=1),
                np.mean(np.abs(diff), axis=1), diff.std(1), centered @ t / (t @ t)]
        cols += [np.sum(centered[:, :-lag] * centered[:, lag:], axis=1) /
                 (np.sum(centered * centered, axis=1) + 1e-9) for lag in range(1, 6)]
        cols += [energy[:, 1:4].sum(1) / (energy[:, 1:].sum(1) + 1e-9),
                 energy[:, 4:].sum(1) / (energy[:, 1:].sum(1) + 1e-9), count / n]
        blocks.append(np.column_stack(cols))
    return np.column_stack(blocks)
