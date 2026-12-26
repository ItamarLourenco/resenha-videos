"""Resenha Notícias: the day's main news in Brazil and the world, summarized (cache/noticias.json).

Nothing to pick: everyone sees the same list. Every run:
  - collects the headlines of the last day: Google Notícias pt-BR (top stories, Brasil, Mundo
    and Economia sections) and the RSS of BBC News Brasil, Agência Brasil, CNN Brasil and
    Folha (Mundo);
  - DeepSeek (pt-BR) groups the headlines about the same fact, picks the most important ones
    (the more outlets cover a fact, the more important it is) and writes, for each, a title, a
    summary and the topics, citing the numbered headlines; plus the resumão of the day and one
    per section. An item that cites no valid headline is dropped.

    python3 noticias.py build     # headlines + DeepSeek, writes cache/noticias.json
    python3 noticias.py manual    # no DeepSeek (no credit): writes the headlines and the prompt to
                                  # cache/manual/prompt.txt; the answer written by hand (or by Claude in
                                  # the session) goes to cache/manual/resposta.json, then:
    python3 noticias.py montar    # builds cache/noticias.json from that answer
    ./publicar.sh                 # validates and uploads it to https://noticias.resenhas.app/noticias.json

Package shape:
    {"gerado_em", "resumao", "resumos": {section: resumão}, "noticias": [{"id", "titulo", "resumo", "topicos": [...], "secao",
      "fontes": [{"fonte", "titulo", "link"}]}], "veiculos": [...]}

The key is DEEPSEEK_API_KEY (environment or ~/.env).
"""
import gzip
import html
import json
import os
import re
import sys
import unicodedata
import urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SAIDA = AQUI / 'cache' / 'noticias.json'
BRT = timezone(timedelta(hours=-3))
DEEPSEEK = 'https://api.deepseek.com/chat/completions'
MODEL = 'deepseek-flash'
HORAS = 24
G = 'hl=pt-BR&gl=BR&ceid=BR:pt-419'
SECOES = ['Brasil', 'Mundo', 'Política', 'Economia', 'Saúde', 'Ciência e tecnologia', 'Esportes', 'Cultura']

# Google first: its top stories are the day's main ones; the outlets' feeds add the descriptions
FONTES = [
    ('Destaques', f'https://news.google.com/rss?{G}', None),
    ('Brasil', f'https://news.google.com/rss/headlines/section/topic/NATION?{G}', None),
    ('Mundo', f'https://news.google.com/rss/headlines/section/topic/WORLD?{G}', None),
    ('Economia', f'https://news.google.com/rss/headlines/section/topic/BUSINESS?{G}', None),
    ('BBC', 'https://feeds.bbci.co.uk/portuguese/rss.xml', 'BBC News Brasil'),
    ('Agência Brasil', 'https://agenciabrasil.ebc.com.br/rss/ultimasnoticias/feed.xml', 'Agência Brasil'),
    ('CNN', 'https://www.cnnbrasil.com.br/feed/', 'CNN Brasil'),
    ('Folha Mundo', 'https://feeds.folha.uol.com.br/mundo/rss091.xml', 'Folha de S.Paulo'),
]

PROMPT = """Você é o editor do Resenha Notícias, que resume as principais notícias do dia no Brasil e no mundo para leitores brasileiros.

Abaixo estão as manchetes das últimas 24 horas, numeradas, com o veículo e, às vezes, um trecho. As de "Destaques" são as que o Google Notícias pôs no topo.

Tarefa:
1. Junte as manchetes que falam do MESMO fato.
2. Escolha as {n} notícias mais importantes do dia, do Brasil e do mundo. Importância = quantos veículos cobriram + estar nos Destaques + impacto para o leitor brasileiro. Deixe de fora fofoca, celebridade, horóscopo, promoção e notícia só local, a não ser que seja o assunto do dia.
3. Para cada uma, escreva:
   - "titulo": uma manchete curta e clara (até 90 caracteres), sem sensacionalismo;
   - "resumo": 2 ou 3 frases que contam o que aconteceu, para quem não leu nada;
   - "topicos": 2 ou 3 frases curtas com os detalhes que importam (o que vem depois, números, quem disse);
   - "secao": uma de {secoes};
   - "fontes": os números das manchetes usadas (pelo menos uma).
4. "resumao": 2 ou 3 frases com o resumo do dia inteiro.
5. "resumos": para cada seção que tem notícia, 2 ou 3 frases com o resumo do dia só daquela seção.

Regras: só fatos que estão nas manchetes e trechos citados; não invente números, datas, nomes ou falas; tom neutro, sem opinião nem adjetivo de valor; português do Brasil; ordem do mais importante para o menos.

Responda só com JSON: {{"resumao": "...", "resumos": {{"Política": "...", "Mundo": "..."}}, "noticias": [{{"titulo": "...", "resumo": "...", "topicos": ["..."], "secao": "...", "fontes": [1, 2]}}]}}

Manchetes:
{manchetes}"""


def _chave():
    if os.environ.get('DEEPSEEK_API_KEY'):
        return os.environ['DEEPSEEK_API_KEY']
    env = Path.home() / '.env'
    for linha in env.read_text().splitlines() if env.exists() else []:
        if linha.startswith('DEEPSEEK_API_KEY='):
            return linha.split('=', 1)[1].strip().strip('"\'')
    raise RuntimeError('DEEPSEEK_API_KEY is missing')


def baixar(url, timeout=30):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Macintosh) Chrome/120', 'Accept-Encoding': 'gzip'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        dados = r.read()
        return gzip.decompress(dados) if r.headers.get('Content-Encoding') == 'gzip' else dados


def simples(s):
    s = unicodedata.normalize('NFD', s.lower())
    return re.sub(r'\W+', ' ', ''.join(c for c in s if unicodedata.category(c) != 'Mn')).strip()


def _texto(trecho):
    trecho = re.sub(r'<!\[CDATA\[([\s\S]*?)\]\]>', r'\1', trecho or '')
    # some feeds escape their HTML (&lt;p&gt;): unescape first, then drop the tags
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', html.unescape(trecho)))).strip()


def _campo(item, tag):
    m = re.search(rf'<{tag}[^>]*>([\s\S]*?)</{tag}>', item)
    return _texto(m.group(1)) if m else ''


def manchetes(url, veiculo=None):
    """RSS items (a lenient regex parse; Folha's feed is ISO-8859-1)."""
    try:
        bruto = baixar(url)
        enc = re.search(rb'encoding=["\']([\w-]+)', bruto[:200])
        xml = bruto.decode(enc.group(1).decode() if enc else 'utf-8', 'replace')
    except Exception as e:
        print('fonte falhou:', url, e, file=sys.stderr)
        return []
    saida = []
    for it in re.findall(r'<item[\s>]([\s\S]*?)</item>', xml):
        titulo, fonte, link = _campo(it, 'title'), veiculo or _campo(it, 'source'), _campo(it, 'link')
        if fonte and titulo.endswith(f' - {fonte}'):
            titulo = titulo[: -len(fonte) - 3]
        try:
            quando = parsedate_to_datetime(_campo(it, 'pubDate'))
        except Exception:
            continue
        if quando.tzinfo is None:
            quando = quando.replace(tzinfo=timezone.utc)
        # Google's description only repeats the title and the outlet
        trecho = '' if 'news.google.com' in url else _campo(it, 'description')[:300]
        if simples(trecho).startswith(simples(titulo)[:30]):
            trecho = ''
        if titulo and link.startswith('http'):
            saida.append({'titulo': titulo, 'fonte': fonte or '', 'link': link, 'quando': quando, 'trecho': trecho})
    return saida


def coletar():
    desde = datetime.now(timezone.utc) - timedelta(hours=HORAS)
    todas, vistas = [], set()
    for grupo, url, veiculo in FONTES:
        for m in manchetes(url, veiculo):
            chave = simples(m['titulo'])[:80]
            if m['quando'] < desde or chave in vistas:
                continue
            vistas.add(chave)
            todas.append({**m, 'grupo': grupo})
    return todas


def perguntar(prompt):
    corpo = json.dumps({'model': MODEL, 'reasoning_effort': 'low', 'response_format': {'type': 'json_object'},
                        'messages': [{'role': 'user', 'content': prompt}]}).encode()
    req = urllib.request.Request(DEEPSEEK, data=corpo, headers={'Authorization': f'Bearer {_chave()}', 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=300) as r:
        texto = json.load(r)['choices'][0]['message']['content']
    m = re.search(r'\{.*\}', texto or '', re.S)
    return json.loads(m.group(0)) if m else {}


MANUAL = AQUI / 'cache' / 'manual'


def _prompt(lista, n=40):
    numeradas = '\n'.join(f"{k}. [{m['grupo']}] {m['titulo']} ({m['fonte']})" + (f" — {m['trecho']}" if m['trecho'] else '')
                           for k, m in enumerate(lista, 1))
    return PROMPT.format(n=n, secoes=', '.join(SECOES), manchetes=numeradas)


def _lista():
    lista = coletar()[:400]
    if len(lista) < 40:
        sys.exit(f'only {len(lista)} headlines: not summarizing')
    return lista


def montar(lista, r):
    """The package from the editor's answer: every item must cite valid headlines."""
    noticias = []
    for x in r.get('noticias') or []:
        fontes = [lista[k - 1] for k in dict.fromkeys(x.get('fontes') or []) if isinstance(k, int) and 1 <= k <= len(lista)]
        fontes = list({f['fonte']: f for f in reversed(fontes)}.values())[::-1]  # one story per outlet, the first cited
        if not fontes or not x.get('titulo') or not x.get('resumo'):
            continue  # nothing behind it: out
        noticias.append({
            'id': simples(x['titulo'])[:60].replace(' ', '-'),
            'titulo': x['titulo'].strip(), 'resumo': x['resumo'].strip(),
            'topicos': [t.strip() for t in x.get('topicos') or [] if isinstance(t, str) and t.strip()][:3],
            'secao': x.get('secao') if x.get('secao') in SECOES else 'Brasil',
            'fontes': [{'fonte': f['fonte'], 'titulo': f['titulo'], 'link': f['link']} for f in fontes[:4]],
        })
    secoes = {x['secao'] for x in noticias}
    # one resumão per section that has news; a section the editor skipped just shows none
    resumos = {s: v.strip() for s, v in (r.get('resumos') or {}).items() if s in secoes and isinstance(v, str) and v.strip()}
    pacote = {'gerado_em': datetime.now(BRT).strftime('%Y-%m-%dT%H:%M-03:00'), 'resumao': (r.get('resumao') or '').strip(),
              'resumos': resumos, 'noticias': noticias, 'veiculos': sorted({f['fonte'] for x in noticias for f in x['fontes']})}
    SAIDA.parent.mkdir(exist_ok=True)
    SAIDA.write_text(json.dumps(pacote, ensure_ascii=False, separators=(',', ':')))
    print(f'{len(lista)} headlines -> {len(noticias)} news; {SAIDA} ({SAIDA.stat().st_size // 1024} KB)')
    return len(noticias) >= 8


def build():
    lista = _lista()
    return montar(lista, perguntar(_prompt(lista)))


def manual():
    """The headlines (kept, so the numbers in the answer match) and the prompt, for a summary by hand."""
    lista = _lista()
    MANUAL.mkdir(parents=True, exist_ok=True)
    (MANUAL / 'manchetes.json').write_text(json.dumps(lista, ensure_ascii=False, default=str))
    (MANUAL / 'prompt.txt').write_text(_prompt(lista))
    print(f'{len(lista)} headlines; prompt in {MANUAL / "prompt.txt"}; answer in {MANUAL / "resposta.json"}')
    return True


def montar_manual():
    lista = json.loads((MANUAL / 'manchetes.json').read_text())
    return montar(lista, json.loads((MANUAL / 'resposta.json').read_text()))


if __name__ == '__main__':
    comandos = {'build': build, 'manual': manual, 'montar': montar_manual}
    if len(sys.argv) != 2 or sys.argv[1] not in comandos:
        sys.exit(__doc__)
    sys.exit(0 if comandos[sys.argv[1]]() else 1)
