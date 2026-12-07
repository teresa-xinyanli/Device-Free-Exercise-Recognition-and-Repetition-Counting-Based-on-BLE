# BLE + ultrasound repetition count

This directory contains the **original MAE-tuned ExtraTreesRegressor** selected for counting. It is the four-channel model whose grouped evaluation had 24.1% exact, 59.1% within one, 74.4% within two, 80.8% within three, and 2.19 MAE over 536 cumulative-count checkpoints. It is **not** the later accuracy-tuned model.

The model estimates the cumulative number of repetitions directly from a 10 Hz CSV prefix and a known action (`Fly`, `JumpingJack`, or `Squat`). It expects `time_s`, `rx1_rssi_dbm`, `rx1_valid`, `rx2_rssi_dbm`, `rx2_valid`, `us1_mm`, `us1_valid`, `us2_mm`, and `us2_valid` columns, with `time_s` starting at the same origin as the recording used for training. The prefix must include its history from the recording start; a single two-second window is insufficient. `True` action labels were used in counting evaluation. The repository's existing `predict.py` is a separate classifier and is not implicitly connected to this counter.

```bash
pip install -r counting/requirements.txt
python counting/predict_count.py recording.csv Fly
```

The training data had 134 action recordings from seven people; all completed recordings contain exactly 20 repetitions. A no-sensor recording-progress baseline performed better than the model, so these scores do not establish generalization to arbitrary rep totals or new people. Do not present this artifact as a validated live counter. The source hashes and fold-level results are in `regression_report.json`; `count_predictions.csv` contains held-out checkpoint predictions. The `.joblib` file is a full-data deployment fit, not the model used to produce held-out scores. Only load joblib files from trusted sources.

For exact reproduction of a fractional evaluation checkpoint, pass `--cut-time-s` with that checkpoint's unrounded elapsed time; live use defaults to the last sample time, which may differ by up to one 10 Hz sampling interval.
