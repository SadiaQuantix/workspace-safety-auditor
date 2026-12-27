import sys
import unittest
import wave
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from monitoring.alert_audio import alert_tone


class AlertAudioTests(unittest.TestCase):
    def test_tone_is_short_mono_wav(self):
        with wave.open(BytesIO(alert_tone()), "rb") as audio:
            self.assertEqual(audio.getnchannels(), 1)
            self.assertEqual(audio.getsampwidth(), 2)
            self.assertAlmostEqual(audio.getnframes() / audio.getframerate(), 0.35, places=3)

    def test_severity_tones_differ(self):
        self.assertNotEqual(alert_tone("HIGH"), alert_tone("MEDIUM"))
        self.assertNotEqual(alert_tone("MEDIUM"), alert_tone("LOW"))


if __name__ == "__main__":
    unittest.main()
