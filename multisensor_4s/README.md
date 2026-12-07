# Four-sensor, four-second exercise classifier (exploratory)

This folder contains the full-data LightGBM + MiniROCKET action classifier using **RX1/RX2 BLE RSSI and US1/US2 ultrasonic distance**. It averages class-aligned probabilities 50:50, then applies a causal exponential moving average (EMA, alpha=0.3). It classifies Fly, JumpingJack and Squat. It does **not** detect background/Idle or count repetitions.

## Use

Use Python 3.13 in a separate environment from the older single-BLE model at the repository root:

```bash
python -m venv .venv
python -m pip install -r multisensor_4s/requirements.txt
python multisensor_4s/predict.py --input your_two_second_windows.csv --output predictions.csv
python -m unittest discover -s multisensor_4s/tests -v
```

Each input row is a **two-second window at 10 Hz**, with `source_session` and `window_start_source_s`. For each of `rx1`, `rx2`, `us1`, `us2`, supply 20 values and 20 validity indicators (`0` or `1`):

| Channel | Values (00-19) | Validity (00-19) |
|---|---|---|
| RX1 BLE | `rx1_rssi_dbm_00` ... `_19` | `rx1_valid_00` ... `_19` |
| RX2 BLE | `rx2_rssi_dbm_00` ... `_19` | `rx2_valid_00` ... `_19` |
| US1 | `us1_mm_00` ... `_19` | `us1_valid_00` ... `_19` |
| US2 | `us2_mm_00` ... `_19` | `us2_valid_00` ... `_19` |

An optional `window_id` is copied to the output. Within each recording, contiguous windows start two seconds apart. The predictor combines the current window with the preceding window from the same `source_session` to form a causal four-second input. For the first or a discontinuous window it pads the missing history, as in training. It sorts by window start within each recording and resets EMA between recordings. The input geometry and sensor preprocessing must match the training setup. Scores are model outputs, not validated confidence guarantees. Loading the joblib artifact requires trusting its source.

## Evaluation and limits

| Recording-grouped action windows (1,865 windows / 134 action recordings) | Overall accuracy | Fly recall | JumpingJack recall | Squat recall | Macro-F1 |
|---|---:|---:|---:|---:|---:|
| Four-second pair + EMA(.3) | **81.55%** | 94.07% | 63.92% | 79.53% | 0.7994 |
| Prior two-second pair + EMA(.3) | 80.43% | 92.86% | 58.57% | 81.31% | 0.7843 |

Leave-one-person-out accuracy for the four-second pair was **52.17%** across seven participants. The 1.13-point recording improvement has a recording-grouped bootstrap 95% interval of **-1.78 to +3.90 points**. The four-second window was chosen after screening the same recording dataset; these are exploratory grouped results, **not** an independent test or a demonstrated improvement over the two-second pair. The saved artifact is a full-data refit; its own training predictions are not validation scores.

All recordings principally contain one action. Action switches, start/stop detection, Idle, and end-to-end repetition counting are untested. Four seconds of input must be acquired before a complete window is available; EMA adds decision inertia. The published raw data are intentionally excluded from this repository. The model manifest records training CSV hashes and the artifact checksum.

Training and fold probability caches are in the separately archived training package `Final_LightGBM_MiniROCKET_20261207.zip`, including `fit_final_4s_pair_1207.py` and its dependent scripts. This repository publishes the fitted classifier and its inference interface; the existing root BLE model remains available separately.
