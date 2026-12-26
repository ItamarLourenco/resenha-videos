#!/usr/bin/env python3
"""The Instagram caption of a team's video, from its script. Usage: caption.py palmeiras"""
import json
import re
import sys
import unicodedata
from pathlib import Path

s = json.loads((Path(__file__).resolve().parents[1] / f"src/times/{sys.argv[1]}.json").read_text())
tag = re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFD", s["team"].lower()))
topics = [d["title"] for d in s["scenes"] if d.get("title")]
print(f"Resumo do {s['team']}, {s['date']}:\n")
print("\n".join(f"• {t}" for t in topics))
tags = " ".join(dict.fromkeys("#" + re.sub(r"[^a-z]", "", unicodedata.normalize("NFD", n.lower())) for d in s["scenes"] if d["type"] == "agenda"
                              for n in ([r["cup"] for r in d["rows"]] if "parts" in d else [d["cup"]]) if n != "Brasileirão"))
print(f"\nTodo dia tem resumo. Siga {s['profile']}\n\n#{tag} #futebol #brasileirao {tags + ' ' if tags else ''}#resenhafc")
