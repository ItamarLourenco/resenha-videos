#!/usr/bin/env python3
"""Compose the sports-show beat (60 s, or the seconds given) used under the team videos (own work, no license needed).

Usage: .venv-voz/bin/python scripts/sports_beat.py out.wav
"""
import sys
import wave

import numpy as np

SR, BPM = 48000, 124
SECONDS = int(sys.argv[2]) if len(sys.argv) > 2 else 61  # one more than the video
beat = 60 / BPM
rng = np.random.default_rng(7)
mix = np.zeros((int(SR * (SECONDS + 2)), 2))


def add(at, sound, gain, pan=0.0):
    i = int(at * SR)
    s = sound[:max(0, len(mix) - i)]
    mix[i:i + len(s), 0] += s * gain * (1 - max(0, pan))
    mix[i:i + len(s), 1] += s * gain * (1 + min(0, pan))


def t(d):
    return np.arange(int(d * SR)) / SR


def lowpass(x, hz):
    f = np.fft.rfft(x)
    f *= 1 / (1 + (np.fft.rfftfreq(len(x), 1 / SR) / hz) ** 4)
    return np.fft.irfft(f, len(x))


def tone(hz, d, bright):
    x = t(d)
    saw = sum(np.sin(2 * np.pi * hz * k * x * det) / k for k in range(1, 12) for det in (0.997, 1.003))
    return lowpass(saw, bright)


k = t(0.38)
kick = np.sin(2 * np.pi * (48 * k + 5.5 * (1 - np.exp(-k * 32)))) * np.exp(-k * 9)
c = t(0.22)
clap = rng.standard_normal(len(c)) * (np.exp(-c * 26) + 0.6 * np.exp(-((c - 0.018) * 300) ** 2))
clap -= lowpass(clap, 900)
h = t(0.06)
hat = rng.standard_normal(len(h)) * np.exp(-h * 75)
hat -= lowpass(hat, 6500)
tm = t(0.45)
tom = np.sin(2 * np.pi * (82 * tm + 3 * (1 - np.exp(-tm * 20)))) * np.exp(-tm * 7)

CHORDS = [(110.0, (220.0, 261.6, 329.6)), (87.3, (174.6, 220.0, 261.6)),
          (130.8, (196.0, 261.6, 329.6)), (98.0, (196.0, 246.9, 293.7))]  # Am F C G
bars = int(SECONDS / (4 * beat)) + 1
for b in range(bars):
    start, (root, notes) = b * 4 * beat, CHORDS[b % 4]
    full = b >= 2
    for q in range(4):
        add(start + q * beat, kick, 0.9)
        if full and q % 2:
            add(start + q * beat, clap, 0.28)
    for e in range(8):
        add(start + (e + 0.5) * beat / 2, hat, 0.13 if e % 2 else 0.08, 0.3)
        if full:
            x = tone(root, beat * 0.45, 420)
            add(start + e * beat / 2, x * np.exp(-t(beat * 0.45)[:len(x)] * 5), 0.2)
    for e, on in enumerate((1, 0, 0, 1, 0, 0, 1, 0)):  # stabs on the off beats
        if on:
            for j, n in enumerate(notes):
                x = tone(n, 0.3, 2200)
                add(start + e * beat / 2, x * np.exp(-t(0.3)[:len(x)] * 9), 0.07, (j - 1) * 0.5)
    if b % 4 == 3:
        for s in range(4):
            add(start + (3 + s / 4) * beat, tom, 0.35 + s * 0.1, (s - 1.5) * 0.3)

mix = np.tanh(mix[:SECONDS * SR] * 0.8)
mix *= 0.8 / np.abs(mix).max()
with wave.open(sys.argv[1], "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((mix * 32767).astype("<i2").tobytes())
