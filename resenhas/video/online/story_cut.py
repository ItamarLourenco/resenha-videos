#!/usr/bin/env python3
"""The story: the finished video without the scenes marked "extra", since Instagram takes 60 s at most.

Usage: story_cut.py palmeiras silent.mp4 story.mp4
The images are cut where the wipe between two scenes covers the screen, so nothing is rendered again; the sound is
mixed again over the cut. What is still over 60 s is played a little faster.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

VIDEO = Path(__file__).resolve().parents[1]
FPS, MOST, MAX_SPEEDUP = 30, 59.8, 1.15
slug, silent, out = sys.argv[1], sys.argv[2], sys.argv[3]
name = f"{slug}-story"
read = lambda path: json.loads((VIDEO / "src/times" / path).read_text())
write = lambda path, what: (VIDEO / "src/times" / path).write_text(json.dumps(what, ensure_ascii=False, indent=1))
ffmpeg = lambda *args: subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], check=True)

script, voice = read(f"{slug}.json"), read(f"{slug}.voice.json")
each = (script["seconds"] * FPS - sum(v["frames"] for v in voice)) // len(voice)  # as in lengths(), Time.tsx
kept, pieces, at = [], [], 0
for s, v in zip(script["scenes"], voice, strict=True):
    end = at + v["frames"] + each
    if not s.get("extra"):
        kept.append((s, v))
        pieces.append((at, end))
    at = end
seconds = sum(b - a for a, b in pieces) / FPS
speed = max(1, seconds / MOST)
if speed > MAX_SPEEDUP:
    raise SystemExit(f"the story would need to be {speed:.2f}x faster: no story")
write(f"{name}.json", {**script, "seconds": seconds, "scenes": [s for s, _ in kept]})
write(f"{name}.voice.json", [v for _, v in kept])
with tempfile.TemporaryDirectory() as tmp:  # mix.py writes the cover's moment next to its file
    cut, mixed = f"{tmp}/cut.mp4", f"{tmp}/mixed.mp4"
    graph = ";".join(f"[0:v]trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS[p{n}]" for n, (a, b) in enumerate(pieces))
    h264 = ("-c:v", "libx264", "-crf", 17, "-preset", "veryfast", "-pix_fmt", "yuv420p", "-r", FPS)
    ffmpeg("-i", silent, "-filter_complex", f"{graph};{''.join(f'[p{n}]' for n in range(len(pieces)))}concat=n={len(pieces)}:v=1[o]", "-map", "[o]", *h264, cut)
    subprocess.run([sys.executable, VIDEO / "online/mix.py", name, cut, mixed], check=True)
    if speed > 1:
        ffmpeg("-i", mixed, "-vf", f"setpts=PTS/{speed}", "-af", f"atempo={speed}", *h264, "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", out)
    else:
        ffmpeg("-i", mixed, "-c", "copy", "-movflags", "+faststart", out)
print(f"story: {len(kept)} of {len(voice)} scenes, {seconds / speed:.1f} s, speed x{speed:.2f}")
