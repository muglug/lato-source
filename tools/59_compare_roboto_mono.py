#!/usr/bin/env python3
"""Lay Lato26 Mono over Roboto Mono, character by character, as they are.

Each printable ASCII character is drawn at the same size from the same origin
and nothing is scaled or shifted to fit. The uprights share a 0.6 em cell;
Roboto Mono Italic is set on 0.587 em and slants 10 degrees to Lato's 7.
The difference is the share of the combined ink the two do not have in
common: 0 for identical outlines, 1 for no overlap at all.

Writes output/lato-mono/roboto-mono-<style>.png, most different first: red is
Lato26 Mono alone, blue Roboto Mono alone, dark where they agree. With
--order codepoint the sheet is roboto-mono-<style>-ascii.png and runs in code
point order, sixteen to a row from U+0020, so that each row is one column of
the ASCII table. Needs
RobotoMono-wght.ttf, and RobotoMono-Italic-wght.ttf for --italic, in
.cache/mono-references/ (see 55_measure_mono_references.py).
"""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
PX = 1000  # pixels per em
CELL, TOP, BOTTOM = 0.6, 1.05, 0.30  # the patch compared, in em: one cell, ascender to descender
SIDE = 0.1  # and this much either side of it, for italics that lean out of the cell
WEIGHTS = {'Thin': 200, 'Light': 300, 'Regular': 400, 'Medium': 500, 'Semibold': 600, 'Bold': 700}  # Lato26's own values
ASCII = ''.join(chr(code) for code in range(0x21, 0x7F))


def patch(font, ch):
    """The cell of one character as a boolean image."""
    image = Image.new('L', (round((CELL+2*SIDE)*PX), round((TOP+BOTTOM)*PX)), 0)
    ImageDraw.Draw(image).text((round(SIDE*PX), round(TOP*PX)), ch, font=font, fill=255, anchor='ls')
    return np.asarray(image) > 127


def extent(ink):
    """(left, right, bottom, top) of the ink, in em from the origin."""
    ys, xs = np.nonzero(ink)
    return xs.min()/PX-SIDE, (xs.max()+1)/PX-SIDE, TOP-(ys.max()+1)/PX, TOP-ys.min()/PX


def overlay(ours, theirs):
    image = np.full(ours.shape+(3,), 255, np.uint8)
    image[ours & ~theirs] = (230, 60, 60)
    image[theirs & ~ours] = (50, 110, 230)
    image[ours & theirs] = (40, 40, 40)
    return Image.fromarray(image)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--weight', choices=list(WEIGHTS), default='Regular')
    ap.add_argument('--italic', action='store_true')
    ap.add_argument('--order', choices=['difference', 'codepoint'], default='difference',
                    help='how the sheet is ordered: most different first, or as in the ASCII table')
    ap.add_argument('--roboto', type=Path, help='Roboto Mono variable font; default: the one in .cache/mono-references/')
    args = ap.parse_args()
    style = (('Italic' if args.weight == 'Regular' else args.weight+'Italic') if args.italic else args.weight)
    roboto = args.roboto or ROOT/f'.cache/mono-references/RobotoMono-{"Italic-" if args.italic else ""}wght.ttf'
    ours = ImageFont.truetype(str(ROOT/f'build/Lato26-Mono/TTF/Lato26Mono-{style}.ttf'), PX)
    theirs = ImageFont.truetype(str(roboto), PX)
    theirs.set_variation_by_axes([WEIGHTS[args.weight]])
    assert round(ours.getlength('n')) == round(CELL*PX)
    cells = ours.getlength('n')/PX, theirs.getlength('n')/PX  # Roboto Mono Italic is set a little narrower

    rows = []
    for ch in ASCII:
        a, b = patch(ours, ch), patch(theirs, ch)
        union = (a | b).sum()
        rows.append((float((a ^ b).sum()/union), ch, extent(a), extent(b), float(a.sum()/b.sum()), overlay(a, b)))
    rows.sort(key=lambda row: -row[0])

    print(f'Lato26 Mono {style} against Roboto Mono {style}; widths, heights and ink are Lato26 Mono relative to Roboto Mono')
    print(f'cells {cells[0]:.3f} and {cells[1]:.3f} em, both drawn from the same origin')
    print('rank ch  difference  ink width  ink height  ink area   left edge  top edge (em)')
    for rank, (difference, ch, a, b, area, _) in enumerate(rows, 1):
        print(f'{rank:>4}  {ch}   {difference:>8.3f}   {(a[1]-a[0])/(b[1]-b[0]):>8.2f}   {(a[3]-a[2])/(b[3]-b[2]):>8.2f}  '
              f'{area:>8.2f}   {a[0]-b[0]:>+8.3f}  {a[3]-b[3]:>+8.3f}')
    groups = {'capitals': str.isupper, 'lowercase': str.islower, 'figures': str.isdigit,
              'punctuation and symbols': lambda ch: not ch.isalnum()}
    for name, member in groups.items():
        values = [row[0] for row in rows if member(row[1])]
        print(f'mean difference, {name}: {np.mean(values):.3f}')
    print(f'mean difference, all {len(rows)}: {np.mean([row[0] for row in rows]):.3f}')

    columns, scale, gap = 16, 0.16, 34
    width, height = round((CELL+2*SIDE)*PX*scale), round((TOP+BOTTOM)*PX*scale)
    # Where each character goes: in order of difference, or at its place in the ASCII table.
    places = {row[1]: i for i, row in enumerate(rows)} if args.order == 'difference' else {ch: ord(ch)-0x20 for ch in ASCII}
    sheet = Image.new('RGB', (columns*(width+12)+12, -(-(max(places.values())+1)//columns)*(height+gap)+12), 'white')
    draw = ImageDraw.Draw(sheet)
    label = ImageFont.truetype(str(ROOT/'build/Lato26-Desktop/Lato26/TTF/Lato26-Regular.ttf'), 15)
    for difference, ch, _, _, _, image in rows:
        i = places[ch]
        x, y = 12+(i % columns)*(width+12), 12+(i//columns)*(height+gap)
        sheet.paste(image.resize((width, height), Image.LANCZOS), (x, y))
        draw.rectangle([x, y, x+width-1, y+height-1], outline=(215, 215, 215))
        draw.text((x+width//2, y+height+18), f'{difference:.2f}', font=label, fill=(90, 90, 90), anchor='ms')
    output = ROOT/f'output/lato-mono/roboto-mono-{style.lower()}{"-ascii" if args.order == "codepoint" else ""}.png'
    sheet.save(output)
    print('Wrote', output)


if __name__ == '__main__':
    main()
