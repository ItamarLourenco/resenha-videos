#!/usr/bin/env python3
"""The two daily editions of the news videos, and what each one has already told, so that nothing is told twice.

Usage: editions.py add <name>     after the video is made: keeps what src/times/<name>.json told, in out/memory/<name>.json
       editions.py made <name>    succeeds if this edition was already made
       editions.py forget <name>  so that this edition is made again
       editions.py now            prints the edition
EDITION is "manha" (7:00) or "noite" (19:00); without it, the hour decides. On GitHub the folder is kept in the cache.
"""
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

VIDEO = Path(__file__).resolve().parents[1]
MEMORY = VIDEO / "out" / "memory"
START = VIDEO / "online" / "memory-start"
KEPT = 14  # editions: a week
NOW = datetime.now(ZoneInfo("America/Sao_Paulo"))
EDITION = os.environ.get("EDITION") or ("manha" if NOW.hour < 14 else "noite")
if EDITION not in ("manha", "noite"):
    raise SystemExit(f"EDITION: manha or noite, not {EDITION!r}")
MORNING = EDITION == "manha"
LABEL = "manhã" if MORNING else "noite"
THIS = f"{NOW:%F} {EDITION}"

REPEATED = """

Mais uma conferência, a mais importante: liste também cada notícia ou fato do roteiro que já está em JÁ CONTADO (nas 2 últimas edições, até o
mesmo assunto com outro detalhe), dizendo qual trocar. Abertura, despedida e cotações do dia não contam."""

SAME_FACT = """

Mais uma conferência: liste também cada fato do roteiro que já está em JÁ CONTADO, dizendo qual trocar. Só o mesmo acontecimento conta: a mesma
novela, a mesma personagem ou o desenrolar da mesma história podem voltar."""


def _read(name):
    """The cache's editions and those made outside GitHub, which are committed in memory-start."""
    both = {}
    for folder in (START, MEMORY):
        path = folder / f"{name}.json"
        both |= {e["edition"]: e for e in json.loads(path.read_text())} if path.exists() else {}
    return sorted(both.values(), key=lambda e: e["edition"])[-KEPT:]  # "manha" comes before "noite"


def told(name, subjects=True):
    """What the other editions told, for the prompts; empty when there is nothing. subjects: the last two editions' subjects can't come back either."""
    before = [e for e in _read(name) if e["edition"] != THIS]
    if not before:
        return ""
    lines = lambda editions: "\n".join(f"- {t}" for e in editions for t in e["told"]) or "- nada"
    if not subjects:
        return f"\n\nJÁ CONTADO EM OUTRAS EDIÇÕES (não é fonte de fatos; não conte de novo o mesmo acontecimento, e sim outro):\n{lines(before)}"
    return ("\n\nJÁ CONTADO EM OUTRAS EDIÇÕES (não é fonte de fatos; serve só para não repetir):\n"
            f"Nas 2 últimas edições (não volte nem ao mesmo assunto):\n{lines(before[-2:])}\n"
            f"Antes disso (não conte o mesmo fato; um acontecimento novo do mesmo assunto pode):\n{lines(before[:-2])}")


def add(name):
    script = json.loads((VIDEO / f"src/times/{name}.json").read_text())
    now = {"edition": THIS, "told": [f"{s.get('name', '')} {s.get('title', '')}: {s.get('subs', s['say']).replace(' | ', ' ')}".strip()
                                     for s in script["scenes"] if s["type"] not in ("intro", "end")]}
    MEMORY.mkdir(parents=True, exist_ok=True)
    (MEMORY / f"{name}.json").write_text(json.dumps([e for e in _read(name) if e["edition"] != THIS][1 - KEPT:] + [now], ensure_ascii=False, indent=1))
    print(f"{name}: {THIS} remembered")


if __name__ == "__main__":
    match sys.argv[1:]:
        case ["add", name]:
            add(name)
        case ["made", name]:
            sys.exit(all(e["edition"] != THIS for e in _read(name)))
        case ["forget", name]:
            (MEMORY / f"{name}.json").write_text(json.dumps([e for e in _read(name) if e["edition"] != THIS], ensure_ascii=False, indent=1))
        case ["now"]:
            print(EDITION)
        case _:
            raise SystemExit(__doc__)
