#!/usr/bin/env python3
"""Model where UILabel and SwiftUI Text put each glyph of a line, without a simulator.

The rule was measured in the iOS 27.2 simulator with the GlassTitle app: a
glyph origin is the line start plus the shaped position, moved down to a whole
device pixel from 36 px per em up, and to half a pixel at 30 and 33 px per em.

  snap_model.py                      # which line-initial letters sit near a pixel edge
  snap_model.py --text some-channel  # the steps and gaps of one line
  snap_model.py --font other.ttf --points 15 --scale 3
  snap_model.py --check              # the model against what the simulator drew
"""
import argparse
import math
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[2]
BLACK = ROOT/'build/Lato26-Desktop/Lato26/TTF/Lato26-Black.ttf'
#: What the simulator drew in Lato26 Black with ss09 at 15 pt, 3x: the distance
#: in pixels from each glyph to the next. The key is the advances of b, c and
#: n, which tell the four states of the font apart: upstream's advances, b and
#: p widened, then c, d, q and z, then h, n and u.
MEASURED = {
    (1150, 973, 1140): {'blog-slack-eng-review': [25, 14, 26, 24, 17, 20, 13, 24, 22, 24, 17, 24, 26, 24, 17, 16, 24, 24, 12, 25]},
    (1156, 973, 1140): {'blog-slack-eng-review': [26, 13, 26, 24, 17, 20, 14, 23, 22, 24, 17, 24, 26, 24, 17, 17, 23, 24, 12, 25]},
    (1156, 978, 1140): {'blog-slack-eng-review': [26, 13, 26, 24, 17, 20, 14, 23, 22, 24, 17, 24, 26, 24, 17, 17, 23, 25, 12, 24],
                        'clog-dance': [22, 13, 26, 24, 17, 26, 23, 26, 21],
                        'dog-walkers': [26, 26, 24, 17, 36, 23, 13, 24, 25, 17],
                        'quiz-club': [26, 25, 12, 21, 17, 22, 13, 26],
                        'zoo-keepers': [20, 26, 26, 17, 24, 25, 24, 26, 24, 17]},
    (1156, 978, 1156): {'blog-slack-eng-review': [26, 13, 26, 24, 17, 20, 14, 23, 22, 24, 17, 24, 26, 24, 17, 17, 24, 24, 12, 24],
                        'hound-unbound': [26, 26, 26, 26, 26, 17, 26, 26, 26, 26, 26, 26],
                        'minimum-noun': [38, 12, 26, 12, 38, 26, 38, 17, 26, 26, 26]},
}
FIRST = 'abcdefghijklmnopqrstuvwxyz0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'
SECOND = 'abcdefghijklmnopqrstuvwxyz0123456789-_'


class Model:
    def __init__(self, path, px_per_em, features):
        self.tt = TTFont(path)
        self.upm = self.tt['head'].unitsPerEm
        self.px = px_per_em/self.upm
        self.step = 1 if px_per_em > 34.5 else .5
        self.font = hb.Font(hb.Face(Path(path).read_bytes()))
        self.features = {tag: True for tag in features}
        self.glyphs = self.tt.getGlyphSet()
        self.profiles = {}

    def shape(self, text):
        """Glyph names and their origins in font units, plus the line's end."""
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.font, buf, self.features)
        names, origins, x = [], [], 0
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            names.append(self.font.glyph_to_string(info.codepoint))
            origins.append(x+pos.x_offset)
            x += pos.x_advance
        return names, origins+[x]

    def snap(self, units, start=0):
        return math.floor((start+units*self.px)/self.step+1e-9)*self.step

    def profile(self, name):
        """The leftmost and rightmost ink of a glyph in each 10-unit row."""
        if name not in self.profiles:
            pen = RowPen(self.glyphs)
            self.glyphs[name].draw(pen)
            self.profiles[name] = pen.rows
        return self.profiles[name]

    def gap(self, left, right, step):
        """The narrowest white between two glyphs whose origins are `step` units apart.

        The tailed l counts from its stem, as the app's table does.
        """
        a = self.profile('l' if left == 'l.ss09' else left)
        b = self.profile(right)
        shared = a.keys() & b.keys()
        return min(step+b[row][0]-a[row][1] for row in shared) if shared else None


class RowPen(BasePen):
    ROW = 10

    def __init__(self, glyphs):
        super().__init__(glyphs)
        self.rows = {}

    def _moveTo(self, pt):
        self.start = pt

    def _closePath(self):
        # The pen protocol leaves the last edge of a contour implicit.
        if self._getCurrentPoint() != self.start:
            self.lineTo(self.start)

    def _lineTo(self, pt):
        (x0, y0), (x1, y1) = self._getCurrentPoint(), pt
        count = max(1, int(max(abs(x1-x0), abs(y1-y0))//2))
        for i in range(count+1):
            t = i/count
            x, row = x0+(x1-x0)*t, int((y0+(y1-y0)*t)//self.ROW)
            low, high = self.rows.get(row, (x, x))
            self.rows[row] = (min(low, x), max(high, x))

    def _qCurveToOne(self, mid, end):
        start = self._getCurrentPoint()
        for i in range(1, 17):
            t = i/16
            self.lineTo(tuple((1-t)**2*a+2*t*(1-t)*b+t*t*c for a, b, c in zip(start, mid, end)))

    def _curveToOne(self, one, two, end):
        start = self._getCurrentPoint()
        for i in range(1, 17):
            t = i/16
            self.lineTo(tuple((1-t)**3*a+3*t*(1-t)**2*b+3*t*t*(1-t)*c+t**3*d
                              for a, b, c, d in zip(start, one, two, end)))


def line(model, text, start):
    names, origins = model.shape(text)
    drawn = [model.snap(x, start) for x in origins[:-1]]
    print(f'{"pair":<22}{"ideal step":>11}{"drawn":>7}{"moved":>8}{"ideal gap":>11}{"drawn":>7}')
    for i in range(1, len(names)):
        units = origins[i]-origins[i-1]
        ideal = units*model.px
        step = drawn[i]-drawn[i-1]
        gap = model.gap(names[i-1], names[i], units)
        gaps = '' if gap is None else f'{gap*model.px:>11.2f}{gap*model.px+step-ideal:>7.2f}'
        print(f'{names[i-1]+" "+names[i]:<22}{ideal:>11.2f}{step:>7g}{step-ideal:>+8.2f}{gaps}')


def edges(model, near):
    """Line-initial letters: how far the second glyph falls from where it should be."""
    unit = model.step/model.px
    print(f'One {"" if model.step == 1 else "half "}pixel is {unit:.2f} units. '
          f'"Lost" is how far the second glyph is drawn to the left of its ideal place.')
    print(f'{"":<6}{"advance":>8}{"px":>8}{"lost":>6}{"to next":>9}  with a second letter')
    rows = []
    for ch in FIRST:
        names, origins = model.shape(ch)
        if len(names) != 1:
            continue
        advance = origins[1]
        lost = lambda units: units*model.px-model.snap(units)
        seconds = {}
        for other in SECOND:
            _, pair = model.shape(ch+other)
            seconds[other] = lost(pair[1])
        worst = max(seconds, key=seconds.get)
        kerned = ''.join(o for o in SECOND if model.shape(ch+o)[1][1] != advance)
        rows.append((lost(advance), ch, names[0], advance, seconds, worst, kerned))
    for own, ch, name, advance, seconds, worst, kerned in sorted(rows, reverse=True):
        to_next = (math.floor(advance/unit)+1)*unit-advance
        flag = '*' if own >= model.step*near else ' '
        fragile = [o for o, v in seconds.items() if v >= model.step*near and own < model.step*near]
        note = f'worst {ch}{worst} {seconds[worst]:.2f}'
        if fragile:
            note += f'; kerning tips over: {"".join(fragile)}'
        print(f'{flag}{ch:<5}{advance:>8g}{advance*model.px:>8.2f}{own:>6.2f}{to_next:>9.1f}  {note}')
    print(f'* loses at least {near:.0%} of a step whatever follows, unless kerning opens the pair.')


def squeezed(model, count, least):
    """Line-initial pairs by the share of their white that the snapping takes.

    Pairs designed to nearly touch, such as two diagonals, are left out: a
    share of almost nothing says little.
    """
    rows = []
    for a in FIRST:
        for b in SECOND:
            names, origins = model.shape(a+b)
            if len(names) != 2:
                continue
            gap = model.gap(names[0], names[1], origins[1])
            if gap is None or gap*model.px < least:
                continue
            lost = origins[1]*model.px-model.snap(origins[1])
            rows.append((lost/(gap*model.px), a+b, gap*model.px, lost))
    rows.sort(reverse=True)
    print(f'\nLine-initial pairs that lose the largest share of their white, '
          f'of the {len(rows)} with at least {least:g} px of it')
    print(f'{"pair":<6}{"ideal gap":>10}{"drawn":>7}{"lost":>7}')
    for share, pair, gap, lost in rows[:count]:
        print(f'{pair:<6}{gap:>10.2f}{gap-lost:>7.2f}{share:>7.0%}')
    for limit in (.1, .2, .25):
        print(f'{sum(r[0] >= limit for r in rows)} pairs lose {limit:.0%} or more', end='; ')
    print()


def check(font):
    """Compare the model with the simulator's drawing of the MEASURED lines."""
    model = Model(font, 45, ['ss09'])
    state = tuple(model.shape(letter)[1][1] for letter in 'bcn')
    if state not in MEASURED:
        raise SystemExit(f'No measurement for b, c and n advances of {state}')
    for text, measured in MEASURED[state].items():
        names, origins = model.shape(text)
        drawn = [model.snap(x) for x in origins[:-1]]
        steps = [b-a for a, b in zip(drawn, drawn[1:])]
        if steps != measured:
            raise SystemExit(f'{text}\nModel {steps}\nDrawn {measured}')
        print(f'{text}: all {len(steps)} steps match the simulator')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--font', default=BLACK)
    ap.add_argument('--points', type=float, default=15)
    ap.add_argument('--scale', type=float, default=3)
    ap.add_argument('--features', default='ss09', help='comma-separated, empty for none')
    ap.add_argument('--text')
    ap.add_argument('--start', type=float, default=0, help='line start within the pixel, in px')
    ap.add_argument('--near', type=float, default=.75, help='share of a step that counts as near the edge')
    ap.add_argument('--pairs', type=int, default=30, help='how many squeezed pairs to list')
    ap.add_argument('--min-gap', type=float, default=2, help='leave out pairs designed closer than this, in px')
    ap.add_argument('--check', action='store_true', help='compare the model with the simulator measurements')
    args = ap.parse_args()
    if args.check:
        return check(args.font)
    model = Model(args.font, args.points*args.scale, [f for f in args.features.split(',') if f])
    print(f'{Path(args.font).name}, {args.points*args.scale:g} px per em, origins on '
          f'{"whole" if model.step == 1 else "half"} pixels')
    if args.text:
        line(model, args.text, args.start)
    else:
        edges(model, args.near)
        squeezed(model, args.pairs, args.min_gap)


if __name__ == '__main__':
    main()
