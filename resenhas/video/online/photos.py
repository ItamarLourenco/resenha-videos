"""Free photos from Wikimedia Commons for the world video, chosen by Claude from their descriptions.

Only public domain, CC0, CC BY and CC BY-SA, always with the author and the year on the screen. They are
archive photos: when none fits, the video shows the map instead.
"""
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

FREE = re.compile(r"^(public domain|cc0|pd|cc by(-sa)? \d)", re.I)
HEADERS = {"User-Agent": "news-video/1.0"}
CHOOSE = """Para cada item de um vídeo de notícias, escolha a foto de arquivo que melhor o ilustra.

{items}

Regras:
- A foto precisa ser do assunto, do lugar, da pessoa ou do objeto citado. Na dúvida, null: o vídeo mostra o mapa.
- Nunca escolha foto que possa enganar: outra pessoa, outro país, ou desastre e guerra de outro lugar.
- Nada de mapas, bandeiras, gráficos, logotipos, documentos, corpos ou feridos. Não repita foto.
- Entre as que servem, prefira a mais recente e a horizontal.
Responda só com um JSON: {{"photos": {{"0": 3, "1": null}}}}, com o número do item e o da foto."""


def get(url, tries=4):
    for n in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=25) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or n == tries - 1:
                raise
            time.sleep(min(int(e.headers.get("Retry-After") or 5 * 2 ** n), 40))


def clean(meta, key, size=160):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", str(meta.get(key, {}).get("value", "")))).strip()[:size]


def api(site, tries=4, **params):
    """Wikimedia's API. Too busy, it answers 200 with an error inside: that is not "no photo"."""
    url = f"https://{site}.org/w/api.php?" + urllib.parse.urlencode({"action": "query", "format": "json", **params})
    for n in range(tries):
        answer = json.loads(get(url))
        if "error" not in answer:
            return answer.get("query", {}).get("pages", {}).values()
        if n < tries - 1:
            time.sleep(4 * 2 ** n)
    raise RuntimeError(answer["error"].get("code"))


PRESS = re.compile(r"divulga[çc][ãa]o|tv globo|rede globo/|globo/|gshow|natelinha|purepeople|imdb|instagram|getty|reprodu[çc][ãa]o", re.I)


def free(pages, portrait=False):
    found = []
    for p in pages:
        if "imageinfo" not in p:
            continue
        i = p["imageinfo"][0]
        meta = i.get("extmetadata", {})
        license = clean(meta, "LicenseShortName", 40)
        if not FREE.match(license) or i["mime"] not in (("image/jpeg", "image/png") if portrait else ("image/jpeg",)) or i["width"] < (400 if portrait else 1000) or i["width"] < i["height"] * (0.5 if portrait else 0.9):
            continue
        year = re.search(r"\b(19|20)\d\d\b", clean(meta, "DateTimeOriginal"))
        if portrait:  # publicity photos end up there under a license nobody gave: "public domain" only from who took it
            source = " ".join(clean(meta, k, 300) for k in ("Credit", "Artist", "ImageDescription"))
            own = re.search(r"own work|obra do pr[óo]prio|trabalho pr[óo]prio", source, re.I)
            if not re.match("cc by", license, re.I) and not own or PRESS.search(source) or year and int(year[0]) < 2008:
                continue
        found.append({"title": p["title"][5:-4], "about": clean(meta, "ImageDescription"), "year": year[0] if year else "", "license": license,
                      "author": clean(meta, "Artist", 80) or "Wikimedia Commons", "url": i.get("thumburl") or i["url"]})
    return found


INFO = {"prop": "imageinfo", "iiprop": "url|extmetadata|size|mime", "iiurlwidth": 1280}


def search(query):
    return free(api("commons.wikimedia", generator="search", gsrsearch=f"{query} filetype:bitmap", gsrnamespace=6, gsrlimit=10, **INFO))


def words(x):
    """The searches asked for something, taken out of it: one, or several from the closest to the widest."""
    asked = x.pop("photo")
    return " | ".join(map(str, asked)) if isinstance(asked, list) else str(asked)


STARTED = []  # when the first of the several searches was made


def several(queries, find=search, each=7, enough=12):
    """The free photos of each search, the closest one first. It fails only when no search answered.
    The search is slow when busy: after 6 minutes, the first one that finds something is enough."""
    STARTED or STARTED.append(time.monotonic())
    found, failed = {}, None
    for q in queries.split(" | "):
        try:
            for p in find(q)[:each]:
                found.setdefault(p["url"], p)
        except Exception as e:
            failed = e
        if len(found) >= enough or found and time.monotonic() - STARTED[0] > 360:
            break
        time.sleep(1)
    if failed and not found:
        raise failed
    return list(found.values())


def person(name):
    """Photos of someone: the one on the Wikipedia page, those in the Commons category, then a search."""
    found = []
    for lang in ("pt", "en"):
        for p in api(f"{lang}.wikipedia", titles=name, redirects=1, prop="pageimages", piprop="name", pilicense="free"):
            if p.get("pageimage"):
                for x in free(api("commons.wikimedia", titles=f"File:{p['pageimage']}", **INFO), True):
                    found.append({**x, "about": f"(foto da página de {p['title']} na Wikipédia) {x['about']}"})
        time.sleep(.5)
    found += free(api("commons.wikimedia", generator="categorymembers", gcmtitle=f"Category:{name}", gcmtype="file", gcmlimit=25, **INFO), True)
    if not found:  # the famous have their photos by year
        years = [c["title"] for c in api("commons.wikimedia", generator="categorymembers", gcmtitle=f"Category:{name}", gcmtype="subcat", gcmlimit=50) if re.search(r"20\d\d|by year", c["title"])]
        for title in sorted(years, reverse=True)[:3]:
            found += free(api("commons.wikimedia", generator="categorymembers", gcmtitle=title, gcmtype="file", gcmlimit=10, **INFO), True)
    if not found:
        found = free(api("commons.wikimedia", generator="search", gsrsearch=f'"{name}" filetype:bitmap', gsrnamespace=6, gsrlimit=10, **INFO), True)
    return list({x["url"]: x for x in reversed(found)}.values())[::-1][:14]


def credit(p):
    author = re.split(r"[,(/]| from | via ", p["author"])[0].strip()[:30]
    free = re.match(r"cc by(-sa)?", p["license"], re.I)
    return f"Arquivo{', ' + p['year'] if p['year'] else ''}: {author}{'/' + free[0].upper() if free else ''}"


def add_photos(wanted, folder, ask, choose=CHOOSE, find=search, prefix="foto", done=None):
    """wanted: [(dict that gets "photo" and "credit", what it says, search words)]; prefix: of the files; done(dict, file, photo), instead of those two fields"""
    choices = []
    for _, _, query in wanted:
        try:
            choices.append(find(query))
        except Exception as e:  # no photo is better than no video
            print(f"photos: {query!r}: {e}", flush=True)
            choices.append(None)
        time.sleep(2)
    for wait in (20, 60):  # the search was busy or the connection fell: those again, later
        if None not in choices:
            break
        time.sleep(wait)
        for n, (_, _, query) in enumerate(wanted):
            if choices[n] is None:
                try:
                    choices[n] = find(query)
                except Exception as e:
                    print(f"photos: {query!r}, again: {e}", flush=True)
                time.sleep(2)
    choices = [c or [] for c in choices]
    items = "\n\n".join(f"ITEM {n}: {text}\n" + ("\n".join(f"  foto {k}: {p['title']} | {p['about']} | {p['year']}" for k, p in enumerate(c)) or "  (nenhuma foto)")
                        for n, ((_, text, _), c) in enumerate(zip(wanted, choices)))
    try:
        answer = ask(choose.format(items=items))
        picks = json.loads(answer[answer.index("{"):answer.rindex("}") + 1])["photos"]
    except Exception as e:
        print(f"photos: no choice: {e}", flush=True)
        picks = {}
    for old in folder.glob(f"{prefix}-*.jpg"):
        old.unlink()
    used = set()
    for n, (target, _, _) in enumerate(wanted):
        k = picks.get(str(n))
        if not isinstance(k, int) or not 0 <= k < len(choices[n]) or choices[n][k]["url"] in used:
            continue
        p = choices[n][k]
        try:
            (folder / f"{prefix}-{n}.jpg").write_bytes(get(p["url"]))
        except Exception as e:
            print(f"photos: {p['title']!r}: {e}", flush=True)
            continue
        used.add(p["url"])
        if done:
            done(target, f"{prefix}-{n}", p)
        else:
            target["photo"], target["credit"] = f"foto-{n}", credit(p)
        print(f"photo {n}: {p['title']} | {credit(p)}", flush=True)
        time.sleep(1)
