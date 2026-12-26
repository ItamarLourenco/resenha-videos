#!/usr/bin/env python3
"""Compose 60 s of terrace drums (surdo, snare and hand claps), own work, no license needed.

Usage: python3 scripts/terrace_drums.py out.wav
"""
import sys
import wave

import numpy as np

SR, BPM, SECONDS = 48000, 104, int(sys.argv[2]) if len(sys.argv) > 2 else 61
step = 60 / BPM / 4
rng = np.random.default_rng(11)
mix = np.zeros((SR * (SECONDS + 2), 2))


def add(at, sound, gain, pan=0.0):
    i = int(max(0, at + rng.normal(0, 0.005)) * SR)  # people, not a machine
    s = sound[:max(0, len(mix) - i)] * gain * rng.uniform(0.85, 1.1)
    mix[i:i + len(s), 0] += s * (1 - max(0, pan))
    mix[i:i + len(s), 1] += s * (1 + min(0, pan))


def t(d):
    return np.arange(int(d * SR)) / SR


def band(x, low, high):
    f, hz = np.fft.rfft(x), np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(f * (1 / (1 + (hz / high) ** 4)) * (1 - 1 / (1 + (hz / low) ** 4)), len(x))


def surdo(hz, decay):
    x = t(0.9)
    skin = np.sin(2 * np.pi * (hz * x + 1.2 * (1 - np.exp(-x * 30)))) + 0.35 * np.sin(2 * np.pi * hz * 1.59 * x) * np.exp(-x * 8)
    return skin * np.exp(-x * decay) + 0.25 * band(rng.standard_normal(len(x)), 200, 1500) * np.exp(-x * 60)


def snare():
    x = t(0.16)
    return band(rng.standard_normal(len(x)), 900, 7000) * np.exp(-x * 34) + 0.3 * np.sin(2 * np.pi * 210 * x) * np.exp(-x * 40)


def claps():
    out = np.zeros(int(0.25 * SR))
    for _ in range(14):  # a group of hands, never exactly together
        x, i = t(0.07), int(rng.uniform(0, 0.035) * SR)
        out[i:i + len(x)] += band(rng.standard_normal(len(x)), 700, 4500) * np.exp(-x * 90) * rng.uniform(0.4, 1)
    return out / 3


low, high = surdo(58, 4.5), surdo(74, 6)
for bar in range(int(SECONDS / (16 * step)) + 1):
    b = bar * 16 * step
    add(b, high, 0.55), add(b + 4 * step, low, 0.95), add(b + 8 * step, high, 0.55), add(b + 12 * step, low, 0.95)
    add(b + 11 * step, high, 0.35), add(b + 15 * step, high, 0.4)
    for s in range(16):
        add(b + s * step, snare(), 0.2 if s in (0, 3, 6, 10, 12, 14) else 0.06, 0.35)
    if bar >= 1:
        for s in (4, 12) if bar % 4 != 3 else (4, 8, 10, 12):
            add(b + s * step, claps(), 0.45, -0.25)

# short stadium echo
for delay, gain in ((0.09, 0.22), (0.17, 0.14), (0.29, 0.08)):
    n = int(delay * SR)
    mix[n:] += mix[:-n, ::-1] * gain
mix = np.tanh(mix[:SECONDS * SR] * 0.9)
mix *= 0.8 / np.abs(mix).max()
with wave.open(sys.argv[1], "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((mix * 32767).astype("<i2").tobytes())
