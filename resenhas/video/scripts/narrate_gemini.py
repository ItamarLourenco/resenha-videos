#!/usr/bin/env python3
"""Narrate a one-minute team video (Time.tsx) with Gemini TTS (Google AI Studio).

Usage: python3 scripts/narrate_gemini.py palmeiras [--voice Charon]
       python3 scripts/narrate_gemini.py palmeiras --sample Puck Charon Fenrir
The key is GEMINI_API_KEY, from the environment, ~/.config/impulso-web/gemini.env or
~/.env (never copied to the project).

The whole script is one request (the free tier allows 10 a day), cut into scenes afterwards. Gemini
gives no word times: a local speech recognizer (faster-whisper) finds when each "|" cue of "say" is
spoken, and also checks that the voice said the script. Same output as narrate_team.py: public/voice/times/<slug>/<n>.wav and
src/times/<slug>.voice.json. Audio is cached by text, voice and style, so a rerun is not billed again.
"""
import argparse
import base64
import difflib
import hashlib
import json
import os
import re
import subprocess
import time
import unicodedata
import urllib.error
import urllib.request
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "out" / "voice-cache"
URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODEL = "gemini-3.8-flash-tts"
LITE = "gemini-3.8-flash-lite-tts"
OTHERS = ["gemini-3.1-flash-tts-preview", "gemini-2.5-flash-preview-tts"]  # each model has its own daily limit
STYLE = "Português do Brasil. Âncora de telejornal esportivo: sério, grave, seguro, ritmo firme, sem sorriso na voz e sem empolgação."
FPS = 30
MAX_SPEEDUP = 1.15  # above this the voice sounds rushed: shorten the script instead
MIN_SPEED, PAUSE = 0.93, 1.6
MIN_MATCH = 0.75


class Unavailable(SystemExit):
    """The model takes no more requests today, or not this one: asking again is no use."""


def key():
    if os.environ.get("GEMINI_API_KEY"):
        return os.environ["GEMINI_API_KEY"]
    for file in (Path.home() / ".config/impulso-web/gemini.env", Path.home() / ".env"):
        for line in file.read_text().splitlines() if file.exists() else []:
            m = re.match(r"(?:export )?GEMINI_API_KEY=(.+)", line.strip())
            if m:
                return m[1].strip().strip("'\"")
    raise SystemExit("GEMINI_API_KEY not found (environment, ~/.config/impulso-web/gemini.env, ~/.env)")


def speak(text, voice, style, model=MODEL):
    """WAV file with the text spoken, from the cache or from the API."""
    name = hashlib.sha256(json.dumps([model, text, voice, style]).encode()).hexdigest()[:20]
    dest = CACHE / f"{name}.wav"
    if dest.exists():
        return dest
    body = {"model": model, "response_format": {"type": "audio"},
            "generation_config": {"speech_config": [{"voice": voice}]},
            "input": [{"type": "user_input", "content": [{"type": "text", "text": text, "annotations": [
                {"type": "speech_metadata", "style": style}]}]}]}
    if model in OTHERS:  # these take the style in the text itself
        body["input"][0]["content"] = [{"type": "text", "text": f"Leia em voz alta só o texto depois dos dois-pontos, neste estilo ({style}):\n\n{text}"}]
    for attempt in range(4):
        req = urllib.request.Request(URL, json.dumps(body).encode(),
                                     {"x-goog-api-key": key(), "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                answer = json.load(r)
            break
        except urllib.error.HTTPError as e:
            detail = e.read().decode()[:400]
            passing = e.code in (429, 500, 503) or "retry your request" in detail  # some 400s are
            if "per day" in detail or not passing:
                raise Unavailable(f"Gemini TTS: HTTP {e.code} {detail}")
            if attempt == 3:
                raise SystemExit(f"Gemini TTS: HTTP {e.code} {detail}")
            time.sleep(5 * 2 ** attempt)
        except OSError as e:  # the connection fell
            if attempt == 3:
                raise SystemExit(f"Gemini TTS: {e}")
            time.sleep(5 * 2 ** attempt)
    audio = [c["data"] for s in answer["steps"] if s["type"] == "model_output"
             for c in s["content"] if c["type"] == "audio"]
    CACHE.mkdir(parents=True, exist_ok=True)
    sound = base64.b64decode(audio[-1])
    if not sound.startswith((b"RIFF", b"ID3", b"OggS")):  # the older models send bare samples: 24 kHz, 16 bits, mono
        with wave.open(str(dest), "wb") as w:
            w.setparams((1, 2, 24000, 0, "NONE", ""))
            w.writeframes(sound)
        return dest
    dest.write_bytes(sound)
    return dest


def words(text):
    text = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))
    return re.findall(r"\w+", text)


def decode(path):
    return np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                                        capture_output=True, check=True).stdout, np.float32)


def pause(pcm, start, end):
    """Middle (s) of the longest silence between start and end: the only safe place to cut."""
    a, n = int(max(0, start) * 16000), 160
    quiet = [np.abs(pcm[k:k + n]).max() < 0.01 for k in range(a, min(len(pcm), int(end * 16000)) - n, n)]
    best, run = (0, 0), 0
    for k, q in enumerate(quiet + [False]):
        if q:
            run += 1
            continue
        best, run = max(best, (run, k - run)), 0
    if best[0] < 8:
        raise SystemExit(f"no pause to cut between {start:.1f} s and {end:.1f} s: a word would be clipped")
    return (a + (best[1] + best[0] / 2) * n) / 16000


def cues(model, pcm, parts):
    """Start (s) of each part, and how much of the script was heard (0 to 1)."""
    # decoded by ffmpeg: faster-whisper's own reader breaks with recent versions of PyAV
    segments, _ = model.transcribe(pcm, language="pt", word_timestamps=True, beam_size=5,
                                   initial_prompt=" ".join(parts))
    heard = [(w, s.start) for seg in segments for s in seg.words for w in words(s.word)]
    said = [w for p in parts for w in words(p)]
    match = difflib.SequenceMatcher(None, said, [w for w, _ in heard], autojunk=False)
    at = {b.a + k: heard[b.b + k][1] for b in match.get_matching_blocks() for k in range(b.size)}
    starts, first = [], 0
    for p in parts:
        n = len(words(p))
        near = next((i for i in range(first, first + n) if i in at), None)
        if near is None:
            raise SystemExit(f"not heard in the audio: {p!r}")
        starts.append(at[near] - (near - first) * 0.28)  # first word not recognized: step back
        first += n
    return [max(0, s) for s in starts], match.ratio(), " ".join(w for w, _ in heard)


def record(model, scenes, voice, style, tts, seconds):
    """One recording of the script and its cuts: (file, cues of each scene, clips, speed)."""
    whole = speak("\n\n".join(" ".join(p) for p in scenes), voice, style, tts)
    try:
        return (whole, *cut(model, decode(whole), scenes, seconds))
    except SystemExit:
        whole.unlink()  # the next take must be a new recording
        raise


def cut(model, pcm, scenes, seconds):
    """Where each scene is in the recording. Stops if the recording can't be used."""
    starts, ratio, heard = cues(model, pcm, [p for s in scenes for p in s])
    print(f"match {ratio:.2f} | {heard}")
    if ratio < MIN_MATCH:
        raise SystemExit("the voice did not say the script; voice.json was not written")

    # cut in the pause before each scene, without the silence at both ends
    per = [[starts.pop(0) for _ in s] for s in scenes]
    cuts = [pause(pcm, s[0] - 1.0, s[0] + 0.6) if n else 0 for n, s in enumerate(per)] + [len(pcm) / 16000]
    loud = np.abs(pcm) > 0.006
    clips = []
    for n in range(len(scenes)):
        on = np.flatnonzero(loud[int(cuts[n] * 16000):int(cuts[n + 1] * 16000)]) / 16000
        clips.append((cuts[n] + max(0, on[0] - 0.05), min(cuts[n + 1], cuts[n] + on[-1] + 0.15)))
    total = sum(e - b for b, e in clips)
    # more than PAUSE s of silence for each scene sounds like a hole: the voice slows down a little to fill it
    speed = max(1, total / (seconds - 2)) if total > (least := seconds - PAUSE * len(scenes)) else max(MIN_SPEED, total / least)
    print(f"voice {total:.1f} s, speed x{speed:.2f}")
    if speed > MAX_SPEEDUP:
        raise SystemExit("too long: shorten the script")
    return per, clips, speed


def main():
    a = argparse.ArgumentParser()
    a.add_argument("slug")
    a.add_argument("--voice", default="Charon")
    a.add_argument("--sample", nargs="+", metavar="VOICE", help="only write one short sample per voice")
    a.add_argument("--model", default=MODEL, help="gemini-3.8-flash-lite-tts has its own daily limit")
    a = a.parse_args()
    script = json.loads((ROOT / f"src/times/{a.slug}.json").read_text())
    scenes = [[p.strip() for p in s["say"].split("|")] for s in script["scenes"]]
    style = script.get("style", STYLE)

    if a.sample:
        text = " ".join(" ".join(p) for p in scenes[:3])
        out = ROOT / "out" / "vozes"
        out.mkdir(parents=True, exist_ok=True)
        with ThreadPoolExecutor(3) as pool:
            for v, f in zip(a.sample, pool.map(lambda v: speak(text, v, style, a.model), a.sample)):
                (out / f"{a.slug}-{v}.wav").write_bytes(f.read_bytes())
                print(out / f"{a.slug}-{v}.wav")
        return

    from faster_whisper import WhisperModel
    model = WhisperModel("small", device="cpu", compute_type="int8")
    # each recording comes out different: a bad one (no pause to cut, words missing) is made again,
    # and when a model's day is over the next one speaks; the better model is the teams', so the news only take it after the others
    models = [m for m in dict.fromkeys([a.model, LITE, OTHERS[0], MODEL, OTHERS[1]]) for _ in range(2)]
    over = set()
    for n, tts in enumerate(models):
        if tts in over:
            continue
        try:
            whole, per, clips, speed = record(model, scenes, a.voice, style, tts, script["seconds"])
            break
        except SystemExit as e:
            if isinstance(e, Unavailable):
                over.add(tts)
            print(f"recording {n + 1} of {len(models)} ({tts}): {e}", flush=True)
    else:
        raise SystemExit("no recording could be used")
    out = []
    for n, (b, e) in enumerate(clips):
        rel = f"voice/times/{a.slug}/{n}.wav"
        dest = ROOT / "public" / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", whole, "-af",
                        f"atrim={b}:{e},asetpts=PTS-STARTPTS,atempo={speed}", dest], check=True)
        at = [max(0, float(s - b) / speed) for s in per[n]]
        print(n, f"{(e - b) / speed:.1f}s cues", [round(s, 1) for s in at])
        out.append({"src": rel, "frames": round((e - b) / speed * FPS), "cues": [round(s * FPS) for s in at]})
    (ROOT / f"src/times/{a.slug}.voice.json").write_text(json.dumps(out, indent=1))


main()
