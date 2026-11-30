#!/usr/bin/env python3
"""Measure how two type families were turned from a sans into a monospace.

For Roboto -> Roboto Mono and IBM Plex Sans -> IBM Plex Mono this compares each
character both families encode and records what the designers changed:

  * the cell: advance width, and the vertical proportions that stay put
  * ink width: how wide the mono glyph is, given how wide the sans glyph was
  * stroke weight: vertical stems and horizontal bars, mono relative to sans
  * placement: how the leftover space is split between the side bearings
  * shape: which letters were redrawn rather than refitted (stretch the sans
    glyph onto the mono glyph's ink box and see how much still disagrees)
  * the width of Roboto Mono's H, M, N, U, r, n, h and u at each weight,
    which the build matches outright, where the left side of its c, C, n,
    h and u stands, the depth of its descenders, and its x-height as a
    share of its cap height
  * how every letter and figure of Roboto Mono widens with weight, and how
    much ink an average one carries
  * where Roboto Mono places each ASCII punctuation mark and symbol in the
    cell, and where the ink of every ASCII character balances left to right
  * the slant of each italic, sans against mono
  * Roboto Mono's line metrics: ascent, descent and line gap

The result is written to sources/data/mono-references.json. 56_build_lato_mono.py
reads the fitted model from that file, so the reference fonts themselves are
needed only to run this script. Put them in .cache/mono-references/ or name
another directory with --fonts.
"""
import argparse
import json
import math
import string
from pathlib import Path

import numpy as np
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
PX = 1000  # pixels per em: one pixel is 0.001 em
ORIGIN = (PX//2, PX+PX//4)

# (label, sans file, sans wght or None, mono file, mono wght or None)
PAIRS = [
    ('Roboto Regular', 'roboto-v20-latin-regular.ttf', None, 'RobotoMono-wght.ttf', 400),
    ('Roboto Bold', 'roboto-v20-latin-700.ttf', None, 'RobotoMono-wght.ttf', 700),
    ('IBM Plex Light', 'IBMPlexSans-Light.otf', None, 'IBMPlexMono-Light.otf', None),
    ('IBM Plex Regular', 'IBMPlexSans-Regular.otf', None, 'IBMPlexMono-Regular.otf', None),
    ('IBM Plex Bold', 'IBMPlexSans-Bold.otf', None, 'IBMPlexMono-Bold.otf', None),
]
LETTERS = string.ascii_uppercase+string.ascii_lowercase
DIGITS = string.digits
DOTS = '.,:;\'"!'
OTHER = '?()[]{}/\\|-_+=<>*#%&@$~^'
STRAIGHT = 'HEFLTIhnmulr'  # letters whose strokes are plain verticals and horizontals
# Sans ink widths, in units of the family mean, at which the curves are sampled.
KNOTS = [round(0.1*i, 1) for i in range(1, 23)]
MATCHED, BOX_FONT = 'HMNUrnhu', 'RobotoMono-wght.ttf'  # letters set to Roboto Mono's own width
ALIGNED = 'cCnhu'  # letters whose left side stands where Roboto Mono's does
DESCENDING = 'gjpqy'
# (family, sans italic, mono italic, mono wght or None)
ITALICS = [('Roboto', 'roboto-v20-latin-italic.ttf', 'RobotoMono-Italic-wght.ttf', 400),
           ('IBM Plex', 'IBMPlexSans-Italic.otf', 'IBMPlexMono-Italic.otf', None)]
SKIPPED = 'Iiljftr'  # redrawn or widened by name in the build: kept out of the means and curves


def load(path, weight):
    font = ImageFont.truetype(str(path), PX)
    if weight is not None:
        font.set_variation_by_axes([weight])
    return font


def raster(font, ch, features=None):
    canvas = Image.new('L', (PX*3, PX*2), 0)
    ImageDraw.Draw(canvas).text(ORIGIN, ch, font=font, fill=255, anchor='ls', features=features)
    return np.asarray(canvas) > 127


def runs(ink):
    """Lengths of every horizontal run of ink, one entry per run."""
    padded = np.pad(ink, ((0, 0), (1, 1)))
    edges = np.diff(padded.astype(np.int8), axis=1)
    return (np.nonzero(edges == -1)[1]-np.nonzero(edges == 1)[1])


def stroke(ink):
    """Typical thickness of the upright strokes: the runs of ink crossed by rows
    through the middle of the glyph, taking a low-to-middle one so that a
    crossbar or a join does not count. Pass the transposed image for bars."""
    rows = np.nonzero(ink.any(axis=1))[0]
    if not len(rows):
        return None
    low, high = rows.min(), rows.max()+1
    band = ink[low+(high-low)//5:high-(high-low)//5]
    lengths = runs(band)
    lengths = lengths[lengths < 0.35*PX]
    if not len(lengths):
        return None
    return float(np.percentile(lengths, 40))/PX


def measure(font, ch, features=None):
    ink = raster(font, ch, features)
    ys, xs = np.nonzero(ink)
    if not len(xs):
        return None
    x0, x1, y0, y1 = xs.min(), xs.max()+1, ys.min(), ys.max()+1
    advance = font.getlength(ch, features=features)
    return {
        'advance': advance/PX,
        'ink': (x1-x0)/PX,
        'left': (x0-ORIGIN[0])/PX,
        'right': (advance-(x1-ORIGIN[0]))/PX,
        'top': (ORIGIN[1]-y0)/PX,
        'bottom': (ORIGIN[1]-y1)/PX,
        'height': (y1-y0)/PX,
        'vertical': stroke(ink),
        'horizontal': stroke(ink.T),
        'crop': ink[y0:y1, x0:x1],
    }


def bars(crop):
    """Serif bars on a stem letter: how far the ink reaches past the stem, left
    and right, just under the top and just above the bottom (em)."""
    rows = crop.any(axis=1)
    gaps = np.nonzero(~rows)[0]
    body = crop[gaps.max()+1:] if len(gaps) else crop  # below the dot of i and j
    height = len(body)

    def extent(share):
        xs = np.nonzero(body[min(height-1, int(height*share))])[0]
        return xs.min(), xs.max()+1

    left, right = extent(0.35)  # the bare stem
    result = {'stem': (right-left)/PX}
    for name, share in (('top', 0.02), ('bottom', 0.98)):
        a, b = extent(share)
        result[name] = [round(float(left-a)/PX, 4), round(float(b-right)/PX, 4)]
    return result


def redrawn(sans, mono):
    """Share of the combined shape that disagrees once the sans glyph is
    stretched onto the mono glyph's ink box (0 identical, 1 disjoint)."""
    target = mono['crop']
    image = Image.fromarray(sans['crop'].astype(np.uint8)*255).resize(target.shape[::-1], Image.LANCZOS)
    fitted = np.asarray(image) > 127
    union = np.logical_or(fitted, target).sum()
    return float(np.logical_xor(fitted, target).sum()/union) if union else 0.0


def slant(font):
    """Degrees an italic leans, read off the left stem of H. The angle a font
    declares is not always the angle it is drawn at."""
    ink = raster(font, 'H')
    rows = np.nonzero(ink.any(axis=1))[0]
    high, low = (int(rows.min()+share*np.ptp(rows)) for share in (0.2, 0.8))
    return math.degrees(math.atan((np.nonzero(ink[high])[0].min()-np.nonzero(ink[low])[0].min())/(low-high)))


def mean_ink(font):
    """Ink of an average letter or figure, as a share of the em square."""
    return float(np.mean([raster(font, ch).sum() for ch in LETTERS+DIGITS]))/PX**2


def category(ch):
    if ch in string.ascii_uppercase:
        return 'upper'
    if ch in string.ascii_lowercase:
        return 'lower'
    if ch in DIGITS:
        return 'digit'
    return 'dots' if ch in DOTS else 'other'


def compare(label, sans, mono):
    rows = {}
    for ch in LETTERS+DIGITS+DOTS+OTHER:
        a, b = measure(sans, ch), measure(mono, ch)
        if not a or not b:
            continue
        row = {'category': category(ch), 'redrawn': round(redrawn(a, b), 3)}
        for key in ('advance', 'ink', 'left', 'right', 'top', 'bottom', 'height', 'vertical', 'horizontal'):
            row['sans_'+key], row['mono_'+key] = a[key], b[key]
        if ch in 'Iilj':
            row['mono_bars'] = bars(b['crop'])
        rows[ch] = row
    return rows


def median(values):
    values = [v for v in values if v is not None and np.isfinite(v)]
    return round(float(np.median(values)), 4) if values else None


def ratio(row, key):
    a, b = row['sans_'+key], row['mono_'+key]
    return b/a if a and b else None


def summarize(rows):
    letters = {ch: r for ch, r in rows.items() if r['category'] in ('upper', 'lower')}
    straight = [rows[ch] for ch in STRAIGHT if ch in rows]
    dots = [rows[ch] for ch in '.:' if ch in rows]
    squeeze = {ch: r['mono_ink']/r['sans_ink'] for ch, r in letters.items()}
    # Letters that were squeezed hard, and whether their stems thinned with them.
    squeezed = [ch for ch in 'MWmw' if ch in rows]
    return {
        'cell': median(r['mono_advance'] for r in rows.values()),
        'cap_height': median(ratio(rows[ch], 'height') for ch in 'HEITZ' if ch in rows),
        'x_height': median(ratio(rows[ch], 'height') for ch in 'xzvwu' if ch in rows),
        'ascender': median(ratio(rows[ch], 'height') for ch in 'bdhk' if ch in rows),
        'descender': median(ratio(rows[ch], 'bottom') for ch in 'pqy' if ch in rows),
        'vertical_stroke': median(ratio(r, 'vertical') for r in straight),
        'horizontal_stroke': median(ratio(r, 'horizontal') for r in straight),
        'squeezed_width': {ch: round(squeeze[ch], 3) for ch in squeezed},
        'squeezed_vertical_stroke': {ch: round(ratio(rows[ch], 'vertical'), 3) for ch in squeezed},
        'squeezed_horizontal_stroke': {ch: round(ratio(rows[ch], 'horizontal'), 3) for ch in 'mnhu' if ch in rows},
        'dot_width': median(ratio(r, 'ink') for r in dots),
        'dot_height': median(ratio(r, 'height') for r in dots),
        'widest_ink': round(max(r['mono_ink'] for r in letters.values()), 4),
        'most_redrawn': sorted(letters, key=lambda ch: -letters[ch]['redrawn'])[:12],
        'redrawn': {ch: letters[ch]['redrawn'] for ch in sorted(letters, key=lambda ch: -letters[ch]['redrawn'])[:12]},
    }


def units(rows, skip):
    """A family's own yardsticks: the mean ink width of its capitals, of its
    lowercase and of its figures. Sans widths are read against these, so that
    a family with wide capitals is not mistaken for one with wide letters."""
    def mean(category):
        return float(np.mean([r['sans_ink'] for ch, r in rows.items() if r['category'] == category and ch not in skip]))
    return {'upper': mean('upper'), 'lower': mean('lower'), 'other': mean('digit')}


def width_curve(pairs, skip, group, categories):
    """Mono ink width (em) as a rising function of sans ink width (in units of
    the family's mean for this kind of glyph), pooled over the pairs."""
    points = []
    for rows in pairs.values():
        unit = units(rows, skip)[group]
        points += [(r['sans_ink']/unit, r['mono_ink']) for ch, r in rows.items()
                   if ch not in skip and r['category'] in categories]
    xs = np.array([p[0] for p in points])
    ys = np.array([p[1] for p in points])
    curve = []
    for knot in KNOTS:
        weights = np.exp(-((xs-knot)/0.1)**2)
        if weights.sum() < 1.5:
            continue
        curve.append([knot, float((weights*ys).sum()/weights.sum())])
    for i in range(1, len(curve)):  # never let a wider sans glyph come out narrower
        curve[i][1] = max(curve[i][1], curve[i-1][1])
    return [[k, round(v, 4)] for k, v in curve]


def width_curves(pairs, skip):
    """Capitals, lowercase and everything else are fitted apart: a capital is
    brought much nearer the lowercase width than its sans width suggests.
    Round dots are left out; they are enlarged, not refitted."""
    return {'upper': width_curve(pairs, skip, 'upper', ('upper',)),
            'lower': width_curve(pairs, skip, 'lower', ('lower',)),
            'other': width_curve(pairs, skip, 'other', ('digit', 'other'))}


def placement(pairs, skip):
    """How much of a glyph's off-centre placement survives into the mono cell.

    0 means every glyph is centred; 1 means the leftover space is split in the
    same proportion as the sans side bearings."""
    xs, ys = [], []
    for rows in pairs.values():
        for ch, r in rows.items():
            if ch in skip or r['category'] not in ('upper', 'lower', 'digit'):
                continue
            sans_space, mono_space = r['sans_left']+r['sans_right'], r['mono_left']+r['mono_right']
            if sans_space < 0.04 or mono_space < 0.04:
                continue
            xs.append(r['sans_left']/sans_space-0.5)
            ys.append(r['mono_left']/mono_space-0.5)
    xs, ys = np.array(xs), np.array(ys)
    return round(float((xs*ys).sum()/(xs*xs).sum()), 3)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--fonts', type=Path, default=ROOT/'.cache/mono-references')
    ap.add_argument('--output', type=Path, default=ROOT/'sources/data/mono-references.json')
    args = ap.parse_args()

    pairs, summaries = {}, {}
    for label, sans, sans_weight, mono, mono_weight in PAIRS:
        rows = compare(label, load(args.fonts/sans, sans_weight), load(args.fonts/mono, mono_weight))
        pairs[label], summaries[label] = rows, summarize(rows)
        print(label, json.dumps(summaries[label]), flush=True)

    regular = {label: rows for label, rows in pairs.items() if 'Regular' in label}
    # The stem letters are redrawn and f, t and r widened by name in the
    # build, so they stay out of the general curves.
    skip = set(SKIPPED)
    redrawn = {ch for rows in regular.values() for ch, r in rows.items()
               if r['category'] in ('upper', 'lower') and r['redrawn'] > 0.4}
    model = {
        'cell': median(s['cell'] for s in summaries.values()),
        'ink_width': width_curves(regular, skip),
        'placement': placement(regular, skip),
        'vertical_stroke': median(s['vertical_stroke'] for s in summaries.values()),
        'horizontal_stroke': median(s['horizontal_stroke'] for s in summaries.values()),
        # M, W, m and w: how far they were squeezed, and how much thinner their
        # stems came out. Stems thin far less than the letter narrows.
        'squeezed_width': median(v for s in summaries.values() for v in s['squeezed_width'].values()),
        'squeezed_vertical_stroke': median(v for s in summaries.values() for v in s['squeezed_vertical_stroke'].values()),
        'widest_ink': median(s['widest_ink'] for label, s in summaries.items() if 'Regular' in label),
        'dot_scale': median(s['dot_width'] for s in summaries.values()),
        'redrawn': sorted(redrawn),
        # Reach of the serif bars past the stem: [left, right] at top and bottom.
        'bars': {ch: {edge: [median(rows[ch]['mono_bars'][edge][side] for rows in regular.values())
                             for side in (0, 1)] for edge in ('top', 'bottom')} for ch in 'Iilj'},
        'named_ink_width': {ch: median(rows[ch]['mono_ink'] for rows in regular.values() if ch in rows)
                            for ch in 'Iilj1frt'},
        # Letters the build sets to Roboto Mono's own width, weight by weight:
        # [weight, ink width in em]. H, M, N and U stand on two stems and
        # reach the edges of the box (Roboto Mono draws all four to one
        # width); r is here so that it is widened no more than Roboto Mono's.
        'matched_widths': {ch: [[weight, round(measure(load(args.fonts/BOX_FONT, weight), ch)['ink'], 4)]
                                for weight in range(100, 800, 100)] for ch in MATCHED},
        # Where the ink of some letters begins in Roboto Mono, weight by weight:
        # [weight, left edge in em from the origin]. The build sets these by
        # their left side, not by where their ink balances: c and C, whose
        # open side makes them balance elsewhere than Roboto Mono's, and
        # the lowercase letters it matches in width.
        'left_edges': {ch: [[weight, round(measure(load(args.fonts/BOX_FONT, weight), ch)['left'], 4)]
                            for weight in range(100, 800, 100)] for ch in ALIGNED},
        # Roboto Mono's x-height as a share of its cap height: [weight, top of x / top of H].
        'x_height': [[weight, round(measure(load(args.fonts/BOX_FONT, weight), 'x')['top']
                                    / measure(load(args.fonts/BOX_FONT, weight), 'H')['top'], 4)]
                     for weight in range(100, 800, 100)],
        # How high the hook of Roboto Mono's f reaches (em): above its ascenders.
        'f_height': [[weight, round(measure(load(args.fonts/BOX_FONT, weight), 'f')['top'], 4)]
                     for weight in range(100, 800, 100)],
        # How far Roboto Mono's deepest descender reaches below the baseline (em).
        'descender': [[weight, round(max(-measure(load(args.fonts/BOX_FONT, weight), ch)['bottom'] for ch in DESCENDING), 4)]
                      for weight in range(100, 800, 100)],
    }
    # How each letter and figure of Roboto Mono changes width with weight,
    # relative to Regular: [weight, ink width / ink width at 400]. Letters
    # widen by 6-7% from Regular to Bold, some by 12%, and narrow towards Thin.
    # Also per kind (the median), for glyphs with no ASCII counterpart, and
    # for the widest letter of each weight.
    weights = list(range(100, 800, 100))
    inks = {ch: [measure(load(args.fonts/BOX_FONT, weight), ch)['ink'] for weight in weights] for ch in LETTERS+DIGITS}

    def growth(values):
        return [[weight, round(float(value/values[weights.index(400)]), 4)] for weight, value in zip(weights, values)]

    model['weight_growth'] = {
        'glyphs': {ch: growth(values) for ch, values in inks.items()},
        'kinds': {kind: growth(np.median([np.array(inks[ch])/inks[ch][weights.index(400)] for ch in members], axis=0))
                  for kind, members in (('upper', string.ascii_uppercase), ('lower', string.ascii_lowercase), ('other', DIGITS))},
        'widest': growth(np.max([inks[ch] for ch in LETTERS], axis=0)),
    }
    # How heavy Roboto Mono is, weight by weight: the ink of an average letter
    # or figure, as a share of the em square. [weight, ink].
    model['ink'] = [[weight, round(mean_ink(load(args.fonts/BOX_FONT, weight)), 5)] for weight in weights]
    # Where Roboto Mono puts each ASCII symbol in the cell, weight by weight:
    # [weight, left, right, bottom, top] of the ink, in em from the origin.
    model['symbol_boxes'] = {}
    for weight in range(100, 800, 100):
        font = load(args.fonts/BOX_FONT, weight)
        for ch in string.punctuation:
            m = measure(font, ch)
            model['symbol_boxes'].setdefault(ch, []).append(
                [weight]+[round(v, 4) for v in (m['left'], m['advance']-m['right'], m['bottom'], m['top'])])
    # Where the ink of each printable ASCII character balances, left to right,
    # in Roboto Mono: [weight, em from the origin].
    model['centre_of_mass'] = {}
    for weight in range(100, 800, 100):
        font = load(args.fonts/BOX_FONT, weight)
        for code in range(0x21, 0x7F):
            columns = np.nonzero(raster(font, chr(code)))[1]
            model['centre_of_mass'].setdefault(chr(code), []).append(
                [weight, round(float((columns.mean()+0.5-ORIGIN[0])/PX), 4)])
    # Roboto Mono's line metrics, in em: the same in hhea, OS/2 typo and OS/2
    # win, and at every weight. The build gives the mono the same.
    reference = TTFont(args.fonts/BOX_FONT)
    model['line'] = {'ascent': round(reference['hhea'].ascent/reference['head'].unitsPerEm, 4),
                     'descent': round(-reference['hhea'].descent/reference['head'].unitsPerEm, 4),
                     'gap': round(reference['hhea'].lineGap/reference['head'].unitsPerEm, 4)}
    assert (reference['OS/2'].sTypoAscender, reference['OS/2'].sTypoDescender, reference['OS/2'].sTypoLineGap) \
        == (reference['hhea'].ascent, reference['hhea'].descent, reference['hhea'].lineGap)
    assert (reference['OS/2'].usWinAscent, -reference['OS/2'].usWinDescent) == (reference['hhea'].ascent, reference['hhea'].descent)
    # Whether the mono italic leans less than the sans: [sans, mono] in degrees.
    # Recorded for the record; the build keeps Lato's own angle (see README).
    model['italic_slant'] = {family: [round(slant(load(args.fonts/sans, None)), 2), round(slant(load(args.fonts/mono, weight)), 2)]
                             for family, sans, mono, weight in ITALICS
                             if (args.fonts/sans).exists() and (args.fonts/mono).exists()}
    print('model', json.dumps(model, indent=1))
    for rows in pairs.values():
        for row in rows.values():
            for key, value in row.items():
                if isinstance(value, dict):
                    value['stem'] = round(value['stem'], 4)
                if isinstance(value, float):
                    row[key] = round(value, 4)
    args.output.write_text(json.dumps({'model': model, 'summaries': summaries, 'pairs': pairs}, indent=1)+'\n')
    print('Wrote', args.output)


if __name__ == '__main__':
    main()
