import unittest

import numpy as np
import pandas as pd

from multisensor_4s.features import four_second_array
from multisensor_4s.predict import load_artifact, predict_frame


def sample(session, start, offset=0):
    row = {"source_session": session, "window_start_source_s": start}
    for channel, stem, value in (("rx1", "rx1_rssi_dbm", -70),
                                 ("rx2", "rx2_rssi_dbm", -64),
                                 ("us1", "us1_mm", 900),
                                 ("us2", "us2_mm", 1200)):
        for i in range(20):
            row[f"{stem}_{i:02d}"] = value + offset + i % 4
            row[f"{channel}_valid_{i:02d}"] = 1
    return row


class FourSensorPredictionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.artifact = load_artifact()

    def test_no_future_window_and_recording_reset(self):
        first = sample("A", 0)
        later = sample("A", 2, 20)
        separate = sample("B", 0)
        pair = pd.DataFrame([first, later, separate])
        output = predict_frame(pair, self.artifact)
        first_only = predict_frame(pd.DataFrame([first]), self.artifact)
        separate_only = predict_frame(pd.DataFrame([separate]), self.artifact)
        columns = ["score_Fly", "score_JumpingJack", "score_Squat"]
        np.testing.assert_allclose(output.loc[0, columns].to_numpy(float),
                                   first_only.loc[0, columns].to_numpy(float), atol=1e-7)
        np.testing.assert_allclose(output.loc[2, columns].to_numpy(float),
                                   separate_only.loc[0, columns].to_numpy(float), atol=1e-7)
        np.testing.assert_allclose(output[columns].sum(axis=1), 1, rtol=1e-6)

    def test_four_second_window_uses_only_contiguous_history(self):
        frame = pd.DataFrame([sample("A", 0), sample("A", 2, 20), sample("A", 8, 30)])
        window = four_second_array(frame)
        self.assertEqual(window.shape, (3, 8, 40))
        np.testing.assert_allclose(window[1, 0, :20], window[0, 0, 20:])
        self.assertTrue(np.all(window[2, 0, :20] == window[2, 0, 20]))


if __name__ == "__main__":
    unittest.main()
