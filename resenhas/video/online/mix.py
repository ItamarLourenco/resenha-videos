#!/usr/bin/env python3
"""Put the sound on the rendered video: the voice, terrace drums and a stadium crowd.

Usage: mix.py palmeiras silent.mp4 out.mp4
"bed" in the script is the volume of the background, in dB (-7 if missing).
The background drops while the voice speaks, and the crowd roars on each result of a "scores" scene.
Crowd: Freesound 528799 by D.jones (CC0). Drums: scripts/terrace_drums.py.
"""
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

VIDEO = Path(__file__).resolve().parents[1]
FPS = 30
LEAD = 5  # frames before the voice in each scene, as in Time.tsx


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], check=True)


def main(slug, silent, out):
    script = json.loads((VIDEO / f"src/times/{slug}.json").read_text())
    voice = json.loads((VIDEO / f"src/times/{slug}.voice.json").read_text())
    seconds, at, starts = script["seconds"], 0, []
    each = (round(seconds * FPS) - sum(v["frames"] for v in voice)) // len(voice)
    for v in voice:
        starts.append(at)
        at += v["frames"] + each
    ms = lambda frame: round(frame / FPS * 1000)
    # the end of the opening, complete and still before the cut: Instagram's cover (instagram.py)
    Path(out).with_name("capa.txt").write_text(f"{ms(starts[1] - 14)}\n")
    roars = [ms(start + cue + LEAD + 12) for s, v, start in zip(script["scenes"], voice, starts)
             if s["type"] == "scores" or s.get("roar") for cue in v["cues"][1:][:s.get("roar", 99)]]
    with tempfile.TemporaryDirectory() as tmp:
        speech, drums, bed = (Path(tmp) / f"{n}.wav" for n in ("speech", "drums", "bed"))
        inputs = [x for v in voice for x in ("-i", VIDEO / "public" / v["src"])]
        delays = ";".join(f"[{n}]aresample=48000,adelay={ms(s + LEAD)}:all=1[a{n}]" for n, s in enumerate(starts))
        ffmpeg(*inputs, "-filter_complex", f"{delays};{''.join(f'[a{n}]' for n in range(len(voice)))}"
               f"amix={len(voice)}:normalize=0,apad=whole_dur={seconds},atrim=0:{seconds},loudnorm=I=-16:TP=-1.5",
               "-ar", 48000, "-ac", 2, speech)
        if script.get("sound") == "beat":  # no stadium: a beat of our own
            subprocess.run([sys.executable, VIDEO / "scripts/sports_beat.py", drums, str(math.ceil(seconds) + 1)], check=True)
            ffmpeg("-i", drums, "-af", "loudnorm=I=-25:TP=-3", "-ar", 48000, "-ac", 2, bed)
        else:
            subprocess.run([sys.executable, VIDEO / "scripts/terrace_drums.py", drums, str(math.ceil(seconds) + 1)], check=True)
            ffmpeg("-i", drums, "-stream_loop", 1, "-i", VIDEO / "public/torcida.mp3", "-filter_complex",
                   "[0]loudnorm=I=-25:TP=-3,aresample=48000[a];[1]loudnorm=I=-25:TP=-3,aresample=48000[b];"
                   "[a][b]amix=2:normalize=0", "-ar", 48000, bed)
        graph = (f"[1]asplit[v][k];[2]atrim=0:{seconds},volume={script.get('bed', -7)}dB,afade=t=in:d=0.2,afade=t=out:st={seconds - 1.4}:d=1.4[b];"
                 "[b][k]sidechaincompress=threshold=0.03:ratio=3:attack=15:release=350[d];")
        for n, r in enumerate(roars):
            graph += f"[{3 + n}]volume={script.get('bed', -7) - 5}dB,adelay={r}:all=1[r{n}];"
        graph += (f"[v][d]{''.join(f'[r{n}]' for n in range(len(roars)))}amix={2 + len(roars)}:normalize=0,"
                  f"atrim=0:{seconds},volume=2dB,aresample=192000,"
                  "alimiter=limit=0.75:attack=3:release=60:level=false,aresample=48000[o]")
        roar = [x for _ in roars for x in ("-i", VIDEO / "public/torcida-gol.mp3")]
        ffmpeg("-i", silent, "-i", speech, "-i", bed, *roar, "-filter_complex", graph, "-map", "0:v", "-map", "[o]",
               "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", out)
    length = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out],
                                  capture_output=True, text=True, check=True).stdout)
    if abs(length - seconds) > 0.3:
        raise SystemExit(f"the video has {length:.1f} s instead of {seconds}")
    print(f"{out}: {length:.1f} s, roars at {roars} ms")


main(*sys.argv[1:])
