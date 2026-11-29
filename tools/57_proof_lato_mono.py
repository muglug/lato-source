#!/usr/bin/env python3
"""Render proof sheets for Lato26 Mono into output/lato-mono/.

  alphabet-<style>.png  Lato26 above Lato26 Mono, the mono rows on a cell grid;
                        the last row shows the mono's one option, ss01: the
                        single-storey g and Lato's plain r
  weights.png           every weight of the mono, upright (and italic if built)
  code.png              a code sample at text sizes
  stems-<style>.png     letters that were squeezed or widened, enlarged, beside
                        the Lato26 original at the same weight
  pairs-regular.png     every printable ASCII character, Lato26 Regular beside
                        Lato26 Mono Regular. Lato26 is shown in the alternate
                        the mono form was made from (the barred I, tailed l,
                        ss09 a and e), so that each pair differs only by the
                        fitting and by what the mono redraws (g, r and 9
                        among them)
  pairs-closeup.png     the same, much enlarged, for the letters given with
                        --closeup (by default those built on a spine or a
                        level diagonal, where widening shows first)

Also refreshes compare.html, the code specimen that sets Lato26 Mono beside
Roboto Mono, Noto Sans Mono and their sans families: its embedded Lato26 Mono
Regular and Italic are replaced with the fonts just built. The rest of the
page, the other families included, is left as it is.
"""
import argparse
import base64
import io
import re
from pathlib import Path

from fontTools.ttLib import TTFont

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
MONO = ROOT/'build/Lato26-Mono/TTF'
SANS = ROOT/'build/Lato26-Desktop/Lato26/TTF'
OUT = ROOT/'output/lato-mono'
INK, GREY, RULE = (25, 25, 25), (120, 120, 120), (222, 228, 240)
ROWS = ['ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz', '0123456789 .,:;!?\'"()[]{}',
        '+-=<>*/\\|_#%&@$~^ Illi1 O0o', 'ÀÉÎÕÜ àéîõü ĳ łľ ïíì ĵ ß æ œ']
CODE = '''def fit(glyph, weight):
    """Squeeze M, widen f; keep the stems."""
    target = curve[glyph.ink_width]
    x = solve(glyph, target, weight)
    return x, target / glyph.width(x)

for name in ("Illi1", "O0o", "mwMW"):
    print(f"{name:<8}|{fit(name, 400)!r:>12}|")
if a != b and c >= d: total += [1, 2, 3][i] * 0.5
'''
OPTION = 'ranger ğŕ'
SQUEEZED = 'MWmw@%HOnoe ftr Iilj lt Jg 69'


def face(directory, family, label, size):
    return ImageFont.truetype(str(directory/f'{family}-{label}.ttf'), size)


def label_font(size=18):
    return face(SANS, 'Lato26', 'Regular', size)


def alphabet(regular, path):
    size, pad, line = 54, 30, 78
    sans, mono = face(SANS, 'Lato26', regular, size), face(MONO, 'Lato26Mono', regular, size)
    cell = mono.getlength('n')
    width = int(pad*2+cell*max(len(r) for r in ROWS))
    image = Image.new('RGB', (width, pad*2+len(ROWS)*(line*2+34)+line+34), 'white')
    draw = ImageDraw.Draw(image)
    y = pad
    for row in ROWS:
        draw.text((pad, y), 'Lato26 '+regular, font=label_font(15), fill=GREY)
        draw.text((pad, y+line), row, font=sans, fill=INK, anchor='ls')
        y += line+10
        for i in range(len(row)+1):
            draw.line([(pad+i*cell, y+12), (pad+i*cell, y+line+16)], fill=RULE)
        draw.text((pad, y), 'Lato26 Mono '+regular, font=label_font(15), fill=GREY)
        draw.text((pad, y+line), row, font=mono, fill=INK, anchor='ls')
        y += line+24
    draw.text((pad, y), 'Lato26 Mono '+regular+', default then ss01 (single-storey g, plain r)', font=label_font(15), fill=GREY)
    draw.text((pad, y+line), OPTION, font=mono, fill=INK, anchor='ls')
    draw.text((pad+cell*(len(OPTION)+2), y+line), OPTION, font=mono, fill=INK, anchor='ls', features=['ss01'])
    image.save(path)


def weights(labels, path):
    size, pad, line = 40, 30, 60
    text = 'Hamburgefonstiv Illi1 mwMW 0123'
    image = Image.new('RGB', (int(pad*2+size*0.6*len(text)+170), pad*2+len(labels)*line), 'white')
    draw = ImageDraw.Draw(image)
    for i, label in enumerate(labels):
        y = pad+i*line+size
        draw.text((pad, y), label, font=label_font(15), fill=GREY, anchor='ls')
        draw.text((pad+170, y), text, font=face(MONO, 'Lato26Mono', label, size), fill=INK, anchor='ls')
    image.save(path)


def code(labels, path):
    pad = 30
    lines = CODE.splitlines()
    blocks = [(label, size) for label in labels for size in (15, 22)]
    height = pad+sum(int(size*1.5)*len(lines)+50 for _, size in blocks)
    image = Image.new('RGB', (1150, height), 'white')
    draw = ImageDraw.Draw(image)
    y = pad
    for label, size in blocks:
        draw.text((pad, y), f'Lato26 Mono {label}, {size} px', font=label_font(15), fill=GREY)
        y += 26
        font = face(MONO, 'Lato26Mono', label, size)
        for text in lines:
            draw.text((pad, y), text, font=font, fill=INK)
            y += int(size*1.5)
        y += 24
    image.save(path)


def stems(labels, path):
    size, pad = 150, 30
    line = int(size*1.25)
    image = Image.new('RGB', (int(pad*2+size*0.6*len(SQUEEZED))+40, pad+len(labels)*(line*2+40)), 'white')
    draw = ImageDraw.Draw(image)
    y = pad
    for label in labels:
        for family, directory in (('Lato26', SANS), ('Lato26Mono', MONO)):
            draw.text((pad, y), f'{family} {label}', font=label_font(15), fill=GREY)
            draw.text((pad, y+line-20), SQUEEZED, font=face(directory, family, label, size), fill=INK, anchor='ls')
            y += line+10
        y += 20
    image.save(path)


# The stylistic sets that turn Lato26's defaults into the forms the mono uses.
# ss09 would also swap the tailed l for its own shorter one, so l goes without.
NEAREST = ['ss05', 'ss09']
NEAREST_FOR = {'l': ['ss05']}


def pairs(text, size, columns, path):
    """Lato26 Regular (left, grey rule under it) beside Lato26 Mono Regular,
    one pair per character, on a shared baseline with each font's x-height
    and the cap height ruled in."""
    sans, mono = face(SANS, 'Lato26', 'Regular', size), face(MONO, 'Lato26Mono', 'Regular', size)
    wide, cell, gap = round(size*1.08), round(size*0.6), round(size*0.14)
    box, line = wide+cell+3*gap, round(size*1.45)
    rows = -(-len(text)//columns)
    image = Image.new('RGB', (columns*box+gap, rows*line+gap), 'white')
    draw = ImageDraw.Draw(image)
    heights = {key: -font.getbbox(ch, anchor='ls')[1] for key, font, ch in
               (('cap', sans, 'H'), ('sans x', sans, 'x'), ('mono x', mono, 'x'))}
    for i, ch in enumerate(text):
        x, y = gap+(i % columns)*box, gap+(i//columns)*line+round(size*1.02)
        features = NEAREST_FOR.get(ch, NEAREST)
        left = x+(wide-sans.getlength(ch, features=features))/2
        for level in (0, heights['cap']):
            draw.line([(x, y-level), (x+wide+gap+cell, y-level)], fill=RULE)
        draw.line([(x, y-heights['sans x']), (x+wide, y-heights['sans x'])], fill=RULE)
        draw.line([(x+wide+gap, y-heights['mono x']), (x+wide+gap+cell, y-heights['mono x'])], fill=RULE)
        draw.text((left, y), ch, font=sans, fill=INK, anchor='ls', features=features)
        draw.text((x+wide+gap, y), ch, font=mono, fill=INK, anchor='ls')
        draw.line([(x, y+round(size*0.33)), (x+wide, y+round(size*0.33))], fill=GREY)
    image.save(path)


def refresh_comparison(path):
    """Embed the current Lato26 Mono Regular and Italic in the comparison page."""
    page = path.read_text()

    def embed(match):
        face = match.group(0)
        if '"Lato specimen"' not in face:
            return face
        # Keep the font's own timestamp, so that an unchanged build leaves the page unchanged.
        font = TTFont(MONO/f'Lato26Mono-{"Italic" if "font-style: italic" in face else "Regular"}.ttf', recalcTimestamp=False)
        font.flavor = 'woff2'
        packed = io.BytesIO()
        font.save(packed)
        data = 'url("data:font/woff2;base64,'+base64.b64encode(packed.getvalue()).decode()+'") format("woff2")'
        return re.sub(r'url\("data:[^"]*"\) format\("[^"]*"\)', lambda _: data, face)

    refreshed, faces = re.subn(r'@font-face\s*\{[^}]*\}', embed, page)
    assert faces and refreshed.count('"Lato specimen"; ') >= 2, 'no Lato26 Mono faces found in the comparison page'
    path.write_text(refreshed)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--closeup', default='aogrsftlijJI69ez', help='letters for the enlarged pairs sheet')
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    built = [p.stem.split('-', 1)[1] for p in sorted(MONO.glob('Lato26Mono-*.ttf'))]
    order = ['Thin', 'Light', 'Regular', 'Medium', 'Semibold', 'Bold']
    upright = [w for w in order if w in built]
    italic = [w for w in (('Italic' if o == 'Regular' else o+'Italic') for o in order) if w in built]
    for style, labels in (('upright', upright), ('italic', italic)):
        if not labels:
            continue
        regular = 'Regular' if style == 'upright' else 'Italic'
        if regular in labels:
            alphabet(regular, OUT/f'alphabet-{style}.png')
        stems([l for l in labels if l.replace('Italic', '') in ('Thin', '', 'Regular', 'Bold')], OUT/f'stems-{style}.png')
    weights(upright+italic, OUT/'weights.png')
    code([l for l in ('Regular', 'Bold', 'Italic') if l in built], OUT/'code.png')
    if 'Regular' in built:
        pairs(''.join(chr(code) for code in range(0x21, 0x7F)), 110, 8, OUT/'pairs-regular.png')
        pairs(args.closeup, 420, 4, OUT/'pairs-closeup.png')
    if (OUT/'compare.html').exists() and {'Regular', 'Italic'} <= set(built):
        refresh_comparison(OUT/'compare.html')
    print('Wrote', OUT)


if __name__ == '__main__':
    main()
