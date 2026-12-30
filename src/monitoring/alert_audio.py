"""Generate distinct warning, critical, and resolved notification tones."""
from functools import lru_cache
from io import BytesIO
import math
import struct
import wave


@lru_cache(maxsize=3)
def alert_tone(severity="HIGH"):
    """Return a short WAV alert: double beep, urgent triple alarm, or resolve chime."""
    severity = str(severity).upper()
    rate = 22050
    samples = bytearray()

    if severity == "HIGH":
        # Critical: three urgent, high-pitched pulses.
        pattern = [(1046, 0.08), (0, 0.035), (1046, 0.08), (0, 0.035), (1318, 0.12)]
    elif severity == "LOW":
        # Resolved: two soft descending confirmation notes.
        pattern = [(784, 0.10), (0, 0.04), (587, 0.21)]
    else:
        # Warning: two moderate beeps.
        pattern = [(660, 0.10), (0, 0.05), (660, 0.20)]

    for frequency, duration in pattern:
        count = int(rate * duration)
        for index in range(count):
            t = index / rate
            if frequency == 0:
                value = 0
            else:
                fade_in = min(1.0, t / 0.012)
                fade_out = min(1.0, (duration - t) / 0.025)
                envelope = max(0.0, min(fade_in, fade_out))
                value = int(5200 * envelope * math.sin(2 * math.pi * frequency * t))
            samples.extend(struct.pack("<h", value))

    output = BytesIO()
    with wave.open(output, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(rate)
        audio.writeframes(samples)
    return output.getvalue()
