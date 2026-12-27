"""Generate a short, non-musical notification tone for optional live alerts."""

from functools import lru_cache
from io import BytesIO
import math
import struct
import wave


@lru_cache(maxsize=3)
def alert_tone(severity="HIGH"):
    frequency = {"HIGH": 880, "MEDIUM": 660, "LOW": 440}.get(severity, 660)
    rate = 22050
    samples = bytearray()
    for index in range(int(rate * 0.35)):
        t = index / rate
        envelope = min(1.0, t / 0.015, (0.35 - t) / 0.035)
        value = int(6000 * max(0, envelope) * math.sin(2 * math.pi * frequency * t))
        samples.extend(struct.pack("<h", value))
    output = BytesIO()
    with wave.open(output, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(rate)
        audio.writeframes(samples)
    return output.getvalue()
