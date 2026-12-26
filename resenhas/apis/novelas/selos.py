"""The novelas' badges: the novela's picture, or its initials when there is none.

Each novela of grade.json with a picture in resenhas/marcas/novelas/imagens/<slug>.jpg
(its logo or a promo photo; where it came from is "image" in grade.json) gets it as a
rounded square with a white sticker border: a logo whole over a blurred copy of itself,
a photo ("image_fit": "cover") cropped to fill. The others get a badge in their own color:
a rounded square with a soft gradient, the initials in the family's italic (Exo 2) and a
small TV antenna on top. Plus a link preview (1200x630) with the badge and the name, for
its page on the site.

  python3 selos.py            -> every novela of grade.json
  python3 selos.py reis       -> only the ones named (slug)

Output:
  resenhas/marcas/novelas/assets/novelas/selos/<slug>.png  (the app, 256 px)
  sites/marca/novelas/selos/<slug>.png                    (the site, 256 px)
  sites/marca/novelas/selos/og-<slug>.png                 (the link preview, 1200x630)
  resenhas/marcas/novelas/selos/folha.png                 (all of them, on light and dark, to review)

Run again when a novela is added to grade.json, changes color or gets a new picture. Sibling of
resenhas/scripts/logos.py (the edition's logo and icons).
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

HERE = Path(__file__).parent
ROOT = HERE.resolve().parents[2]
LINEUP = HERE / 'grade.json'
APP = ROOT / 'resenhas/marcas/novelas/assets/novelas/selos'
SITE = ROOT / 'sites/marca/novelas/selos'
SHEET = ROOT / 'resenhas/marcas/novelas/selos/folha.png'
PICTURES = ROOT / 'resenhas/marcas/novelas/imagens'
FONT = ROOT / 'resenhas/marcas/novelas/identidade/exo2-italic.ttf'
TEXT_FONT = ROOT / 'app-flutter/assets/fontes/BricolageGrotesque-800.ttf'
SIDE = 256
SCALE = 4  # drawn at 4x, then reduced: smooth edges
WHITE, NAVY = (255, 255, 255), (11, 16, 32)
MINOR = {'a', 'o', 'as', 'os', 'de', 'do', 'da', 'dos', 'das', 'e', 'em', 'que', 'na', 'no'}


def _rgb(hexa: str) -> tuple:
    hexa = hexa.lstrip('#')
    return tuple(int(hexa[i:i + 2], 16) for i in (0, 2, 4))


def initials(name: str) -> str:
    """'Quem Ama Cuida' -> 'QAC', 'A Nobreza do Amor' -> 'NA', 'Reis' -> 'Re', 'Avenida Brasil 2' -> 'AB2'."""
    words = [w for w in name.replace('–', ' ').split() if w.lower() not in MINOR]
    if len(words) == 1:
        return words[0][:2]
    return ''.join(w[0].upper() if not w.isdigit() else w for w in words)[:3]


def _mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def _font(size, path=FONT):
    f = ImageFont.truetype(str(path), size)
    try:
        f.set_variation_by_axes([900])  # Exo 2 is a variable font: the black weight, as the logo
    except Exception:
        pass
    return f


def picture_badge(n: dict, path: Path, side: int) -> Image.Image:
    """The novela's picture in the badge's rounded square, with the white sticker border."""
    k = side * SCALE
    pad, r, border = int(k * .04), int(k * .22), int(k * .035)
    inner = k - 2 * (pad + border)
    pic = Image.open(path).convert('RGB')
    cover = ImageOps.fit(pic, (inner, inner), Image.LANCZOS, centering=(.5, .3))
    if n.get('image_fit') == 'cover':
        fill = cover
    else:  # a logo: whole, over a darker blurred copy of itself
        fill = ImageEnhance.Brightness(cover.filter(ImageFilter.GaussianBlur(inner * .06))).enhance(.55)
        whole = ImageOps.contain(pic, (inner, inner), Image.LANCZOS)
        fill.paste(whole, ((inner - whole.width) // 2, (inner - whole.height) // 2))
    img = Image.new('RGBA', (k, k), (0, 0, 0, 0))
    ImageDraw.Draw(img).rounded_rectangle((pad, pad, k - pad, k - pad), radius=r, fill=WHITE)
    mask = Image.new('L', (inner, inner), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, inner, inner), radius=r - border, fill=255)
    img.paste(fill, (pad + border, pad + border), mask)
    return img.resize((side, side), Image.LANCZOS)


def badge(n: dict, side: int = SIDE) -> Image.Image:
    path = PICTURES / f"{n['slug']}.jpg"
    if path.exists():
        return picture_badge(n, path, side)
    k = side * SCALE
    color = _rgb(n['color'])
    img = Image.new('RGBA', (k, k), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pad, r = int(k * .06), int(k * .26)
    # the antenna on top (the TV of the logo), behind the body
    top = pad + int(k * .14)
    cx = k // 2
    for dx in (-1, 1):
        d.line((cx, top + int(k * .04), cx + dx * int(k * .16), pad + int(k * .02)), fill=WHITE, width=int(k * .07))
        d.line((cx, top + int(k * .04), cx + dx * int(k * .16), pad + int(k * .02)), fill=NAVY, width=int(k * .035))
    for dx in (-1, 1):
        x, y, rr = cx + dx * int(k * .16), pad + int(k * .02), int(k * .045)
        d.ellipse((x - rr - k * .02, y - rr - k * .02, x + rr + k * .02, y + rr + k * .02), fill=WHITE)
        d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=color)
    # the white sticker border and the body in the novela color, lighter at the top
    box = (pad, top, k - pad, k - pad)
    d.rounded_rectangle(box, radius=r, fill=WHITE)
    inner = (box[0] + int(k * .035), box[1] + int(k * .035), box[2] - int(k * .035), box[3] - int(k * .035))
    grad = Image.new('RGBA', (k, k))
    gd = ImageDraw.Draw(grad)
    light, deep = _mix(color, WHITE, .22), _mix(color, NAVY, .22)
    for y in range(inner[1], inner[3] + 1):
        gd.line((0, y, k, y), fill=_mix(light, deep, (y - inner[1]) / (inner[3] - inner[1])) + (255,))
    mask = Image.new('L', (k, k), 0)
    ImageDraw.Draw(mask).rounded_rectangle(inner, radius=r - int(k * .035), fill=255)
    img.paste(grad, (0, 0), mask)
    # the initials, in white with a soft navy shadow
    text = initials(n['name'])
    size = int(k * (.42 if len(text) <= 2 else .33))
    f = _font(size)
    w = d.textbbox((0, 0), text, font=f)
    tx = (inner[0] + inner[2]) / 2 - (w[0] + w[2]) / 2
    ty = (inner[1] + inner[3]) / 2 - (w[1] + w[3]) / 2
    shadow = Image.new('RGBA', (k, k), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).text((tx + k * .012, ty + k * .02), text, font=f, fill=NAVY + (120,))
    img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(k * .012)))
    ImageDraw.Draw(img).text((tx, ty), text, font=f, fill=WHITE)
    return img.resize((side, side), Image.LANCZOS)


def preview(n: dict) -> Image.Image:
    """Link preview: the badge on the left and the name, on the navy background."""
    w, h = 1200, 630
    img = Image.new('RGBA', (w, h), NAVY + (255,))
    d = ImageDraw.Draw(img)
    color = _rgb(n['color'])
    for x in range(w):  # a glow of the novela color from the left
        t = max(0, 1 - x / (w * .8))
        d.line((x, 0, x, h), fill=_mix(NAVY, color, .35 * t) + (255,))
    b = badge(n, 360)
    img.alpha_composite(b, (90, (h - 360) // 2))
    name = n['name']
    size = 92 if len(name) <= 16 else 70
    f = ImageFont.truetype(str(TEXT_FONT), size)
    words, lines, line = name.split(), [], ''
    for word in words:  # wraps at ~640 px
        test = f'{line} {word}'.strip()
        if d.textlength(test, font=f) > 640 and line:
            lines.append(line)
            line = word
        else:
            line = test
    lines.append(line)
    small = ImageFont.truetype(str(TEXT_FONT), 38)
    block = len(lines) * size * 1.1 + 70
    y = (h - block) / 2
    d.text((500, y), f"{n['network']} · {n['slot']}", font=small, fill=_mix(color, WHITE, .55))
    y += 64
    for l in lines:
        d.text((500, y), l, font=f, fill=WHITE)
        y += size * 1.1
    d.text((500, h - 78), 'Resenha Novelas · o resumo do dia', font=ImageFont.truetype(str(TEXT_FONT), 30),
           fill=(167, 178, 206))
    return img.convert('RGB')


def sheet(novelas: list[dict]) -> Image.Image:
    cols, cell = 6, 150
    rows = (len(novelas) + cols - 1) // cols
    out = Image.new('RGB', (cols * cell, rows * cell * 2), (243, 245, 250))
    ImageDraw.Draw(out).rectangle((0, rows * cell, cols * cell, rows * cell * 2), fill=NAVY)
    for i, n in enumerate(novelas):
        b = badge(n, 120)
        for half in (0, 1):
            out.paste(b, ((i % cols) * cell + 15, half * rows * cell + (i // cols) * cell + 15), b)
    return out


def main():
    novelas = json.loads(LINEUP.read_text())['telenovelas']
    names = set(sys.argv[1:])
    APP.mkdir(parents=True, exist_ok=True)
    SITE.mkdir(parents=True, exist_ok=True)
    SHEET.parent.mkdir(parents=True, exist_ok=True)
    for n in novelas:
        if names and n['slug'] not in names:
            continue
        b = badge(n)
        b.save(APP / f"{n['slug']}.png", optimize=True)
        b.save(SITE / f"{n['slug']}.png", optimize=True)
        preview(n).save(SITE / f"og-{n['slug']}.png", optimize=True)
        print('ok:', n['slug'], initials(n['name']))
    sheet(novelas).save(SHEET, optimize=True)


if __name__ == '__main__':
    main()
