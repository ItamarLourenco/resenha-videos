#!/usr/bin/env python3
"""Every championship a team plays in the season: games, results and, for the state one and the Copinha, headlines.

Usage: season.py corinthians [YYYY-MM-DD]   (prints the facts the script is written from)
The first-phase fixtures are in campeonatos.json, from the federations' tables. ESPN adds results,
the knockout games and changed times. It has no Copinha: results and knockout games of that one
come only from the headlines.
"""
import html
import json
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from zoneinfo import ZoneInfo

SAO_PAULO = ZoneInfo("America/Sao_Paulo")
CUPS = json.loads((Path(__file__).parent / "campeonatos.json").read_text())["cups"]
ESPN = "https://site.api.espn.com/apis/site/v2/sports/soccer"
NAMES = {"Primavera SP": "Primavera", "EC Noroeste": "Noroeste", "Red Bull Bragantino": "Bragantino",
         "Americano Campos": "Americano", "Vasco da Gama": "Vasco", "Sampaio Correa RJ": "Sampaio Corrêa-RJ",
         "CA Juventus": "Juventus", "Everton CD": "Everton (Chile)", "Athletico Paranaense": "Athletico-PR",
         "Atlético Mineiro": "Atlético-MG"}
MONTHS = "jan fev mar abr mai jun jul ago set out nov dez".split()


def get(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for wait in (5, 15, 0):
        try:
            with urllib.request.urlopen(request, timeout=30) as r:
                return r.read()
        except OSError:  # HTTP errors too: Google News refuses requests made in a row
            if not wait:
                raise
            time.sleep(wait)


def plain(text):
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c)).strip()


def espn_games(league, team, since):
    games = []
    for query in ("", "?fixture=true"):
        for e in json.loads(get(f"{ESPN}/{league}/teams/{team}/schedule{query}"))["events"]:
            c = e["competitions"][0]
            when = datetime.fromisoformat(e["date"].replace("Z", "+00:00")).astimezone(SAO_PAULO)
            if f"{when:%F}" < since:
                continue  # the previous season
            side = {x["homeAway"]: x for x in c["competitors"]}
            game = {k: NAMES.get(n, n) for k in ("home", "away") for n in [side[k]["team"]["displayName"]]}
            game["date"] = f"{when:%F}"
            game["valid"] = bool(c.get("timeValid"))
            if game["valid"]:
                game["time"] = f"{when.hour}h{when:%M}".removesuffix("00")
            if c["status"]["type"].get("completed"):
                game["score"] = [int(float(side[k]["score"]["value"])) for k in ("home", "away")]
                pens = [side[k]["score"].get("shootoutScore") for k in ("home", "away")]
                if None not in pens:
                    game["pens"] = [int(p) for p in pens]
            games.append(game)
    return games


def merge(base, live):
    """The federation's fixtures with ESPN's results. ESPN's date only counts when it also has the time."""
    games = [dict(g) for g in base]
    for e in live:
        near = [g for g in games if (g["home"], g["away"]) == (e["home"], e["away"])
                and abs((date.fromisoformat(g["date"]) - date.fromisoformat(e["date"])).days) <= 21]
        known = near[0] if near else None
        if known is None:
            known = {"home": e["home"], "away": e["away"], "date": e["date"]}
            games.append(known)
        if e["valid"] or "score" in e:
            known.pop("or_date", None)
            known.update({k: v for k, v in e.items() if k != "valid"})
    return sorted(games, key=lambda g: (g["date"], g.get("time", "")))


def headlines(team, search, since):
    """The last 24 hours of news naming both the team and the championship."""
    query = urllib.parse.quote_plus(f'"{team}" {search} when:1d')
    found, seen = [], set()
    for item in ET.fromstring(get(f"https://news.google.com/rss/search?q={query}&hl=pt-BR&gl=BR&ceid=BR:pt-419")).iter("item"):
        title = html.unescape(item.findtext("title", "")).strip()
        try:
            recent = parsedate_to_datetime(item.findtext("pubDate", "")).astimezone(timezone.utc) >= since
        except (TypeError, ValueError):
            continue
        # the women's championship has the same name, and is news of its own in the team's prompt
        if re.search(r"feminin|paulistao f\b|copinha sil", plain(title)):
            continue
        if recent and plain(team) in plain(title) and plain(search) in plain(title) and title not in seen:
            seen.add(title)
            found.append(title)
    return found[:15]


def short(day):
    d = date.fromisoformat(day)
    return f"{d.day} {MONTHS[d.month - 1]}"


def label(g):
    """ "9 jan", or "13 ou 14 jan" while the federation has not chosen the day."""
    if g.get("or_date"):
        a, b = short(g["date"]), short(g["or_date"])
        return f"{a.split()[0] if a.split()[1] == b.split()[1] else a} ou {b}"
    return short(g["date"])


def line(g):
    d, other = date.fromisoformat(g["date"]), g.get("or_date")
    day = f"{d:%d/%m}" + (f" ou {date.fromisoformat(other):%d/%m} (dia a confirmar)" if other else "")
    middle = f" {g['score'][0]} x {g['score'][1]} " if "score" in g else " x "
    pens = f" (pênaltis: {g['pens'][0]} x {g['pens'][1]})" if "pens" in g else ""
    time = "" if "score" in g else f", {g['time']}" if g.get("time") else ", horário a definir"
    return f"- {day}{time}: {g['home']}{middle}{g['away']}{pens}" + (f" · {g['round']}" if g.get("round") else "")


def season(slug, team, now=None):
    """The championships the team plays now: [{id, name, facts, next, clubs}]."""
    now = now or datetime.now(SAO_PAULO)
    today, out = f"{now:%F}", []
    for cup in CUPS:
        entry = cup["teams"].get(slug)
        if not entry or today > cup["to"]:
            continue
        games, news = entry["games"], []
        if cup.get("espn"):
            try:
                games = merge(games, espn_games(cup["espn"], entry["espn"], cup["from"]))
            except Exception as e:  # the committed table is enough
                print(f"{cup['name']}: no ESPN data ({e})", file=sys.stderr)
        try:  # the other championships' headlines are already in the team's prompt
            news = [] if not cup.get("agenda") else headlines(team, cup["search"], now.astimezone(timezone.utc) - timedelta(hours=24))
        except Exception as e:
            print(f"{cup['name']}: no headlines ({e})", file=sys.stderr)
        coming = [g for g in games if "score" not in g and (g.get("or_date") or g["date"]) >= today]
        done = [g for g in games if "score" in g]
        unknown = [g for g in games if "score" not in g and g not in coming]
        start = entry.get("start", cup.get("start"))
        if start and (coming or start["date"] < today):
            start = None
        facts = [f"{cup['name']}: {cup['about']} {entry.get('about', '')}".strip()]
        for title, group in (("Últimos resultados", done[-5:]), ("Já disputados, placar só se estiver nas manchetes", unknown), ("Próximos jogos", coming[:8])):
            if group:
                facts += [f"{title}:", *map(line, group)]
        if news:
            facts += ["Manchetes de hoje:", *(f"- {n}" for n in news)]
        if start:
            facts.append(f"Estreia: {start['when']} ({start['text']})")
        if coming or done or unknown or start:
            out.append({"id": cup["id"], "name": cup["name"], "facts": "\n".join(facts), "next": coming[:3], "done": done,
                        "agenda": bool(cup.get("agenda")), "start": start, "abroad": cup.get("espn", "").startswith("conmebol"),
                        "clubs": sorted({g[k] for g in games for k in ("home", "away")})})
    return out


if __name__ == "__main__":
    at = datetime.fromisoformat(sys.argv[2]).replace(hour=7, tzinfo=SAO_PAULO) if len(sys.argv) > 2 else None
    for c in season(sys.argv[1], sys.argv[1].capitalize(), at):
        print(c["facts"], "\nnext:", c["start"], [(label(g), g.get("time"), g["home"], g["away"]) for g in c["next"]], "\n")
