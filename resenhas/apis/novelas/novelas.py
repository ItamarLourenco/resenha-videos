"""Resenha Novelas: the daily recap of the telenovelas people follow, in Portuguese.

There is no official API: the lineup and the recaps come from the news.

  - the list of novelas is grade.json (edit by hand: the network, slot, kind, the next
    novela of the slot and the badge color);
  - the official chapter summaries the networks release (chapter number, date and what
    happens) come from TV Pop's feed (tvpop.com.br, WordPress search feed, full text);
  - the headlines of the last 48 h come from Google News (name + "novela"), Bing News,
    Gshow, Terra, Metrópoles and TV Pop;
  - what grade.json leaves blank (premiere, finale, time, days, author, characters) is
    looked up in the news by DeepSeek and kept in cache/grade.json (never made up: a date
    only when the text says it).

DeepSeek writes each novela's recap in the tone of someone who talks about the novela
with friends, keeping apart what ALREADY aired (the day's recap) from what WILL air (the
"Próximos capítulos", behind a spoiler warning), and a resumão of the day for all of them.
Everything goes into one package, cache/novelas.json, that the site and the app download.

  python3 novelas.py gerar                       -> lineup, chapters and every recap
  python3 novelas.py gerar quem-ama-cuida reis   -> only those recaps (and the resumão)
  python3 novelas.py grade                       -> refresh cache/grade.json (dates, characters) now
  python3 novelas.py capitulos                   -> lineup and chapters only, no DeepSeek
  ./publicar.sh                                  -> uploads cache/novelas.json to the bucket
  RESENHA_IA=manual python3 novelas.py gerar     -> no DeepSeek: fetches everything, writes each prompt
                                                    to cache/manual/<id>.prompt.txt and waits for the
                                                    <id>.resposta.txt next to it (same format as the API's)
  RESENHA_IA=manual python3 novelas.py manual    -> builds the package from the answers, no fetching
                                                    (run it again after answering the resumão prompt,
                                                    "today", which only appears once the recaps exist)

Times are in Brasília time (BRT). Run it in the morning (the recap of last night's
chapters) and after the 21h novela (tonight's): rodar.sh does both steps.

The key is DEEPSEEK_API_KEY (environment, ~/.env or ~/.config/impulso-web/deepseek.env).
"""
from __future__ import annotations

import gzip
import html
import json
import os
import re
import sys
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

HERE = Path(__file__).parent
CACHE = HERE / 'cache'
CACHE.mkdir(exist_ok=True)
LINEUP = HERE / 'grade.json'
PACKAGE = CACHE / 'novelas.json'
FOUND = CACHE / 'grade.json'
DEEPSEEK = 'https://api.deepseek.com/chat/completions'
MODEL = 'deepseek-flash'
BRT = timezone(timedelta(hours=-3))
NEWS_HOURS = 48
# what DeepSeek found in the news is looked up again after this many days
FOUND_DAYS = 3
TVPOP = 'https://www.tvpop.com.br/feed/?s='
MONTHS = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro',
          'outubro', 'novembro', 'dezembro']
WEEKDAYS = ['segunda-feira', 'terça-feira', 'quarta-feira', 'quinta-feira', 'sexta-feira', 'sábado', 'domingo']
# a day's header in the official summaries: "Quarta-feira, 28 de outubro Capítulo 139"
DAY_HEADER = re.compile(r'(Segunda-feira|Terça-feira|Quarta-feira|Quinta-feira|Sexta-feira|Sábado|Domingo),?\s+'
                        r'(\d{1,2})º?\s+de\s+(' + '|'.join(MONTHS) + r')\s*(?:de\s+\d{4})?\s*[–—-]?\s*'
                        r'(?:Capítulo\s+(\d+))?', re.I)
# headlines that only point to the summaries (no news in them): left out of the recap and the list
SUMMARY_LINK = re.compile(r'\bresumo|pr[oó]ximos? cap[ií]tulos?|o que vai acontecer|cap[ií]tulos? da semana|'
                          r'resumão|cap[ií]tulo de hoje|guia do cap[ií]tulo', re.I)
# when a slot's chapter has surely ended (for the "already aired" cut), if grade.json has no time
SLOT_END = {'Novela das 18h': (19, 20), 'Novela das 19h': (20, 40), 'Novela das 21h': (22, 40),
            'Vale a Pena Ver de Novo': (18, 20), 'Edição Especial': (15, 50)}
DAYS = {'seg-sab': range(0, 6), 'seg-sex': range(0, 5), 'seg-dom': range(0, 7)}
# RESENHA_IA=manual: no API call. Each prompt goes to cache/manual/<id>.prompt.txt (grade-<slug>,
# <slug> for the recaps, today for the resumão) and its answer is read from <id>.resposta.txt,
# written by hand (or by an agent) in the format the prompt asks. `gerar` also keeps what it fetched
# in cache/manual/state.json, so `manual` builds the same prompts again (same moment, same news)
# and the package from the answers without fetching anything.
MANUAL = CACHE / 'manual'
STATE = MANUAL / 'state.json'
IA_MANUAL = os.environ.get('RESENHA_IA') == 'manual'
# the moment of the `gerar` run being replayed by `manual` (None: the clock)
_FROZEN: datetime | None = None


# ---------- basics ----------

def _key() -> str:
    if os.environ.get('DEEPSEEK_API_KEY'):
        return os.environ['DEEPSEEK_API_KEY']
    for env in (Path.home() / '.env', Path.home() / '.config/impulso-web/deepseek.env'):
        for line in env.read_text().splitlines() if env.exists() else []:
            if line.startswith('DEEPSEEK_API_KEY='):
                return line.split('=', 1)[1].strip().strip('"\'')
    raise RuntimeError('DEEPSEEK_API_KEY is missing')


def _download(url: str, timeout: int = 30) -> bytes:
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept-Encoding': 'gzip'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
        return gzip.decompress(data) if r.headers.get('Content-Encoding') == 'gzip' else data


def _plain(s: str) -> str:
    """Lowercase without accents: 'Colisão' and 'colisao' match."""
    s = unicodedata.normalize('NFD', s.lower())
    return ''.join(c for c in s if unicodedata.category(c) != 'Mn')


def _text(fragment: str) -> str:
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', fragment or ''))).strip()


def now() -> datetime:
    return _FROZEN or datetime.now(BRT)


class NoAnswer(Exception):
    """Manual mode with no answer yet: the old text stays."""


def _manual(ident: str, prompt: str) -> str:
    """Manual mode: writes the prompt and returns the answer for exactly that prompt, if there is one.
    A new prompt (other news, another day) moves the old answer aside, so it is never used again."""
    MANUAL.mkdir(exist_ok=True)
    asked, answer = MANUAL / f'{ident}.prompt.txt', MANUAL / f'{ident}.resposta.txt'
    if asked.exists() and asked.read_text() == prompt and answer.exists() and answer.read_text().strip():
        return answer.read_text()
    if answer.exists() and not (asked.exists() and asked.read_text() == prompt):
        answer.replace(MANUAL / f'{ident}.resposta.anterior.txt')
    asked.write_text(prompt)
    raise NoAnswer(f'no answer, prompt in {asked}')


def _ask(prompt: str, ident: str, timeout: int = 300) -> str:
    if IA_MANUAL:
        return _manual(ident, prompt)
    body = json.dumps({'model': MODEL, 'reasoning_effort': 'low',
                       'messages': [{'role': 'user', 'content': prompt}]}).encode()
    req = urllib.request.Request(DEEPSEEK, data=body, headers={
        'Authorization': f'Bearer {_key()}', 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)['choices'][0]['message']['content']


def _json_of(text: str):
    """The JSON in a DeepSeek answer (it sometimes wraps it in ```json)."""
    m = re.search(r'\{.*\}', text, re.S)
    return json.loads(m.group(0)) if m else None


# ---------- feeds ----------

def _items(url: str, fixed_source: str | None = None) -> list[dict]:
    """RSS items: title, source, link, date, the description and the full text (content:encoded)."""
    try:
        root = ET.fromstring(_download(url))
    except Exception:
        return []
    out = []
    for it in root.iter('item'):
        title = html.unescape(it.findtext('title', '')).strip()
        source = fixed_source or it.findtext('{http://www.bing.com:80/news/search}Source', '').strip() \
            or it.findtext('source', '').strip()
        if source and title.endswith(f' - {source}'):
            title = title[: -len(source) - 3]
        link = it.findtext('link', '').strip()
        # Bing sends its own counter link; the story is in the url parameter
        if 'bing.com/news/apiclick' in link:
            link = urllib.parse.parse_qs(urllib.parse.urlparse(link).query).get('url', [link])[0]
        try:
            when = parsedate_to_datetime(it.findtext('pubDate', ''))
        except Exception:
            continue
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        out.append({'title': title, 'source': source, 'link': link, 'date': when,
                    'description': _text(it.findtext('description', '')),
                    'content': it.findtext('{http://purl.org/rss/1.0/modules/content/}encoded', '') or '',
                    'categories': [c.text or '' for c in it.findall('category')]})
    return out


def _google(query: str) -> list[dict]:
    q = urllib.parse.quote_plus(query)
    return _items(f'https://news.google.com/rss/search?q={q}&hl=pt-BR&gl=BR&ceid=BR:pt-419')


def _bing(query: str) -> list[dict]:
    q = urllib.parse.quote_plus(query)
    return _items(f'https://www.bing.com/news/search?q={q}&format=rss&mkt=pt-BR&setlang=pt-BR&cc=BR')


def general_feeds() -> list[dict]:
    """TV and entertainment feeds in Portuguese (each novela takes its own headlines from here)."""
    feeds = [('https://www.tvpop.com.br/feed/', 'TV Pop'), ('https://gshow.globo.com/rss/gshow/', 'Gshow'),
             ('https://www.terra.com.br/diversao/rss.xml', 'Terra'), ('https://www.metropoles.com/feed', 'Metrópoles')]
    with ThreadPoolExecutor(4) as ex:
        return [n for lst in ex.map(lambda f: _items(*f), feeds) for n in lst]


# ---------- official chapter summaries (TV Pop) ----------

def _nearest_year(day: int, month: int, today: date) -> date | None:
    """The summaries say "28 de outubro": the year closest to today."""
    best = None
    for year in (today.year - 1, today.year, today.year + 1):
        try:
            d = date(year, month, day)
        except ValueError:
            continue
        if best is None or abs((d - today).days) < abs((best - today).days):
            best = d
    return best


def _chapters_of(text: str, today: date) -> list[dict]:
    """Splits an official summary post into its days: date, chapter number and text."""
    end = min([i for i in (text.find('Os demais resumos'), text.find('Qual a história'), text.find('The post '),
                           text.find('Os resumos dos capítulos')) if i >= 0] or [len(text)])
    body = text[:end]
    heads = list(DAY_HEADER.finditer(body))
    out = []
    for i, h in enumerate(heads):
        stop = heads[i + 1].start() if i + 1 < len(heads) else len(body)
        what = body[h.end():stop].strip(' .–—-')
        d = _nearest_year(int(h.group(2)), MONTHS.index(h.group(3).lower()) + 1, today)
        if d and len(what) > 40:
            out.append({'date': d.isoformat(), 'number': int(h.group(4)) if h.group(4) else None, 'text': what[:2500]})
    return out


def official(n: dict, today: date) -> dict:
    """The novela's official summaries (one per chapter date), the "vai ao ar" line and the synopsis."""
    name = n.get('tvpop', n['name'])
    items = _items(TVPOP + urllib.parse.quote_plus(f'Resumo de {name}'), 'TV Pop')
    chapters, airs, synopsis = {}, None, None
    for it in sorted(items, key=lambda x: x['date']):
        if _plain(name) not in _plain(it['title']) or 'resumo' not in _plain(it['title']):
            continue
        text = _text(it['content'])
        for c in _chapters_of(text, today):
            chapters[c['date']] = c  # the newest post wins
        m = re.search(r'[^.]*\bvai ao ar\b[^.]*\.', text)
        if m:
            airs = m.group(0).strip()
        i = text.find('Qual a história')
        if i >= 0:
            synopsis = text[i:i + 3000]
    return {'chapters': [chapters[k] for k in sorted(chapters)], 'airs': airs, 'synopsis': synopsis}


# ---------- what the lineup leaves blank, from the news (cache/grade.json) ----------

PROMPT_LINEUP = """Você organiza a grade de novelas do Resenha Novelas. Hoje é {hoje}.

Abaixo estão textos e manchetes sobre a novela "{nome}" ({emissora}, {faixa}). Extraia SÓ o que
estiver escrito neles. Não deduza, não complete com o que você sabe e não invente data, horário,
autor nem personagem. Datas no formato AAAA-MM-DD, só quando o dia e o mês estiverem escritos
(o ano você pode tirar do contexto da notícia). Se não estiver escrito, use null.

Responda só com um JSON assim:
{{"estreia": "AAAA-MM-DD ou null (o primeiro capítulo DESTA exibição)",
  "ultimo_capitulo": "AAAA-MM-DD ou null (o último capítulo previsto ou confirmado desta exibição)",
  "ultimo_confirmado": true ou false (a emissora já confirmou a data do último capítulo),
  "horario": "como 18h25 ou null", "dias": "seg-sab, seg-sex, streaming ou null",
  "quando_vai_ao_ar": "a frase de quando vai ao ar, como está no texto, ou null",
  "autor": "autor(es) ou null",
  "sinopse": "2 frases curtas, com palavras próprias, sobre a história (sem spoiler do final) ou null",
  "personagens": [{{"nome": "...", "ator": "... ou null", "papel": "quem é, em poucas palavras"}}]
}}
No máximo 8 personagens, os principais, só os que aparecem nos textos.

Textos:
{textos}

Manchetes:
{manchetes}"""


def _article(url: str, name: str) -> str:
    """The paragraphs of a story that talk about the novela's dates (for the lineup only)."""
    try:
        page = _download(url, timeout=15).decode('utf-8', 'ignore')
    except Exception:
        return ''
    keep = []
    for p in re.findall(r'<p[^>]*>(.*?)</p>', page, re.S):
        t = _text(p)
        if _plain(name) in _plain(t) and re.search(r'estre|últim|ultim|termin|acaba|substitu|vai ao ar|horário', t, re.I):
            keep.append(t)
    return ' '.join(keep)[:1500]


def lineup_inputs(n: dict, off: dict) -> dict:
    """The texts and headlines about the novela's dates, time, author and characters."""
    name = n['name']
    query = f'"{name}" novela (estreia OR "último capítulo" OR termina OR acaba OR substituta)'
    news = _google(query) + _bing(f'"{name}" novela estreia último capítulo')
    news = [x for x in news if _plain(name) in _plain(x['title'] + ' ' + x['description'])]
    news.sort(key=lambda x: x['date'], reverse=True)
    texts = [off['airs'] or '', off['synopsis'] or '']
    for x in [x for x in news if x['link'].startswith('https://') and 'news.google' not in x['link']][:3]:
        texts.append(_article(x['link'], name))
    headlines = '\n'.join(f"- {x['title']} ({x['source']}, {x['date'].astimezone(BRT):%d/%m/%Y})"
                          + (f": {x['description'][:300]}" if x['description'] else '') for x in news[:40])
    return {'textos': '\n\n'.join(t for t in texts if t) or '(nenhum)', 'manchetes': headlines or '(nenhuma)'}


def find_lineup(n: dict, today: date, off: dict, inputs: dict) -> dict:
    """Asks DeepSeek for the dates, time, author and characters the news state."""
    prompt = PROMPT_LINEUP.format(hoje=today.strftime('%d/%m/%Y'), nome=n['name'], emissora=n['network'],
                                  faixa=n['slot'], **inputs)
    got = _json_of(_ask(prompt, f"grade-{n['slug']}"))
    if not isinstance(got, dict):  # an empty or broken answer must not replace the old lookup
        raise ValueError('answer without the JSON')
    iso = lambda v: v if isinstance(v, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', v) else None
    return {'premiere': iso(got.get('estreia')), 'finale': iso(got.get('ultimo_capitulo')),
            'finale_confirmed': bool(got.get('ultimo_confirmado')) and bool(iso(got.get('ultimo_capitulo'))),
            'time': got.get('horario') if isinstance(got.get('horario'), str) else None,
            'days': got.get('dias') if got.get('dias') in ('seg-sab', 'seg-sex', 'seg-dom', 'streaming') else None,
            'airs': got.get('quando_vai_ao_ar') or off['airs'], 'author': got.get('autor'),
            'synopsis': got.get('sinopse'),
            'characters': [{'name': p['nome'], 'actor': p.get('ator'), 'role': p.get('papel')}
                           for p in got.get('personagens') or [] if isinstance(p, dict) and p.get('nome')][:8],
            'found_at': now().isoformat(timespec='minutes')}


# ---------- the day ----------

def _start(n: dict) -> tuple[int, int] | None:
    m = re.match(r'(\d{1,2})h(\d{2})?', n.get('time') or '')
    return (int(m.group(1)), int(m.group(2) or 0)) if m else None


def _aired(n: dict, d: date, moment: datetime) -> bool:
    """Whether the chapter of day d has already been shown (in BRT)."""
    today = moment.date()
    if d < today:
        return True
    if d > today:
        return False
    start = _start(n)
    end = (start[0] + 1, start[1]) if start else SLOT_END.get(n['slot'], (22, 40))
    return (moment.hour, moment.minute) >= end


def _airs_on(n: dict, d: date) -> bool:
    return d.weekday() in DAYS.get(n.get('days') or 'seg-sex', range(0, 5))


def _next_airing(n: dict, frm: date) -> date | None:
    for i in range(0, 8):
        d = frm + timedelta(days=i)
        if _airs_on(n, d):
            return d
    return None


def day_of(n: dict, off: dict, moment: datetime) -> dict:
    """Today's chapter, the last one shown and the ones still to come (the spoilers)."""
    today = moment.date()
    shown = [c for c in off['chapters'] if _aired(n, date.fromisoformat(c['date']), moment)]
    coming = [c for c in off['chapters'] if not _aired(n, date.fromisoformat(c['date']), moment)]
    tv = n.get('days') != 'streaming' and n['status'] == 'on_air'
    today_ch = next((c for c in off['chapters'] if c['date'] == today.isoformat()), None)
    out = {'last_chapter': {k: shown[-1][k] for k in ('date', 'number')} if shown else None,
           'chapter_today': None, 'next_chapter': None}
    # the summaries go past today but skip it (a football night, a debate): no chapter today
    skipped = today_ch is None and any(c['date'] > today.isoformat() for c in off['chapters'])
    if tv and _airs_on(n, today) and not skipped and not (n.get('finale') and n['finale'] < today.isoformat()):
        out['chapter_today'] = {'date': today.isoformat(), 'number': today_ch['number'] if today_ch else None,
                                'time': n.get('time'), 'aired': _aired(n, today, moment)}
    if tv:
        nxt = coming[0] if coming else None
        d = date.fromisoformat(nxt['date']) if nxt else _next_airing(n, today + timedelta(days=1 if out['chapter_today'] and out['chapter_today']['aired'] else 0))
        if d and not (n.get('finale') and d.isoformat() > n['finale']):
            out['next_chapter'] = {'date': d.isoformat(), 'number': nxt['number'] if nxt else None, 'time': n.get('time')}
    return out, shown, coming


# ---------- headlines and the recap ----------

def _matches(n: dict, title: str) -> bool:
    return re.search(r'\b' + re.escape(_plain(n['name'])) + r'\b', _plain(title)) is not None


def headlines(n: dict, general: list[dict]) -> list[dict]:
    """The novela's headlines of the last 48 h (Google News, Bing and the TV feeds)."""
    queries = n.get('search') or [f'"{n["name"]}" novela']
    found = []
    for q in queries:
        found += _google(f'{q} when:2d') + _bing(q)
    # a name that is also a common word (Reis, Deha, Colisão) only counts from its own searches
    if not n.get('search'):
        found += general
    limit = now() - timedelta(hours=NEWS_HOURS)
    seen, out = set(), []
    for x in sorted(found, key=lambda x: x['date'], reverse=True):
        key = ' '.join(re.sub(r'[^\w ]', '', _plain(x['title'])).split()[:8])
        if x['date'] < limit or key in seen or not x['title'] or not _matches(n, x['title']):
            continue
        seen.add(key)
        out.append(x)
    return out


PROMPT = """Você escreve o Resenha Novelas, o resumo do dia das novelas, para quem acompanha "{nome}"
({emissora}, {faixa}). Hoje é {hoje} (horário de Brasília).

Abaixo estão: o resumo oficial dos capítulos JÁ EXIBIDOS (o que já passou na TV), o resumo
oficial dos capítulos que AINDA NÃO FORAM EXIBIDOS (spoiler) e as manchetes das últimas 48
horas, numeradas.

Escreva, nesta ordem:
1. Uma linha começando com "> ": o resumão, de 2 a 3 frases (até 60 palavras, tudo na mesma
   linha), do que aconteceu no último capítulo exibido e do clima da novela.
2. De 3 a 6 tópicos curtos (1 ou 2 frases cada), cada um numa linha começando com "- ": o que
   rolou nos últimos capítulos exibidos e as notícias de bastidor (elenco, audiência, gravações,
   autor, mudanças na exibição).
3. Uma linha só com "## PRÓXIMOS" e, embaixo, um tópico por capítulo ainda não exibido, cada um
   numa linha começando com "- dd/mm: " e 1 ou 2 frases do que vai acontecer. Junte aqui também
   o que as manchetes anunciam para os próximos capítulos.
4. Uma linha "SPOILERS: " com os números das manchetes que contam o que AINDA VAI acontecer na
   novela (cenas futuras, revelações, final); "SPOILERS: nenhuma" se não houver.

Regras:
- As partes 1 e 2 NUNCA podem contar nada que ainda não foi exibido: o que vai passar vai só na parte 3.
- Use só o que está nos resumos e nas manchetes; não invente cena, personagem, ator, data nem número.
- Escreva com palavras próprias, sem copiar frases.
- Tom de quem comenta a novela com as amigas: leve, animado, sem exagero nem palavrão.
- Se não houver nenhum capítulo exibido nem manchete sobre a novela, responda só SEM_NOTICIA.

Capítulos já exibidos:
{exibidos}

Capítulos ainda não exibidos (spoiler):
{futuros}

Manchetes:
{manchetes}"""

PROMPT_DAY = """Você escreve o Resenha Novelas. Hoje é {hoje} (horário de Brasília).
Abaixo está o resumo do dia de cada novela que acompanhamos (só o que já foi exibido).

Escreva o resumão do dia de todas elas:
1. Uma linha começando com "> ": 2 a 3 frases (até 60 palavras, tudo na mesma linha) com o
   que mais deu o que falar hoje nas novelas.
2. Um tópico por novela, na ordem abaixo, cada um numa linha começando com "- " e com o nome
   da novela no começo, de 1 ou 2 frases.

Regras: use só o que está abaixo, sem inventar nada e sem contar o que ainda vai acontecer;
palavras próprias; tom de quem comenta novela com as amigas, sem exagero nem palavrão.

{resumos}"""


def _chapter_lines(chapters: list[dict]) -> str:
    return '\n'.join(f"- {date.fromisoformat(c['date']):%d/%m}"
                     + (f" (capítulo {c['number']})" if c['number'] else '') + f": {c['text'][:1200]}"
                     for c in chapters) or '(nenhum)'


def recap(n: dict, shown: list[dict], coming: list[dict], news: list[dict]) -> dict:
    # the summary links only point to the official texts, which are already here
    real = [x for x in news if not SUMMARY_LINK.search(x['title'])]
    text = None
    # a recap needs an aired chapter or at least two headlines (as the other editions)
    if shown or len(real) >= 2:
        text = _ask(PROMPT.format(nome=n['name'], emissora=n['network'], faixa=n['slot'],
                                  hoje=now().strftime('%d/%m/%Y'), exibidos=_chapter_lines(shown[-2:]),
                                  futuros=_chapter_lines(coming[:6]),
                                  manchetes='\n'.join(f"{i + 1}. {x['title']} ({x['source']})"
                                                      for i, x in enumerate(real[:60])) or '(nenhuma)'), n['slug'])
    summary, bullets, spoilers, spoiler_ids = None, [], [], set()
    if text and 'SEM_NOTICIA' not in text:
        part = 1
        for line in text.splitlines():
            line = line.strip()
            if line.upper().startswith('## PR'):
                part = 3
            elif line.upper().startswith('SPOILERS:'):
                spoiler_ids = {int(i) - 1 for i in re.findall(r'\d+', line)}
            elif line.startswith('>') and part == 1:
                summary = line.lstrip('>').strip()
            elif line.startswith('- ') and part == 1:
                bullets.append(line[2:].strip())
            elif line.startswith('- ') and part == 3:
                m = re.match(r'(\d{1,2})/(\d{1,2}):\s*(.*)', line[2:].strip())
                when = _nearest_year(int(m.group(1)), int(m.group(2)), now().date()) if m else None
                spoilers.append({'date': when.isoformat() if when else None,
                                 'number': next((c['number'] for c in coming if when and c['date'] == when.isoformat()), None),
                                 'text': (m.group(3) if m else line[2:]).strip()})
        if not summary:  # an empty or broken answer must not replace the old recap
            raise ValueError('answer without the "> " summary')
    keep = lambda x: {'title': x['title'], 'source': x['source'], 'link': x['link'],
                      'date': x['date'].astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%MZ')}
    links = [(i, x) for i, x in enumerate(real) if x['link'].startswith('https://')]
    return {'built_at': now().isoformat(timespec='minutes'), 'news': len(real), 'chapters': len(shown),
            'summary': _tidy(summary),
            'bullets': [_tidy(b) for b in bullets],
            'spoilers': [{**x, 'text': _tidy(x['text'])} for x in spoilers],
            # spoiler headlines go behind the warning too
            'headlines': [keep(x) for i, x in links if i not in spoiler_ids][:10],
            'spoiler_headlines': [keep(x) for i, x in links if i in spoiler_ids][:8]}


_REFS = re.compile(r'\s*\((?:caps?\.?|capítulos?|manchetes?)\s*[\d\s,e]+\)', re.I)


def _tidy(text: str | None) -> str | None:
    """Drops the model's references to its sources: "(cap 61)", "(manchetes 1 e 11)"."""
    return _REFS.sub('', text).strip() if text else text


_NOTHING = re.compile(r'ainda não (há|houve|tem) capítulo', re.I)


def day_recap(novelas: list[dict], recaps: dict) -> dict:
    parts = [f"{n['name']} ({n['network']}, {n['slot']}): {recaps[n['slug']]['summary']} "
             + ' '.join(recaps[n['slug']]['bullets'][:3])
             for n in novelas if recaps.get(n['slug'], {}).get('summary')
             and not _NOTHING.search(recaps[n['slug']]['summary'])
             # a streaming novela without news of its own stays out of the day's resumão
             and (recaps[n['slug']].get('chapters') or recaps[n['slug']].get('news', 0) >= 3)]
    if not parts:
        return {'built_at': now().isoformat(timespec='minutes'), 'summary': None, 'bullets': []}
    text = _ask(PROMPT_DAY.format(hoje=now().strftime('%d/%m/%Y'), resumos='\n\n'.join(parts)), 'today')
    summary, bullets = None, []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith('>'):
            summary = line.lstrip('>').strip()
        elif line.startswith('- ') and not _NOTHING.search(line):
            # "Colisão: ainda não há capítulo exibido..." says nothing: stays out
            bullets.append(_tidy(line[2:].strip()))
    if not summary or not bullets:
        raise ValueError('answer without the "> " summary or the bullets')
    return {'built_at': now().isoformat(timespec='minutes'), 'summary': _tidy(summary), 'bullets': bullets}


# ---------- novelas in the news that are not in grade.json ----------

TITLE_OF_SUMMARY = re.compile(r'^Resumo (?:da novela |de |do |da )?["“\'‘]?([A-ZÁÉÍÓÚÂÊÔÃÕÇ][^:("”\'’|–-]{2,40}?)["”\'’]?\s*(?::|-|–|\(|$)')


def discover(general: list[dict], known: list[dict]) -> list[str]:
    names = {_plain(n['name']) for n in known}
    found = {}
    for x in general + _google('"Resumo de" novela capítulo when:3d'):
        m = TITLE_OF_SUMMARY.match(x['title'])
        if not m:
            continue
        name = m.group(1).strip()
        known = any(_plain(name).startswith(k) for k in names)
        if not known and not re.search(r'\d|novela|cap[ií]tulo|semana|dia|hoje', name, re.I):
            found[_plain(name)] = name
    return sorted(found.values())


# ---------- the package ----------

def _save(path: Path, data):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')))
    tmp.replace(path)  # one swap: the site never reads half a file


def lineup() -> list[dict]:
    return json.loads(LINEUP.read_text())['telenovelas']


def merge(n: dict, found: dict, off: dict) -> dict:
    """grade.json wins; what it leaves blank comes from the news."""
    f = dict(found.get(n['slug'], {}))
    # a finale from the news that the official summaries already went past was misread
    last = max((c['date'] for c in off['chapters']), default='')
    if f.get('finale') and f['finale'] < last:
        f['finale'] = None
        f['finale_confirmed'] = False
    out = dict(n)
    for k in ('premiere', 'finale', 'time', 'days'):
        if not out.get(k) and f.get(k):
            out[k] = f[k]
    out['finale_confirmed'] = bool(n.get('finale')) or f.get('finale_confirmed', False)
    for k in ('airs', 'author', 'synopsis', 'characters'):
        out.setdefault(k, f.get(k))
    if out['status'] == 'on_air' and out.get('finale') and out['finale'] < now().date().isoformat():
        out['status'] = 'ended'
    out.pop('search', None)
    out.pop('tvpop', None)
    out.pop('image', None)
    out.pop('image_fit', None)
    return out


def dates(novelas: list[dict], today: date) -> list[dict]:
    """"Próxima data": today's/tomorrow's chapter, the next premiere of each slot and the finales."""
    out = []
    by_slug = {n['slug']: n for n in novelas}
    for n in novelas:
        nxt = n.get('chapter_today') if n.get('chapter_today') and not n['chapter_today']['aired'] else n.get('next_chapter')
        if n['status'] == 'on_air' and nxt:
            out.append({'date': nxt['date'], 'kind': 'chapter', 'slug': n['slug'], 'number': nxt.get('number'),
                        'time': n.get('time')})
        if n['status'] == 'on_air' and n.get('finale') and n['finale'] >= today.isoformat():
            out.append({'date': n['finale'], 'kind': 'finale', 'slug': n['slug'], 'confirmed': n['finale_confirmed']})
        if n['status'] == 'upcoming':
            prev = next((p for p in novelas if p.get('next') == n['slug']), None)
            out.append({'date': n.get('premiere'), 'kind': 'premiere', 'slug': n['slug'],
                        'replaces': prev['slug'] if prev else None})
    out.sort(key=lambda x: (x['date'] or '9999', {'finale': 0, 'premiere': 1, 'chapter': 2}[x['kind']]))
    return [x for x in out if x['slug'] in by_slug]


def _news_out(news: list[dict]) -> list[dict]:
    return [{**x, 'date': x['date'].isoformat()} for x in news]


def _news_in(news: list[dict]) -> list[dict]:
    return [{**x, 'date': datetime.fromisoformat(x['date'])} for x in news]


def main():
    global _FROZEN
    args = sys.argv[1:]
    action, names = (args[:1] or ['gerar'])[0], set(args[1:])
    if action not in ('gerar', 'grade', 'capitulos', 'manual'):
        sys.exit(__doc__)
    # manual: the last `gerar` run again, from what it fetched (cache/manual/state.json) and the answers
    replay = json.loads(STATE.read_text()) if action == 'manual' and STATE.exists() else None
    if action == 'manual':
        if not IA_MANUAL or not replay:
            sys.exit('manual: needs RESENHA_IA=manual and a `RESENHA_IA=manual python3 novelas.py gerar` first')
        _FROZEN = datetime.fromisoformat(replay['moment'])
        action, names = replay['action'], set(replay['names'])
    record = {'action': action, 'names': sorted(names), 'lineup': {}, 'headlines': {}} if IA_MANUAL and not replay else None
    moment = now()
    today = moment.date()
    base = lineup()
    old = json.loads(PACKAGE.read_text()) if PACKAGE.exists() else {}
    found = json.loads(FOUND.read_text()) if FOUND.exists() else {}

    if replay:
        offs = replay['offs']
    else:
        with ThreadPoolExecutor(4) as ex:
            offs = dict(zip([n['slug'] for n in base],
                            ex.map(lambda n: official(n, today) if n.get('days') != 'streaming' and n['kind'] != 'streaming'
                                   else {'chapters': [], 'airs': None, 'synopsis': None}, base)))
    print(f"[novelas] {len(base)} in grade.json; official summaries: "
          + ', '.join(f"{s} {len(o['chapters'])}" for s, o in offs.items() if o['chapters']))

    # the lineup's blanks, from the news: on "grade", or when a novela's lookup is old
    stale = lambda s: action == 'grade' or s not in found or \
        moment - datetime.fromisoformat(found[s]['found_at']) > timedelta(days=FOUND_DAYS)
    if replay:
        todo = [n for n in base if n['slug'] in replay['lineup']]
    else:
        todo = [n for n in base if stale(n['slug']) and (not names or n['slug'] in names) and action != 'capitulos']
    if todo:
        def look(n):
            try:
                inputs = replay['lineup'][n['slug']] if replay else lineup_inputs(n, offs[n['slug']])
                if record is not None:
                    record['lineup'][n['slug']] = inputs
                return n['slug'], find_lineup(n, today, offs[n['slug']], inputs)
            except Exception as e:
                print(f"grade {n['slug']}: error, kept the old one ({e})")
                return n['slug'], None
        with ThreadPoolExecutor(6) as ex:
            for slug, f in ex.map(look, todo):
                if f:
                    found[slug] = f
                    print(f"grade {slug}: premiere {f['premiere']}, finale {f['finale']}, time {f['time']}, "
                          f"{len(f['characters'])} characters")
        _save(FOUND, found)

    novelas = []
    shown_of, coming_of = {}, {}
    for n in base:
        m = merge(n, found, offs[n['slug']])
        day, shown_of[m['slug']], coming_of[m['slug']] = day_of(m, offs[m['slug']], moment)
        m.update(day)
        novelas.append(m)

    recaps = old.get('recaps', {})
    general = []
    if action in ('gerar', 'grade') and not replay:
        general = general_feeds()
    if action == 'gerar':
        todo = [n for n in novelas if n['status'] == 'on_air' and (not names or n['slug'] in names)]

        def one(n):
            try:
                if replay:
                    news = _news_in(replay['headlines'].get(n['slug'], []))
                else:
                    news = headlines(n, general)
                    if record is not None:
                        record['headlines'][n['slug']] = _news_out(news)
                r = recap(n, shown_of[n['slug']], coming_of[n['slug']], news)
                print(f"{n['slug']}: {r['news']} headlines, {len(r['bullets'])} bullets, {len(r['spoilers'])} spoilers")
                return n['slug'], r
            except Exception as e:
                print(f"{n['slug']}: error, kept the old recap ({e})")
                return n['slug'], None

        with ThreadPoolExecutor(6) as ex:
            for slug, r in ex.map(one, todo):
                if r:
                    recaps[slug] = r
        try:
            recaps['today'] = day_recap([n for n in novelas if n['status'] == 'on_air'], recaps)
        except Exception as e:
            print(f'resumão: error, kept the old one ({e})')
    # an ended novela keeps nothing to recap
    recaps = {k: v for k, v in recaps.items() if k == 'today' or any(n['slug'] == k and n['status'] == 'on_air' for n in novelas)}

    if replay:
        discovered = replay['discovered']
    else:
        discovered = discover(general, base) if general else old.get('discovered', [])
    if discovered:
        print('in the news and not in grade.json:', ', '.join(discovered))
    if record is not None:  # what `manual` needs to build the same prompts again
        MANUAL.mkdir(exist_ok=True)
        _save(STATE, {**record, 'moment': moment.isoformat(), 'offs': offs, 'discovered': discovered})
    _save(PACKAGE, {'built_at': moment.isoformat(timespec='minutes'), 'today': today.isoformat(),
                    'telenovelas': novelas, 'recaps': recaps, 'dates': dates(novelas, today),
                    'discovered': discovered})
    print(f'{PACKAGE}: {PACKAGE.stat().st_size // 1024} KB')


if __name__ == '__main__':
    main()
