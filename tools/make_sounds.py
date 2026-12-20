#!/usr/bin/env python3
"""Make Always Talking With Sona's sounds: soft original chimes, 24-bit, 48,000 Hz,
stereo WAV. Run: python3 tools/make_sounds.py

Always Talking With Sona. Copyright (C) 2026 Carol and Josh (jhdrummer3). AGPL-3.0.
"""
import math
import os
import struct
import wave

RATE = 48000
OUT = os.path.join(os.path.dirname(__file__), "..", "web", "sounds")


def chime(notes, length=0.5, gap=0.09, volume=0.35, pan=0.0):
    """notes: frequencies played one after another, each ringing out."""
    total = int(RATE * (gap * (len(notes) - 1) + length))
    left = [0.0] * total
    right = [0.0] * total
    for i, f in enumerate(notes):
        start = int(RATE * gap * i)
        p = pan + (i - (len(notes) - 1) / 2) * 0.25   # notes move across
        lg, rg = math.cos((p + 1) * math.pi / 4), math.sin((p + 1) * math.pi / 4)
        for n in range(int(RATE * length)):
            if start + n >= total:
                break
            t = n / RATE
            env = min(1.0, t / 0.006) * math.exp(-t * 7)
            s = (math.sin(2 * math.pi * f * t) + 0.3 * math.sin(4 * math.pi * f * t)
                 + 0.1 * math.sin(6 * math.pi * f * t)) * env * volume / 1.4
            left[start + n] += s * lg
            right[start + n] += s * rg
    return left, right


def save(name, lr):
    left, right = lr
    frames = bytearray()
    for a, b in zip(left, right):
        for v in (a, b):
            v = max(-1.0, min(1.0, v))
            frames += struct.pack("<i", int(v * 8388607))[:3]
    with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(3)
        w.setframerate(RATE)
        w.writeframes(bytes(frames))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    save("message", chime([784.0, 1046.5, 1318.5]))          # rising: G C E
    save("sent", chime([1174.7, 880.0], length=0.25, volume=0.25))
    save("notification", chime([659.3, 987.8], length=0.6, gap=0.14))
    # A poke: two quick taps, left then right.
    save("poke", chime([523.3, 523.3], length=0.12, gap=0.11, volume=0.4))
    # A kiss: a soft little rise and fall.
    save("kiss", chime([1046.5, 1396.9, 1174.7], length=0.3, gap=0.06,
                       volume=0.25))
    # A hug: a warm, slow chord that wraps around both ears.
    save("hug", chime([261.6, 329.6, 392.0, 523.3], length=1.0, gap=0.12,
                      volume=0.3))
