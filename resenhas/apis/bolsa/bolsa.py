"""Resenha Bolsa: every Brazilian stock's day, one by one. For every stock traded on the
exchange in the last 30 days (the exchange's daily quotes file, COTAHIST: each ON, PN and
unit, in the index or not) and the most traded real estate funds (FIIs): the closing price, the change of the day, week, month and year,
the 52-week range, the dividend yield, the 1-year chart, the next dates (ex-dividend,
payment, earnings) and the summary of WHY it went up or down, from the day's headlines.

Prices, history and dividends come from Yahoo Finance (the chart endpoint, with the .SA
suffix; quoteSummary for the calendar), with a delay. Headlines in Portuguese: Google News
by company (name + ticker) and the RSS of InfoMoney, Money Times, Exame, Valor and Seu
Dinheiro. A stock with its own headlines gets a DeepSeek summary (a line for the list and a
paragraph for its page); one without gets the standard text of how it moved against its
sector and the index, with no AI call. Neutral and factual: never a recommendation or a
price forecast.

  python3 bolsa.py build                -> prices, headlines and every summary
  python3 bolsa.py build PETR4 VALE3    -> only the listed summaries (the others are kept)
  python3 bolsa.py prices               -> prices and dates only, no headlines and no DeepSeek
  python3 bolsa.py empresas             -> name, sector and headline names of each company not
                                           yet in universo.json (exchange's list + DeepSeek)
  RESENHA_IA=manual python3 bolsa.py build
                                        -> no DeepSeek: each prompt goes to cache/manual/<ticker>.prompt.txt
                                           and waits for <ticker>.resposta.txt (standard text meanwhile)
  python3 bolsa.py manual               -> the summaries from the answers into cache/bolsa.json, no fetching
  ./publicar.sh                         -> uploads cache/bolsa.json to the bucket

Run after the close (18:30, Brasília time). The key comes from DEEPSEEK_API_KEY,
~/.env or ~/.config/impulso-web/deepseek.env.
"""
from __future__ import annotations

import base64
import gzip
import hashlib
import html
import http.cookiejar
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).parent
CACHE = HERE / 'cache'
CACHE.mkdir(exist_ok=True)
PACKAGE = CACHE / 'bolsa.json'
INDEX_CACHE = CACHE / 'indice.json'
UNIVERSE_FILE = HERE / 'universo.json'
UNIVERSE = json.loads(UNIVERSE_FILE.read_text())
# the exchange's quotes of each session (every trade of the day): which stocks exist and trade
COTAHIST = 'https://bvmf.bmfbovespa.com.br/InstDados/SerHist/COTAHIST_D{:%d%m%Y}.ZIP'
SESSIONS_CACHE = CACHE / 'cotahist'
LISTED_DAYS = 30
# standard lot (02) and stocks under special regimes (05 to 09: judicial recovery and the like)
STOCK_BDI = {'02', '05', '06', '07', '08', '09'}
# 4-letter root (B3SA, but not B100) and a share class: ON, PN, PNA... and units (11)
STOCK = re.compile(r'[A-Z][A-Z0-9]{2}[A-Z](3|4|5|6|7|8|11)')
COMPANIES = 'https://sistemaswebb3-listados.b3.com.br/listedCompaniesProxy/CompanyCall/GetInitialCompanies/'
YAHOO = 'https://query1.finance.yahoo.com'
DEEPSEEK = 'https://api.deepseek.com/chat/completions'
MODEL = 'deepseek-flash'
BRT = ZoneInfo('America/Sao_Paulo')
SOURCE = 'Yahoo Finance'
INDEX_SYMBOL = '^BVSP'
# headlines from the evening before the session up to now explain the day
NEWS_HOURS = 30
# a summary must never sound like advice or a forecast: if it does, the standard text goes instead
ADVICE = re.compile(r'recomend|preço[- ]alvo|preco[- ]alvo|target|deve(m)? (subir|cair|se valorizar|voltar)|vai (subir|cair)'
                    r'|potencial de (alta|valoriza)|oportunidade de compra|hora de (comprar|vender)|vale a pena (comprar|investir)'
                    r'|(compre|venda|mantenha) (a ação|as ações|o papel|os papéis)', re.I)
# the exchange's name stays out of every text (the index name is fine)
EXCHANGE = re.compile(r'\bB3\b')
FEEDS = [
    ('https://www.infomoney.com.br/feed/', 'InfoMoney'),
    ('https://www.moneytimes.com.br/feed/', 'Money Times'),
    ('https://www.moneytimes.com.br/mercados/feed/', 'Money Times'),
    ('https://exame.com/invest/feed/', 'Exame'),
    ('https://pox.globo.com/rss/valor/', 'Valor'),
    ('https://www.seudinheiro.com/feed/', 'Seu Dinheiro'),
]
EVENT_TYPES = {'resultado': 'Resultado trimestral', 'dividendos': 'Dividendos', 'jcp': 'JCP',
               'assembleia': 'Assembleia', 'data_com': 'Data com', 'pagamento': 'Pagamento', 'outro': 'Evento'}


def _key() -> str:
    if os.environ.get('DEEPSEEK_API_KEY'):
        return os.environ['DEEPSEEK_API_KEY']
    for env in (Path.home() / '.env', Path.home() / '.config/impulso-web/deepseek.env'):
        for line in env.read_text().splitlines() if env.exists() else []:
            if line.startswith('DEEPSEEK_API_KEY='):
                return line.split('=', 1)[1].strip().strip('"\'')
    raise RuntimeError('missing DEEPSEEK_API_KEY')


_jar = http.cookiejar.CookieJar()
_opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(_jar))


def _fetch(url: str, timeout: int = 30) -> bytes:
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept-Encoding': 'gzip'})
    with _opener.open(req, timeout=timeout) as r:
        data = r.read()
        return gzip.decompress(data) if r.headers.get('Content-Encoding') == 'gzip' else data


def _json(url: str):
    return json.loads(_fetch(url))


def root(ticker: str) -> str:
    """PETR4 -> PETR, BPAC11 -> BPAC: the company of the ticker."""
    return re.sub(r'\d+$', '', ticker)


# the badges' colors: deep enough for white letters, and no plain green or red (those mean up and down)
BADGE_COLORS = ['#1d4ed8', '#4338ca', '#6d28d9', '#86198f', '#be185d', '#c2410c', '#b45309', '#a16207',
                '#0f766e', '#0e7490', '#0369a1', '#334155', '#1e3a8a', '#701a75', '#9a3412', '#475569']


def badge_color(ticker: str) -> str:
    """Each ticker's badge color (selos.py draws the same): picked from the company root, so
    PETR3 and PETR4 match."""
    return BADGE_COLORS[int(hashlib.md5(root(ticker).encode()).hexdigest(), 16) % len(BADGE_COLORS)]


def clean(text: str) -> str:
    """Without the exchange's name ("na B3" -> "na bolsa")."""
    return EXCHANGE.sub('bolsa', text)


# ---------- universe ----------

def index_members() -> list[str]:
    """The index stocks of the day, from the index portfolio; on failure the last one saved
    (cache/indice.json), then the list in universo.json."""
    query = base64.b64encode(json.dumps({'language': 'pt-br', 'pageNumber': 1, 'pageSize': 150,
                                         'index': 'IBOV', 'segment': '1'}).encode()).decode()
    try:
        d = _json(f'https://sistemaswebb3-listados.b3.com.br/indexProxy/indexCall/GetPortfolioDay/{query}')
        members = [{'ticker': r['cod'].strip(), 'name': r['asset'].strip(), 'weight': float(r['part'].replace(',', '.'))}
                   for r in d['results']]
        if len(members) >= 60:
            INDEX_CACHE.write_text(json.dumps(members, ensure_ascii=False))
    except Exception as e:
        print(f'index portfolio: {e}; using the last one saved')
    if INDEX_CACHE.exists():
        return json.loads(INDEX_CACHE.read_text())
    return [{'ticker': t, 'name': t, 'weight': None} for t in UNIVERSE['indice']]


def _session(day: date) -> list | None:
    """The stocks traded in one session, [[ticker, short name, traded R$, close, shares]],
    cached per day; None when the file is not out (yet, or a holiday)."""
    path = SESSIONS_CACHE / f'{day.isoformat()}.json'
    if path.exists():
        rows = json.loads(path.read_text())
        if not rows or len(rows[0]) == 5:
            return rows
        path.unlink()  # an older cache without the closes: read it again
    try:
        data = _fetch(COTAHIST.format(day), 60)
    except urllib.error.HTTPError as e:
        if e.code == 404 and day < date.today() - timedelta(days=3):
            path.write_text('[]')  # a holiday: no file ever
        return None
    except Exception as e:
        print(f'quotes file {day}: {e}')
        return None
    z = zipfile.ZipFile(io.BytesIO(data))
    rows = []
    for line in z.read(z.namelist()[0]).decode('latin-1').splitlines():
        # fixed width: type, date, BDI code, ticker, market (010 = cash), name, kind (ON, PN, UNT...),
        # last price (the close), shares and traded value
        if line[:2] != '01' or line[24:27] != '010' or line[10:12] not in STOCK_BDI:
            continue
        ticker, kind = line[12:24].strip(), line[39:49].strip()
        if kind.startswith(('ON', 'PN', 'UNT')) and STOCK.fullmatch(ticker):
            rows.append([ticker, line[27:39].strip(), int(line[170:188]) / 100, int(line[108:121]) / 100,
                         int(line[152:170])])
    SESSIONS_CACHE.mkdir(exist_ok=True)
    path.write_text(json.dumps(rows, ensure_ascii=False))
    return rows


def listed() -> dict[str, dict]:
    """Every stock traded on the exchange in the last 30 days: short name and traded value."""
    out = {}
    today = datetime.now(BRT).date()
    for k in range(LISTED_DAYS):
        day = today - timedelta(days=k)
        if day.weekday() >= 5:
            continue
        cached = (SESSIONS_CACHE / f'{day.isoformat()}.json').exists()
        rows = _session(day)
        if not cached:
            time.sleep(1)  # many files in a row and the exchange answers 403
        for ticker, name, traded, _, _ in rows or []:
            r = out.setdefault(ticker, {'name': name, 'traded': 0.0, 'days': 0})
            r['traded'] += traded
            r['days'] += 1
    for old in SESSIONS_CACHE.glob('*.json'):  # keep a little more than the window
        if old.stem < (today - timedelta(days=LISTED_DAYS + 15)).isoformat():
            old.unlink()
    return out


def official() -> dict[str, dict]:
    """The exchange's close and shares of each stock on each cached session: {day: {ticker: [close, shares]}}."""
    out = {}
    for path in SESSIONS_CACHE.glob('*.json'):
        rows = json.loads(path.read_text())
        if rows and len(rows[0]) == 5:
            out[path.stem] = {r[0]: [r[3], r[4]] for r in rows}
    return out


def use_official(c: dict, ticker: str, sessions: dict[str, dict]):
    """Yahoo lags on thinly traded stocks (a stale close, a bar on a day with no trade): on the
    days the exchange's files cover, its close wins and a day without a trade has no bar."""
    bars = {d: [cl, v] for d, cl, v in zip(c['days'], c['closes'], c['volumes'])
            if d not in sessions or ticker in sessions[d]}
    for d, rows in sessions.items():
        if ticker in rows:
            bars[d] = list(rows[ticker])
    c['days'] = sorted(bars)
    c['closes'] = [bars[d][0] for d in c['days']]
    c['volumes'] = [bars[d][1] for d in c['days']]


def all_tickers() -> list[str]:
    """Every ticker the edition can show (the badges, logos and previews are drawn for these)."""
    index = [m['ticker'] for m in json.loads(INDEX_CACHE.read_text())] if INDEX_CACHE.exists() else UNIVERSE['indice']
    return sorted(set(index + UNIVERSE['fiis']['candidatos'] + list(listed())) - set(UNIVERSE['excluir']))


def company(ticker: str, fallback_name: str | None = None) -> dict:
    c = UNIVERSE['empresas'].get(root(ticker))
    if c:
        return c
    return {'nome': (fallback_name or ticker).title(), 'setor': 'Outros', 'nomes': []}


# ---------- prices ----------

def chart(symbol: str) -> dict | None:
    """One year of daily closes and volumes, and the dividends (Yahoo's chart endpoint)."""
    q = urllib.parse.quote(symbol)
    try:
        d = _json(f'{YAHOO}/v8/finance/chart/{q}?range=1y&interval=1d&events=div')['chart']['result'][0]
    except Exception as e:
        print(f'chart {symbol}: {e}')
        return None
    quote = d['indicators']['quote'][0]
    days, closes, volumes = [], [], []
    for ts, c, v in zip(d.get('timestamp') or [], quote.get('close') or [], quote.get('volume') or []):
        if c is None:
            continue
        day = datetime.fromtimestamp(ts, BRT).date().isoformat()
        if days and days[-1] == day:  # a second bar for the same day: the newest wins
            closes[-1], volumes[-1] = c, v or 0
            continue
        days.append(day)
        closes.append(c)
        volumes.append(v or 0)
    # right after the close the last bar often comes without its close: the quote's price is that day's close
    meta = d.get('meta', {})
    if meta.get('regularMarketTime') and meta.get('regularMarketPrice'):
        day = datetime.fromtimestamp(meta['regularMarketTime'], BRT).date().isoformat()
        if not days or day > days[-1]:
            days.append(day)
            closes.append(meta['regularMarketPrice'])
            vols = [v for ts, v in zip(d.get('timestamp') or [], quote.get('volume') or [])
                    if datetime.fromtimestamp(ts, BRT).date().isoformat() == day and v]
            volumes.append(meta.get('regularMarketVolume') or (vols[-1] if vols else 0))
    dividends = sorted(({'date': datetime.fromtimestamp(x['date'], BRT).date().isoformat(), 'value': round(x['amount'], 6)}
                        for x in (d.get('events', {}).get('dividends') or {}).values()), key=lambda x: x['date'])
    return {'days': days, 'closes': closes, 'volumes': volumes, 'dividends': dividends,
            'name': meta.get('longName') or meta.get('shortName')}


def _crumb() -> str | None:
    try:
        _fetch('https://fc.yahoo.com', 10)
    except Exception:
        pass  # the page answers 404, but the cookie comes with it
    try:
        return _fetch(f'{YAHOO}/v1/test/getcrumb', 10).decode().strip() or None
    except Exception as e:
        print(f'yahoo crumb: {e} (no calendar this time)')
        return None


def calendar(symbol: str, crumb: str | None) -> dict:
    """Ex-dividend date, payment date and earnings date, when Yahoo has them."""
    if not crumb:
        return {}
    q = urllib.parse.quote(symbol)
    try:
        r = _json(f'https://query2.finance.yahoo.com/v10/finance/quoteSummary/{q}'
                  f'?modules=calendarEvents,summaryDetail&crumb={urllib.parse.quote(crumb)}')['quoteSummary']['result'][0]
    except Exception:
        return {}
    ev = r.get('calendarEvents') or {}
    day = lambda x: datetime.fromtimestamp(x['raw'], timezone.utc).date().isoformat() if isinstance(x, dict) and x.get('raw') else None
    out = {'ex_dividend': day(ev.get('exDividendDate')), 'dividend_payment': day(ev.get('dividendDate')),
           'earnings': [day(x) for x in (ev.get('earnings') or {}).get('earningsDate') or [] if day(x)]}
    sd = r.get('summaryDetail') or {}
    if isinstance(sd.get('dividendYield'), dict) and sd['dividendYield'].get('raw') is not None:
        out['dividend_yield'] = sd['dividendYield']['raw']
    return out


def _pct(a, b):
    return round((a / b - 1) * 100, 2) if a and b else None


def _back(days: list[str], closes: list[float], since: str):
    """The last close before `since` (the base for "this week", "this month"...)."""
    for d, c in zip(reversed(days), reversed(closes)):
        if d < since:
            return c
    return None


def metrics(c: dict, session: str) -> dict:
    """The day, week, month, year to date and 12 months, the 52-week range, the dividend yield
    and the average traded value (R$/day, last 3 months)."""
    days, closes = c['days'], c['closes']
    i = max((k for k, d in enumerate(days) if d <= session), default=None)
    if i is None or i == 0:
        return {}
    close, prev = closes[i], closes[i - 1]
    last = date.fromisoformat(days[i])
    week_base = _back(days[:i + 1], closes[:i + 1], (last - timedelta(days=7)).isoformat())
    month_base = _back(days[:i + 1], closes[:i + 1], (last - timedelta(days=30)).isoformat())
    ytd_base = _back(days[:i + 1], closes[:i + 1], f'{last.year}-01-01')
    since_12m = (last - timedelta(days=365)).isoformat()
    year = closes[max(0, i - 260):i + 1]
    paid = sum(x['value'] for x in c['dividends'] if since_12m < x['date'] <= days[i])
    traded = [cl * v for cl, v in zip(closes[max(0, i - 62):i + 1], c['volumes'][max(0, i - 62):i + 1])]
    return {'date': days[i], 'price': round(close, 2), 'previous': round(prev, 2),
            'change': round(close - prev, 2), 'change_pct': _pct(close, prev),
            'week_pct': _pct(close, week_base), 'month_pct': _pct(close, month_base),
            'ytd_pct': _pct(close, ytd_base), 'year_pct': _pct(close, _back(days[:i + 1], closes[:i + 1], since_12m) or closes[0]),
            'low_52w': round(min(year), 2), 'high_52w': round(max(year), 2),
            'volume': round(c['volumes'][i] * close), 'traded_avg': round(sum(traded) / len(traded)) if traded else 0,
            'dividends_12m': round(paid, 4), 'dy_pct': round(paid / close * 100, 2) if paid else 0.0,
            'stale': days[i] != session}


def _fetch_all(symbols: list[str]) -> dict[str, dict]:
    with ThreadPoolExecutor(8) as ex:
        return {s: c for s, c in zip(symbols, ex.map(chart, symbols)) if c and len(c['days']) > 5}


def universe_and_prices() -> dict:
    """The index stocks, every other stock traded in the last 30 days and the top FIIs by
    traded value, each with its prices."""
    excluded = set(UNIVERSE['excluir'])
    members = [m for m in index_members() if m['ticker'] not in excluded]
    weights = {m['ticker']: m for m in members}
    index = chart(INDEX_SYMBOL)
    if not index:
        raise RuntimeError('no index chart: nothing built')
    session = index['days'][-1]
    in_index = set(weights)
    fii_c = [t for t in UNIVERSE['fiis']['candidatos'] if t not in excluded]
    trading = listed()
    if not trading and PACKAGE.exists():  # no quotes file came: the stocks of the last package
        print('no quotes file: using the stocks of the last package')
        trading = {s['ticker']: {'name': s['name']} for s in json.loads(PACKAGE.read_text())['stocks'] if s['group'] == 'outras'}
    others = sorted(t for t in trading if t not in excluded and t not in in_index)
    charts = _fetch_all([f'{t}.SA' for t in list(in_index) + fii_c + others])
    sessions = official()
    for t in list(in_index) + others:  # FIIs are not in the files read (another BDI code)
        if f'{t}.SA' in charts:
            use_official(charts[f'{t}.SA'], t, sessions)

    def ranked(cands, n):
        rows = []
        for t in cands:
            c = charts.get(f'{t}.SA')
            m = metrics(c, session) if c else {}
            if m and not m['stale']:
                rows.append((m['traded_avg'], t))
        return [t for _, t in sorted(rows, reverse=True)[:n]]

    groups = [('indice', [t for t in in_index if f'{t}.SA' in charts]),
              ('fii', ranked(fii_c, UNIVERSE['fiis']['quantos'])),
              ('outras', [t for t in others if f'{t}.SA' in charts])]
    missing = [t for t in list(in_index) + others if f'{t}.SA' not in charts]
    if missing:
        print(f'no prices for: {missing}')
    stocks = []
    for group, tickers in groups:
        for t in tickers:
            c = charts[f'{t}.SA']
            info = company(t, weights.get(t, {}).get('name') or trading.get(t, {}).get('name'))
            m = metrics(c, session)
            if not m:
                continue
            stocks.append({'ticker': t, 'name': info['nome'], 'sector': info['setor'], 'group': group,
                           **({'fii_type': info['tipo']} if info.get('tipo') else {}),
                           **({'index_weight': weights[t]['weight']} if weights.get(t, {}).get('weight') else {}),
                           'color': badge_color(t), **m, '_chart': c})
    stocks.sort(key=lambda s: s['ticker'])
    im = metrics(index, session)
    return {'session': session, 'index': {k: im[k] for k in ('price', 'change_pct', 'week_pct', 'month_pct', 'ytd_pct',
                                                               'year_pct', 'low_52w', 'high_52w')},
            'days': index['days'], 'index_closes': [round(x) for x in index['closes']], 'stocks': stocks}


def sectors(stocks: list[dict]) -> dict:
    """Each sector's average change on the day (simple mean of the stocks in it)."""
    by = {}
    for s in stocks:
        if s['change_pct'] is not None and not s['stale']:
            by.setdefault(s['sector'], []).append(s['change_pct'])
    return {k: {'change_pct': round(sum(v) / len(v), 2), 'stocks': len(v)} for k, v in sorted(by.items())}


def history(s: dict, days: list[str]) -> list:
    """The stock's closes on the index's trading days (null where it didn't trade)."""
    c = dict(zip(s['_chart']['days'], s['_chart']['closes']))
    return [round(c[d], 2) if d in c else None for d in days]


def next_dates(s: dict, cal: dict, session: str) -> list[dict]:
    """Ex-dividend, payment and earnings dates still ahead (from Yahoo's calendar)."""
    out = []
    if cal.get('ex_dividend') and cal['ex_dividend'] > session:
        out.append({'date': cal['ex_dividend'], 'type': 'data_ex', 'label': 'Data ex-proventos: quem tem a ação no pregão anterior recebe',
                    'source': SOURCE})
    if cal.get('dividend_payment') and cal['dividend_payment'] > session:
        out.append({'date': cal['dividend_payment'], 'type': 'pagamento', 'label': 'Pagamento de proventos', 'source': SOURCE})
    for d in cal.get('earnings', []):
        if d > session:
            out.append({'date': d, 'type': 'resultado', 'label': 'Divulgação de resultado (previsão)', 'source': SOURCE})
            break
    return out


# ---------- headlines and summary ----------

def _items(url: str, fixed_source: str | None) -> list[dict]:
    try:
        items = ET.fromstring(_fetch(url, 20)).iter('item')
    except Exception:
        return []
    out = []
    for it in items:
        title = html.unescape(it.findtext('title', '')).strip()
        source = fixed_source or it.findtext('source', '').strip()
        if not fixed_source and source and title.endswith(f' - {source}'):
            title = title[: -len(source) - 3]
        link = it.findtext('link', '').strip()
        try:
            when = parsedate_to_datetime(it.findtext('pubDate', ''))
        except Exception:
            try:  # Exame: "2026-10-27T21:35:37"
                when = datetime.fromisoformat(it.findtext('pubDate', '').strip()).replace(tzinfo=BRT)
            except Exception:
                continue
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        out.append({'title': title, 'source': source, 'link': link, 'date': when})
    return out


def general() -> list[dict]:
    """The market feeds (each stock picks its own headlines from here)."""
    with ThreadPoolExecutor(6) as ex:
        return [n for lst in ex.map(lambda f: _items(*f), FEEDS) for n in lst]


def _pattern(s: dict) -> re.Pattern:
    names = UNIVERSE['empresas'].get(root(s['ticker']), {}).get('nomes', [])
    parts = [rf"\b{re.escape(root(s['ticker']))}\d{{1,2}}\b"] + [rf'(?<![\w-]){re.escape(n)}(?![\w-])' for n in names]
    return re.compile('|'.join(parts))


# common words that are also company names ("Vale a pena", "Trizidela do Vale") and listing
# pages that are not news ("PETR4 - Petrobras - Resultados, Dividendos, Cotação e Indicadores")
FALSE = re.compile(r'\b(Vale a [Pp]ena|Vale do|Vale tudo|Vale Encantado|(do|de) Vale)\b')
# named awards and sponsorships ("Prêmio TV Brasil Petrobras Para Elas") are not company news
AWARD = re.compile(r'\bPrêmio [A-Z]')
JUNK = re.compile(r'Cotação e Indicadores|Dividendos, Cotação|Cotação hoje|\bconcursos?\b|\bedital\b|\binscrições\b', re.I)


@lru_cache(maxsize=None)
def _google(q: str) -> list[dict]:
    return _items(f'https://news.google.com/rss/search?q={q}&hl=pt-BR&gl=BR&ceid=BR:pt-419', None)


def news(s: dict, pool: list[dict]) -> list[dict]:
    pattern = _pattern(s)
    info = UNIVERSE['empresas'].get(root(s['ticker']), {})
    names = [n for n in info.get('nomes', []) if not re.search(r'[()]', n)]
    ignore = re.compile('|'.join(re.escape(x) for x in info['ignorar'])) if info.get('ignorar') else None
    # by company, not by ticker: ITUB3 and ITUB4 share one search (the pattern still finds both tickers)
    terms = ' OR '.join(f'"{t}"' for t in (info.get('busca') or names[:2] or [s['ticker']]))
    q = urllib.parse.quote_plus(f'{terms} when:2d')
    found = _google(q)
    limit = datetime.now(timezone.utc) - timedelta(hours=NEWS_HOURS)
    seen, out = set(), []
    for n in sorted(pool + found, key=lambda n: n['date'], reverse=True):
        title = FALSE.sub('', n['title'])
        if ignore:
            title = ignore.sub('', title)
        if n['date'] < limit or JUNK.search(title) or AWARD.search(title) or not pattern.search(title):
            continue
        key = ' '.join(re.sub(r'[^\w ]', '', n['title'].lower()).split()[:8])
        if key in seen:
            continue
        seen.add(key)
        out.append(n)
    return out


PROMPT = """Você escreve o Resenha Bolsa, que explica em português, todo dia depois do fechamento,
por que cada ação da bolsa brasileira subiu ou caiu.

Ativo: {ticker} ({name}), setor {sector}.
Pregão de {day}: fechou a R$ {price}, {change} no dia. Ibovespa no dia: {index}.
Média do setor {sector} no dia: {sector_change} ({sector_n} ativos acompanhados).
Na semana: {week}. No mês: {month}. No ano: {ytd}.

Manchetes (data e hora de Brasília):
{headlines}

Escreva:
1. Uma linha começando com "> ": o porquê do movimento do dia em até 18 palavras, sem repetir o ticker.
2. Uma linha começando com "P: ": um parágrafo de 2 a 4 frases (até 90 palavras) explicando o dia de {ticker}.
3. Só se alguma manchete trouxer uma data futura de evento da empresa (resultado trimestral, dividendos, JCP,
   assembleia, data com, pagamento), uma linha por data: "DATA: AAAA-MM-DD | tipo | descrição curta",
   com tipo resultado, dividendos, jcp, assembleia, data_com, pagamento ou outro. Nada de datas deduzidas.

Regras:
- Use só as manchetes e os números acima. Nunca invente motivo, número, nome ou data.
- Se nenhuma manchete explica o movimento do dia, diga que não houve notícia própria que explique e que o
  ativo acompanhou (ou não) o setor e o Ibovespa, comparando os números dados.
- Manchetes publicadas depois das 18h de {day} não explicam o fechamento: se forem importantes, diga que
  saíram depois do fechamento.
- Nunca recomende comprar, vender ou manter; nunca cite preço-alvo, recomendação de banco ou corretora,
  nem previsão de preço ou de movimento futuro.
- Tom neutro e factual, frases curtas, sem exagero ("disparou", "derreteu", "despencou" não).
- Ignore manchetes em que {name} só aparece como banco ou corretora que analisa outras empresas, como
  patrocinador ou em assunto sem relação com o negócio.
- Não escreva "B3": diga "a bolsa".
- Se nenhuma manchete for sobre {name}, responda só a palavra NO_NEWS."""


def _signed(v) -> str:
    return 'sem dado' if v is None else f'{v:+.2f}%'.replace('.', ',')


def _brl(v: float) -> str:
    return f'{v:,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')


def _ask(text: str) -> str:
    body = json.dumps({'model': MODEL, 'reasoning_effort': 'low', 'messages': [{'role': 'user', 'content': text}]}).encode()
    req = urllib.request.Request(DEEPSEEK, data=body, headers={'Authorization': f'Bearer {_key()}',
                                                               'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.load(r)['choices'][0]['message']['content']


# RESENHA_IA=manual: no API call. The prompt goes to cache/manual/<ticker>.prompt.txt and the answer
# is read from cache/manual/<ticker>.resposta.txt, written by hand (or by an agent) in the same format.
# The build also keeps what the package needs in <ticker>.dados.json (headlines, calendar dates), so
# `python3 bolsa.py manual` puts the answered summaries in cache/bolsa.json without fetching again.
MANUAL = CACHE / 'manual'
AI_MANUAL = os.environ.get('RESENHA_IA') == 'manual'


class NoAnswer(Exception):
    """Manual mode with no answer yet: the stock gets the standard text and is retried next run."""


def _manual(ticker: str, text: str) -> str:
    """Manual mode: writes the prompt and returns the answer for exactly that prompt, if there is one.
    A new prompt (other headlines, another session) moves the old answer aside, so it is never used again."""
    MANUAL.mkdir(exist_ok=True)
    prompt, answer = MANUAL / f'{ticker}.prompt.txt', MANUAL / f'{ticker}.resposta.txt'
    if prompt.exists() and prompt.read_text() == text and answer.exists() and answer.read_text().strip():
        return answer.read_text()
    if answer.exists() and not (prompt.exists() and prompt.read_text() == text):
        answer.replace(MANUAL / f'{ticker}.resposta.anterior.txt')
    prompt.write_text(text)
    raise NoAnswer(f'no answer, prompt in {prompt}')


def _prompt(s: dict, items: list[dict], ctx: dict) -> str:
    sec = ctx['sectors'].get(s['sector'], {})
    heads = '\n'.join(f"- [{n['date'].astimezone(BRT):%d/%m %H:%M}] {n['title']} ({n['source']})" for n in items[:25])
    return PROMPT.format(ticker=s['ticker'], name=s['name'], sector=s['sector'], day=_day_br(ctx['session']),
                         price=_brl(s['price']), change=_signed(s['change_pct']), index=_signed(ctx['index']['change_pct']),
                         sector_change=_signed(sec.get('change_pct')), sector_n=sec.get('stocks', 0),
                         week=_signed(s['week_pct']), month=_signed(s['month_pct']), ytd=_signed(s['ytd_pct']),
                         headlines=heads)


def summarize(s: dict, items: list[dict], ctx: dict) -> dict | None:
    text = _prompt(s, items, ctx)
    text = _manual(s['ticker'], text) if AI_MANUAL else _ask(text)
    return parse_summary(s['ticker'], text, ctx['session'])


def parse_summary(ticker: str, text: str, session: str) -> dict | None:
    """The answer's "> " line, "P: " paragraph and "DATA:" lines; None for NO_NEWS or a rejected one."""
    if 'NO_NEWS' in text:
        return None
    line, paragraph, events = None, None, []
    for raw in text.splitlines():
        raw = raw.strip()
        if raw.startswith('>'):
            line = raw.lstrip('>').strip()
        elif raw.startswith('P:'):
            paragraph = raw[2:].strip()
        elif raw.startswith('DATA:'):
            parts = [p.strip() for p in raw[5:].split('|')]
            if len(parts) == 3 and re.fullmatch(r'\d{4}-\d{2}-\d{2}', parts[0]) and parts[1] in EVENT_TYPES:
                if session < parts[0] <= (date.fromisoformat(session) + timedelta(days=150)).isoformat():
                    events.append({'date': parts[0], 'type': parts[1], 'label': clean(parts[2]), 'source': 'notícias'})
    if not line or not paragraph or ADVICE.search(line + ' ' + paragraph):
        print(f"{ticker}: summary rejected, standard text instead")
        return None
    return {'line': clean(line), 'summary': clean(paragraph), 'events': events}


def _day_br(iso: str) -> str:
    return f'{iso[8:10]}/{iso[5:7]}'


def standard(s: dict, ctx: dict) -> dict:
    """No headline of its own: how it moved against its sector and the index, with no AI."""
    v, ix = s['change_pct'], ctx['index']['change_pct']
    sec = ctx['sectors'].get(s['sector'], {})
    sv = sec.get('change_pct') if sec.get('stocks', 0) > 1 else None
    if s['stale']:
        return {'line': 'Sem negócios no último pregão.',
                'summary': f"{s['ticker']} não teve negócios registrados no pregão de {_day_br(ctx['session'])}; "
                           f"o preço é o do último fechamento ({_day_br(s['date'])}).", 'events': []}
    if v is None or ix is None:
        return {'line': 'Sem notícia própria hoje.', 'summary': 'Sem notícia própria no dia.', 'events': []}
    verb = 'subiu' if v > 0 else 'caiu' if v < 0 else 'ficou estável'
    move = f"{verb} {abs(v):.2f}%".replace('.', ',') if v else verb
    ref = sv if sv is not None else ix
    ref_name = f"o setor ({s['sector'].lower()})" if sv is not None else 'o Ibovespa'
    if v == 0:
        how = 'ficou estável'
    elif (v > 0) == (ref > 0) and abs(v - ref) <= 1.0:
        how = f'acompanhou {ref_name}'
    elif (v > 0) == (ref > 0):
        how = f"{verb} {'mais' if abs(v) > abs(ref) else 'menos'} que {ref_name}"
    else:
        how = f"{verb} na contramão d{ref_name}"  # "do setor (...)", "do Ibovespa"
    line = f'Sem notícia própria: {how}.' if v else 'Sem notícia própria; ficou estável.'
    parts = [f"Não houve notícia própria de {s['name']} que explique o dia. {s['ticker']} {move},"]
    if sv is not None:
        parts.append(f"com a média do setor de {s['sector'].lower()} em {_signed(sv)} e o Ibovespa em {_signed(ix)}.")
    else:
        parts.append(f'com o Ibovespa em {_signed(ix)}.')
    return {'line': line, 'summary': ' '.join(parts), 'events': []}


def _news_key(items: list[dict]) -> str:
    return hashlib.md5('|'.join(sorted(n['title'] for n in items[:25])).encode()).hexdigest()[:12]


def _write(path: Path, data):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')))
    tmp.replace(path)  # swapped at once: the site never reads a half-written file


# ---------- companies ----------

COMPANY_PROMPT = """Para cada empresa listada na bolsa brasileira abaixo (código, nome de pregão, razão social e
classificação da bolsa), devolva um JSON {{"CODIGO": {{"nome": ..., "setor": ..., "nomes": [...]}}}}:
- nome: como a imprensa chama a empresa (curto, com acentos e maiúsculas normais: "Lojas Marisa", "Gerdau Metalúrgica").
- setor: um destes, ou um novo curto só se nenhum servir: {sectors}.
- nomes: 1 a 3 nomes como aparecem em manchetes, sensíveis a maiúsculas; nunca uma palavra comum sozinha
  (nada de "Pine", "Show", "Rede" sem complemento); pode ser [] se não houver nome seguro.
Só o JSON, sem comentários.

{rows}"""


def _save_universe(u: dict):
    """universo.json in its layout: lists on one line, one company per line."""
    one = lambda v: json.dumps(v, ensure_ascii=False)
    lines = ['{']
    keys = list(u)
    for i, k in enumerate(keys):
        end = ',' if i < len(keys) - 1 else ''
        v = u[k]
        if k == 'empresas':
            rows = [f'    {one(r)}: {one(e)}' for r, e in v.items()]
            lines += [f'  {one(k)}: {{', ',\n'.join(rows), f'  }}{end}']
        elif isinstance(v, dict):
            rows = [f'    {one(a)}: {one(b)}' for a, b in v.items()]
            lines += [f'  {one(k)}: {{', ',\n'.join(rows), f'  }}{end}']
        else:
            lines.append(f'  {one(k)}: {one(v)}{end}')
    UNIVERSE_FILE.write_text('\n'.join(lines + ['}']) + '\n')


def fill_companies():
    """Adds to universo.json each company traded in the last 30 days that is not there yet."""
    trading = listed()
    roots = sorted({root(t) for t in trading} - set(UNIVERSE['empresas']) - {root(t) for t in UNIVERSE['excluir']})
    if not roots:
        print('every company is in universo.json')
        return
    b3, page = {}, 1
    while True:
        q = base64.b64encode(json.dumps({'language': 'pt-br', 'pageNumber': page, 'pageSize': 120}).encode()).decode()
        d = _json(COMPANIES + q)
        for c in d['results']:
            if c['issuingCompany'] not in b3 or c['type'] == '1':  # type 1: a listed company (not a debt issuer)
                b3[c['issuingCompany']] = c
        if page >= d['page']['totalPages']:
            break
        page += 1
        time.sleep(.7)
    sectors = sorted({e['setor'] for e in UNIVERSE['empresas'].values()} - {'Fundos imobiliários'})
    added = {}
    for i in range(0, len(roots), 40):
        batch = roots[i:i + 40]
        rows = '\n'.join(
            f"{r} | {b3[r]['tradingName']} | {b3[r]['companyName'].strip()} | {b3[r]['segment']}" if r in b3
            else f"{r} | {next(v['name'] for t, v in trading.items() if root(t) == r)} | ? | ?" for r in batch)
        text = _ask(COMPANY_PROMPT.format(sectors=', '.join(sectors), rows=rows))
        got = json.loads(re.sub(r'^```(json)?|```$', '', text.strip(), flags=re.M))
        for r in batch:
            e = got.get(r)
            if not e or not e.get('nome') or not e.get('setor'):
                print(f'{r}: no answer, left out')
                continue
            added[r] = {'nome': e['nome'], 'setor': e['setor'], 'nomes': [n for n in e.get('nomes', []) if len(n) > 3][:3]}
    UNIVERSE['empresas'].update(added)
    _save_universe(UNIVERSE)
    print(f'{len(added)} companies added to {UNIVERSE_FILE.name}; check the names and sectors before publishing')


def from_answers(wanted: set[str]):
    """Manual mode, second step: the answers in cache/manual/ into cache/bolsa.json, no fetching.
    Only answers to the prompt of the package's session count; a stock without one keeps its text."""
    package = json.loads(PACKAGE.read_text())
    session, done, missing = package['session'], 0, []
    for row in package['stocks']:
        t = row['ticker']
        data, prompt, answer = (MANUAL / f'{t}.{x}' for x in ('dados.json', 'prompt.txt', 'resposta.txt'))
        if (wanted and t not in wanted) or not data.exists():
            continue
        d = json.loads(data.read_text())
        if d['session'] != session or not prompt.exists() \
                or hashlib.md5(prompt.read_text().encode()).hexdigest() != d['prompt_md5']:
            continue  # data of another session or another prompt
        if not answer.exists() or not answer.read_text().strip():
            missing.append(t)
            continue
        r = parse_summary(t, answer.read_text(), session)
        # NO_NEWS or a rejected answer: the standard text, as the build would write
        row.update(**({'line': r['line'], 'summary': r['summary']} if r else d['standard']),
                   why='news' if r else 'sector')
        row.update(headlines=d['headlines'], news_events=r['events'] if r else [], news_key=d['news_key'],
                   summary_session=session)
        row['events'] = sorted(d['calendar_events'] + row['news_events'], key=lambda e: e['date'])
        done += 1
    package['built_at'] = datetime.now(BRT).isoformat(timespec='minutes')
    _write(PACKAGE, package)
    print(f"{done} answers in {PACKAGE.name}, {len(missing)} without one{': ' + ' '.join(missing) if missing else ''}; "
          f"{sum(s['why'] == 'news' for s in package['stocks'])} summaries from headlines")


def main():
    action, wanted = (sys.argv[1:2] or ['build'])[0], {n.upper() for n in sys.argv[2:]}
    if action == 'empresas':
        return fill_companies()
    if action == 'manual':
        return from_answers(wanted)
    if action not in ('build', 'prices'):
        sys.exit(__doc__)
    u = universe_and_prices()
    stocks, session = u['stocks'], u['session']
    ctx = {'session': session, 'index': u['index'], 'sectors': sectors(stocks)}
    old = json.loads(PACKAGE.read_text()) if PACKAGE.exists() else {}
    old_by = {s['ticker']: s for s in old.get('stocks', [])}
    print(f"session {session}: {len(stocks)} stocks ({sum(s['group'] == 'indice' for s in stocks)} index, "
          f"{sum(s['group'] == 'fii' for s in stocks)} FIIs, {sum(s['group'] == 'outras' for s in stocks)} others); "
          f"index {_signed(u['index']['change_pct'])}")

    crumb = _crumb()
    with ThreadPoolExecutor(6) as ex:
        cals = dict(zip([s['ticker'] for s in stocks], ex.map(lambda s: calendar(f"{s['ticker']}.SA", crumb), stocks)))

    pool = general() if action == 'build' else []
    if action == 'build':
        print(f'{len(pool)} headlines from the market feeds')

    def one(s):
        t = s['ticker']
        prev = old_by.get(t, {})
        keep = {k: prev[k] for k in ('line', 'summary', 'why', 'headlines', 'news_events', 'news_key', 'summary_session')
                if k in prev}
        if action != 'build' or (wanted and t not in wanted):
            # prices only, or a stock not asked for: the summary stays if it is of this session
            fresh = prev.get('summary_session') == session and prev.get('why') == 'news'
            return keep if fresh else standard_entry(s)
        try:
            items = news(s, pool)
            key = _news_key(items)
            if items and prev.get('news_key') == key and prev.get('summary_session') == session and prev.get('why') == 'news':
                return keep  # same headlines as the last run today: no new AI call
            heads = [{'title': clean(n['title']), 'source': n['source'], 'link': n['link'],
                      'date': n['date'].astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%MZ')}
                     for n in items[:10] if n['link'].startswith('https://')]
            if AI_MANUAL and items:  # what `python3 bolsa.py manual` needs to finish the stock later
                MANUAL.mkdir(exist_ok=True)
                _write(MANUAL / f'{t}.dados.json', {
                    'session': session, 'headlines': heads, 'news_key': key,
                    'prompt_md5': hashlib.md5(_prompt(s, items, ctx).encode()).hexdigest(),
                    'calendar_events': next_dates(s, cals.get(t, {}), session),
                    'standard': {k: v for k, v in standard(s, ctx).items() if k in ('line', 'summary')}})
            try:
                r = summarize(s, items, ctx) if items else None
            except NoAnswer:
                print(f'{t}: {len(items)} headlines, no answer yet (standard text)')
                return standard_entry(s)
            entry = {'why': 'news', **r} if r else {'why': 'sector', **standard(s, ctx)}
            print(f"{t}: {len(items)} headlines, {entry['why']}")
            return {'line': entry['line'], 'summary': entry['summary'], 'why': entry['why'], 'headlines': heads,
                    'news_events': entry.get('events', []), 'news_key': key, 'summary_session': session}
        except Exception as e:
            print(f'{t}: error ({e}); standard text')
            return standard_entry(s)

    def standard_entry(s):
        e = standard(s, ctx)
        return {'line': e['line'], 'summary': e['summary'], 'why': 'sector', 'headlines': [], 'news_events': [],
                'summary_session': session}

    with ThreadPoolExecutor(6) as ex:
        texts = list(ex.map(one, stocks))

    out = []
    for s, txt in zip(stocks, texts):
        cal = cals.get(s['ticker'], {})
        events = sorted(next_dates(s, cal, session) + txt.get('news_events', []), key=lambda e: e['date'])
        row = {k: v for k, v in s.items() if not k.startswith('_')}
        if not row['dy_pct'] and cal.get('dividend_yield'):
            row['dy_pct'] = round(cal['dividend_yield'] * 100, 2)
        row.update(txt)
        row['events'] = events
        row['closes'] = history(s, u['days'])
        row['dividends'] = [d for d in s['_chart']['dividends'] if d['date'] > (date.fromisoformat(session) - timedelta(days=365)).isoformat()]
        out.append(row)

    package = {'built_at': datetime.now(BRT).isoformat(timespec='minutes'), 'session': session,
               'source': SOURCE, 'delay': 'Cotações de fechamento, com atraso',
               'index': {'name': 'Ibovespa', **u['index']}, 'sectors': ctx['sectors'],
               'days': u['days'], 'index_closes': u['index_closes'], 'stocks': out}
    _write(PACKAGE, package)
    print(f"{PACKAGE}: {PACKAGE.stat().st_size // 1024} KB, {sum(s['why'] == 'news' for s in out)} summaries from headlines")


if __name__ == '__main__':
    main()
