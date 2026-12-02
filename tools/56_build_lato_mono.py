#!/usr/bin/env python3
"""Build Lato26 Mono from the Lato26 variable fonts.

The recipe follows what 55_measure_mono_references.py found in Roboto ->
Roboto Mono and IBM Plex Sans -> IBM Plex Mono (sources/data/mono-references.json):

  * every spacing glyph sits in a 0.6 em cell; cap height and ascenders do
    not change
  * a glyph is refitted to the ink width its sans width maps to, and the space
    left over is split much as its side bearings were
  * a squeezed or widened glyph keeps its stroke weights: the form changes
    width, the strokes do not. Scaling alone would thin the stems of M to two
    thirds and fatten those of f by half. Instead the x coordinates come from
    a heavier (or lighter) point on Lato's weight axis than the y coordinates.
    That point is found per glyph by measuring the stroke thickness of the
    fitted outline itself until it matches the glyph at the weight asked for.
    The horizontal strokes live in the y coordinates and are never touched,
    so the crossbar of f or t keeps its weight and its proportion to the stem
  * a glyph made only of diagonals (W, v, x) takes x and y from the same
    heavier weight: mixing two weights would pull the edges of its strokes
    out of parallel, and it has no horizontal stroke to protect
  * the narrow stem letters are redrawn with serif bars. Lato already has the
    forms: stylistic set ss05 carries a barred capital I and a tailed l. Here
    they are the defaults; l shares the fitted t foot and l, i and j gain
    a left-pointing bar. J has a left-only cap bar and a hook from the single-storey g.
    Those upper bars begin as the crossbar of the fitted t does: a rounded
    lower corner and a top edge that rises to the stem
  * a and e take the revised forms of Lato26's stylistic set ss09
  * g is Lato's double-storey form, as in Google Sans Code, reshaped for
    small sizes: the loop is rounder and the letter wider, and Lato's ear
    is turned upward. Hinting instructions keep its two storeys apart from
    12 to 20 px. The italic g is Lato's as it is
  * r gains a bar at its head and a foot, as in Google Sans Code and IBM
    Plex Mono; the bars are those of i
  * 9 is the 6 turned over; Lato draws it with a smaller bowl
  * Lato's stylistic sets, and the alternates only they reached, are dropped.
    The mono has one set of its own: ss01, Lato's single-storey g and plain r
  * H, M, N and U, the capitals that reach the edges of the box, are set to
    exactly the width Roboto Mono gives them at each weight; so is r, which
    both references widen and IBM Plex Mono much more than Roboto Mono; and
    so are n, h and u, which Lato's proportions left a little wide
  * C, n, h and u stand with their left side where Roboto Mono's is
  * across the weights a letter widens or narrows as the same letter of
    Roboto Mono does, so that the two families keep step from Thin to Bold
  * descenders are drawn down to the depth of Roboto Mono's; Lato's are
    shallower and look tight in a mono
  * the x-height is raised to the share of the cap height it has in Roboto
    Mono (0.743, from Lato's 0.707); cap height and ascenders stay Lato's
  * every printable ASCII character is shifted so that its ink balances,
    left to right, where Roboto Mono's does
  * f takes the foot of the fitted t, turned over, as its hook, and reaches
    as high as Roboto Mono's f; widening had drawn Lato's hook out flat
  * the spine of s is brought back to the weight it has beside its arcs in
    Lato; widening and the taller x-height had made it heavier
  * the stroke under the bowl of a is thickened towards that of g, so that
    hinting does not thin it away at text sizes
  * from Regular up, each weight is fitted from a heavier weight of Lato, so
    that it carries as much ink as Roboto Mono at the weight it is sold as
  * full stops, commas, colons and semicolons are enlarged
  * ASCII punctuation and symbols are centred where Roboto Mono has them, and
    take its size wherever size is form and not the thickness of a stroke
  * kerning and ligatures are removed
  * the line metrics (ascent, descent and line gap) are Roboto Mono's, so
    that the mono can replace it without lines moving

Outlines are computed from the masters of the variable font, so the same code
makes every weight, upright and italic.
"""
import argparse
from collections import ChainMap
from copy import copy, deepcopy
import importlib
import json
import math
import re
import string
import sys
import unicodedata
from typing import NamedTuple, Optional
from array import array
from pathlib import Path

import numpy as np
import pyclipper
from fontTools import subset  # noqa: F401  (adds subset_feature_tags to GSUB/GPOS)
from fontTools.misc.fixedTools import otRound
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otBase, otTables, ttProgram
from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphCoordinates
from fontTools.varLib.instancer import OverlapMode, instantiateVariableFont
from fontTools.varLib.models import normalizeValue, piecewiseLinearMap

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

FAMILY = 'Lato26 Mono'
# The references stop at Bold as well: past it there is no heavier master to
# take the stems of a squeezed M from.
WEIGHTS = {'Thin': 200, 'Light': 300, 'Regular': 400, 'Medium': 500, 'Semibold': 600, 'Bold': 700}
# From Regular up, Lato at a given weight is lighter than Roboto Mono at the
# same weight, so each of these is fitted from a heavier weight of Lato, found
# by --calibrate and kept in SOURCES_FILE. Thin and Light are Lato's own.
CALIBRATED = ('Regular', 'Medium', 'Semibold', 'Bold')
SOURCES_FILE = ROOT/'sources/data/mono-weights.json'
DROPPED_FEATURES = {'kern', 'liga', 'dlig'}
# Lato's stylistic sets and alternate menus are not carried over: the mono
# makes its choices (below) and offers one option of its own.
STYLISTIC = re.compile(r'ss\d\d|salt|aalt')

# Letters redrawn with bars. Each entry names the glyph whose stem contour is
# looked for, and the simple glyphs it is looked for in; composites built on
# them follow. The lists are explicit because the same stem also stands in
# Cyrillic and Greek letters that must not gain a bar.
STEM_LETTERS = [
    # (kind, glyph holding the stem contour, glyphs to redraw)
    ('serif', 'I', ['Iota', 'I-cy', 'Palochka-cy', 'Istroke']),
    ('flag+foot', 'idotless', ['i', 'idotless', 'istroke', 'i-cy']),
    ('flag+hook', 'jdotless', ['j', 'jdotless', 'jdotlessstroke', 'je-cy']),
    ('flag+tail', 'l.ss05', ['l', 'l.ss05', 'lslash.ss05', 'lcaron.ss05']),
    ('flag+tail', 'l.ss09', ['l.ss09', 'lbelt.ss09', 'lcaron.ss09', 'lslash.ss09']),
]
# Lato has no zero that can be told from O, and both references add one. The
# dot is Lato's own full stop, drawn tall, in the middle of the counter.
DOTTED_ZEROS = ['zero', 'zero.lnum_pnum', 'zero.onum_pnum', 'zero.onum_tnum']
# Plain glyphs that take the outline of their alternate in every master, so
# that letters composed on them (Cyrillic Yi on I, l with middle dot on l)
# are redrawn too.
REPLACED = {'I': 'I.ss05', 'l': 'l.ss05'}
# Lato's stylistic sets whose forms are the mono defaults, each with the glyph
# name prefixes it leaves alone:
#   ss05  Lato's barred I and tailed l
#   ss09  Lato26's revised a and e, with everything built on them; not its
#         shorter-tailed l or its fl ligatures: the mono l is the ss05 one;
#         nor its short-barred I: the mono I is redrawn from the ss05 one
DEFAULT_SETS = {'ss05': (), 'ss09': ('l', 'f_', 'I')}
# The one set the mono offers, as (new tag, name): Lato's ss04, its
# single-storey g. The build adds Lato's plain r to it (see add_slab).
OPTIONS = {'ss04': ('ss01', 'Single-storey g and plain r')}
# The default g is Lato's double-storey one, reshaped (see Fitter.open_loop).
STOREYED = 'g'
LINK = 0.85  # Share of the gap between its bowl and its loop that is kept; the loop grows taller by the rest.
DEPTH = 0.88  # Share of the depth of the other descenders that the loop reaches: about as deep as in Lato.
WIDER = 1.1  # How much wider the letter is fitted, so that the taller loop keeps its roundness.
EAR_TURN = 15  # Its ear is Lato's, turned up by this many degrees.
FLUSH = 'Cnhu'  # Letters set with their left side where Roboto Mono's is (MODEL['left_edges']), not balanced.
HINTED = (12, 21)  # The sizes, in pixels per em, at which the hinting of its storeys is looked after: from, up to.
# 9 is the 6 turned over, as in Roboto Mono and Google Sans Code: nine -> six,
# for the lining, old-style and small figures. The rest are composed on these.
NINES = {'nine': 'six', 'nine.onum_tnum': 'six.onum_tnum', 'nine.dnom': 'six.dnom'}
SLAB_LEFT = 0.55  # The bars of r reach this far left of its stem, as a share of those of i.
SLAB_SPACE = 0.6  # Share of the space beside r that is put on its left.
PLAIN = '.ss01'  # Suffix of the glyphs that keep Lato's plain r.
BOWL = 0.6  # How far the floor of a's bowl is thickened towards that of g's.
MAX_ZONE_STRETCH = 1.6  # Longest a tail or hook is drawn out to match the references.
DOTS = ['period', 'comma', 'colon', 'semicolon', 'periodcentered']  # enlarged; the references leave quotes alone
EDGE = 2  # Units kept clear of the cell's sides when a glyph is shifted to balance.
LONG = 1.6  # A stroke-thick shape this much longer than it is wide is a stroke lying that way.
NAMED = {'f': 'f', 't': 't'}  # reference character -> Lato glyph refitted to its width
SPINED = 's'  # S is hardly resized and keeps its proportion unaided
DESCENDING = 'gjpqy'  # as in 55_measure_mono_references.py
BAND = 0.09  # Least depth, as a share of the x-height, of the band at the x-height that moves up whole.
CLEAR = 1.03  # Share of the x-height above which a separate shape is a dot or an accent, not part of the letter.
DEEP = 0.6  # A lowercase letter reaching this share of the deepest descender has a descender.
SKIPPED = 'Iiljftr'  # as in 55_measure_mono_references.py: not part of a family's mean widths
BEYOND = 0.5  # How far past the heaviest master, in the axis's own units, a squeezed glyph may take its x from.
OPEN = 0.33  # Share of a stroke that the counters must still average in width for that to be allowed,
MERGED = 0.7  # and the share of the gaps crossed between strokes that must still be there.
STRIDE = 0.1  # Step along the weight axis, in its own units, when looking for the right x weight.
UPRIGHT = 8  # How strongly upright edges outweigh leaning ones in a glyph's stroke thickness.
LEVEL = 0.6  # An upward scanline meets a stroke lying nearer level than upright at this lean or more.
STEMLESS = 0.6  # A glyph whose typical stroke is this much of its width has no stems to keep.
NARROW = 1.6  # A glyph no wider than this many stems is a bare stroke: it is not refitted.
TALL = 0.6  # Share of the x-height a glyph must reach to count as a letter-sized shape.
ACCENT_AREA = 0.35  # A component this small beside the first one is an accent.


# --------------------------------------------------------------------------
# The weight axis


class Axis:
    """Weight in the font's own interpolation space, where masters are linear."""

    def __init__(self, vf):
        axis = vf['fvar'].axes[0]
        assert axis.axisTag == 'wght' and len(vf['fvar'].axes) == 1
        self.triple = (axis.minValue, axis.defaultValue, axis.maxValue)
        self.warp = vf['avar'].segments['wght'] if 'avar' in vf else {-1: -1, 0: 0, 1: 1}
        peaks = {-1.0, 0.0, 1.0}
        for variations in vf['gvar'].variations.values():
            peaks.update(v.axes['wght'][1] for v in variations)
        self.peaks = np.array(sorted(peaks))

    def position(self, weight):
        return piecewiseLinearMap(normalizeValue(weight, self.triple), self.warp)

    def weight(self, position):
        value = piecewiseLinearMap(position, {v: k for k, v in self.warp.items()})
        low, default, high = self.triple
        return default+value*((high-default) if value > 0 else (default-low))

    def at(self, data, position):
        """Rows of `data` are masters; interpolate (or extrapolate) between them."""
        peaks = self.peaks
        i = int(np.clip(np.searchsorted(peaks, position)-1, 0, len(peaks)-2))
        t = (position-peaks[i])/(peaks[i+1]-peaks[i])
        return data[i]+t*(data[i+1]-data[i])


# --------------------------------------------------------------------------
# Redrawing the stem letters in each master


def read(glyph):
    """Contours of a simple glyph as [points (n, 2), flags]."""
    points = np.array(glyph.coordinates, float).reshape(-1, 2)
    flags = list(glyph.flags)
    contours, start = [], 0
    for end in glyph.endPtsOfContours:
        contours.append([points[start:end+1].copy(), flags[start:end+1]])
        start = end+1
    return contours


def write(glyph, contours):
    glyph.coordinates = GlyphCoordinates([tuple(p) for points, _ in contours for p in points.tolist()])
    glyph.flags = array('B', [f for _, flags in contours for f in flags])
    ends, total = [], 0
    for points, _ in contours:
        total += len(points)
        ends.append(total-1)
    glyph.endPtsOfContours = ends
    glyph.numberOfContours = len(contours)


def upright(points, slant):
    result = points.copy()
    result[:, 0] -= result[:, 1]*slant
    return result


def slanted(points, slant):
    result = points.copy()
    result[:, 0] += result[:, 1]*slant
    return result


def bar(left, right, bottom, top, slant):
    """A clockwise rectangle, sheared to the italic angle."""
    return [slanted(np.array([[left, bottom], [left, top], [right, top], [right, bottom]], float), slant), [1]*4]


def matching_contours(glyph, stem):
    """Indices of the contours that are `stem` moved sideways."""
    found = []
    for index, (points, _) in enumerate(read(glyph)):
        if len(points) == len(stem):
            moved = points-stem
            if np.abs(moved-moved[0]).max() <= 2 and abs(moved[0][1]) <= 2:
                found.append(index)
    return found


def replace_plain(font, slant):
    """Give each plain stem letter its alternate's outline, stem on stem."""
    glyf = font['glyf']
    for plain, alternate in REPLACED.items():
        contours = read(glyf[alternate])
        stem = upright(contours[0][0], slant)
        head = stem[stem[:, 1] > stem[:, 1].max()-2]
        shift = upright(read(glyf[plain])[0][0], slant)[:, 0].min()-head[:, 0].min()
        for contour in contours:
            contour[0][:, 0] += shift
        write(glyf[plain], contours)


def plan_edits(default):
    """Decide, on the default master, which contours of which glyphs are redrawn."""
    glyf = default['glyf']
    plan, origin = [], {}
    for kind, source, names in STEM_LETTERS:
        if source not in glyf:
            continue
        stem = read(glyf[source])[0][0]
        for name in names:
            if name not in glyf or glyf[name].isComposite():
                continue
            indices = matching_contours(glyf[name], stem)
            if indices:
                plan.append((kind, name, indices))
                origin[name] = (source, indices[0])
    return plan, origin


def edit_master(font, plan, model, slant):
    """Redraw the stem letters of one master, in place."""
    glyf = font['glyf']
    em = font['head'].unitsPerEm
    cap = [upright(points, slant) for points, _ in read(glyf['I.ss05'])]
    cap_stem = np.ptp(cap[0][:, 0])
    cap_bar = np.ptp(cap[1][:, 1])
    lower_stem = np.ptp(upright(read(glyf['idotless'])[0][0], slant)[:, 0])
    # The bars added to i, j and l are as heavy as Lato's own lowercase
    # crossbars, so that bar and stem stand in the proportion they do in f and t.
    lower_bar = np.mean([stem_and_bar(font, name)[1] for name in 'ft'])
    widths, bars = model['named_ink_width'], model['bars']

    # Capital I: Lato's own barred form, its bars drawn out to the reference width.
    half = widths['I']*em/2
    for name in ('I.ss05', 'I'):
        contours = read(glyf[name])
        centre = upright(contours[0][0], slant)[:, 0].mean()
        for index in (1, 2):
            points = upright(contours[index][0], slant)
            points[:, 0] = np.where(points[:, 0] < centre, centre-half, centre+half)
            contours[index][0] = slanted(points, slant)
        write(glyf[name], contours)

    dot, dot_flags = read(glyf['period'])[0]
    dot = upright(dot, slant)
    dot -= (dot.max(axis=0)+dot.min(axis=0))/2
    wide = 0.6*cap_stem+0.04*em
    dot *= [wide/np.ptp(dot[:, 0]), 1.7*wide/np.ptp(dot[:, 1])]
    for name in DOTTED_ZEROS:
        contours = read(glyf[name])
        assert len(contours) == 2, name
        counter = min((upright(points, slant) for points, _ in contours), key=lambda points: np.ptp(points[:, 0]))
        middle = (counter.max(axis=0)+counter.min(axis=0))/2
        write(glyf[name], contours+[[slanted(dot+middle, slant), list(dot_flags)]])

    lean = (bars['i']['bottom'][0]-bars['i']['bottom'][1])/2*em  # the foot reaches a little further left
    reach = (widths['i']*em-lower_stem)/2
    flag = reach+lean
    upper = {}  # glyph -> (contour of an upper bar, contour of the stem it sits on), for redraw_tails
    for kind, name, indices in plan:
        contours = read(glyf[name])
        added = []
        for index in indices:
            if kind.startswith('flag'):
                upper.setdefault(name, []).append((len(contours)+len(added), index))
            points = upright(contours[index][0], slant)
            top = points[:, 1].max()
            head = points[points[:, 1] > top-2]  # the flat top of the stem
            left, right, bottom = head[:, 0].min(), head[:, 0].max(), points[:, 1].min()
            if kind == 'serif':
                middle = (left+right)/2
                added += [bar(middle-half, middle+half, top-cap_bar, top, slant),
                          bar(middle-half, middle+half, bottom, bottom+cap_bar, slant)]
            elif kind == 'flag+foot':
                added += [bar(left-flag, right, top-lower_bar, top, slant),
                          bar(left-flag, right+reach-lean, bottom, bottom+lower_bar, slant)]
            elif kind == 'flag+hook':
                # Draw the hook out to the left, then match the bar to it.
                hook = left-points[:, 0].min()
                stretch = min(MAX_ZONE_STRETCH, bars['j']['bottom'][0]*em/hook)
                points[:, 0] = np.where(points[:, 0] < left, left-(left-points[:, 0])*stretch, points[:, 0])
                added.append(bar(left-min(bars['j']['top'][0]*em, hook*stretch), right, top-lower_bar, top, slant))
            elif kind == 'flag+tail':
                added.append(bar(left-flag, right, top-lower_bar, top, slant))
            contours[index][0] = slanted(points, slant)
        write(glyf[name], contours+added)
    for nine, six in NINES.items():
        # Lato's 9 has a smaller bowl than its 6. Half a turn about the
        # middle of the 6 keeps the slant of an italic and the direction of
        # the contours. The 9 then stands as high as Lato's did, over the same spot.
        contours = read(glyf[six])
        old = np.vstack([points for points, _ in read(glyf[nine])])
        new = -np.vstack([points for points, _ in contours])
        move = [(old[:, 0].max()+old[:, 0].min()-new[:, 0].max()-new[:, 0].min())/2, old[:, 1].max()-new[:, 1].max()]
        write(glyf[nine], [[move-points, flags] for points, flags in contours])
    return upper


def glyph_lines(glyph, slant):
    """A simple glyph, upright, as closed polylines; and its contours."""
    contours = [(upright(points, slant), flags) for points, flags in read(glyph)]
    points = np.vstack([points for points, _ in contours])
    lines = polylines(points[:, 0], points[:, 1], list(np.cumsum([len(c) for c, _ in contours])-1),
                      [flag & 1 for _, flags in contours for flag in flags])
    return lines, contours


def bowl_floor(glyph, slant, em):
    """The stroke a bowl stands on, where it is thinnest: (thickness, x there,
    top of the stroke, underside of the stroke above it)."""
    lines, _ = glyph_lines(glyph, slant)
    left = min(line[:, 0].min() for line in lines)
    right = max(line[:, 0].max() for line in lines)
    found = []
    for x in np.linspace(left+0.3*(right-left), left+0.6*(right-left), 7)+0.3:
        runs = ink_runs(lines, x, 0)
        floor = next((i for i, run in enumerate(runs) if abs(run[0]) < 0.05*em), None)
        if floor is not None and floor+1 < len(runs):
            found.append((runs[floor][1]-runs[floor][0], x, runs[floor][1], runs[floor+1][0]))
    return min(found)


def bowl_lift(glyph, rise, slant, em):
    """How far each point of a bowl's contour goes up to thicken its floor by
    `rise`: (index of the contour, lift per point).

    The points lifted are those along the floor's upper edge, the bottom of
    the counter: found as the on-curve points with ink just under them and
    none just over, from the floor up to the middle of the counter. The lift
    is whole at the floor and tapers to nothing by the middle, so the sides
    and top of the bowl are as they were."""
    lines, contours = glyph_lines(glyph, slant)
    _, _, top, under = bowl_floor(glyph, slant, em)
    middle = (top+under)/2

    def inked(x, y):
        return any(low < y < high for low, high in ink_runs(lines, x+0.3, 0))

    for index, (points, flags) in enumerate(contours):
        edge = [i for i, ((x, y), flag) in enumerate(zip(points, flags))
                if flag & 1 and top-0.01*em <= y <= middle and inked(x, y-3) and not inked(x, y+3)]
        if edge:
            count = len(points)
            first, last = edge[0], edge[-1]
            while not flags[(first-1) % count] & 1:  # the control points either side belong to the edge too
                first -= 1
            while not flags[(last+1) % count] & 1:
                last += 1
            lift = np.zeros(count)
            along = np.arange(first, last+1) % count
            lift[along] = rise*np.clip((middle-points[along, 1])/(middle-top), 0, 1)
            return index, lift
    raise ValueError('no bowl floor found')


def thicken_bowls(fonts, default, letter, like, slant):
    """Give the bowl of a a sturdier floor, in every master.

    In Lato26's a the stroke under the bowl is a fifth thinner than under
    the bowls of g, o and d, and at text sizes the hinting thins it further
    than theirs. The bottom of the counter is raised part of the way to
    where the counter of g sits. Every glyph drawn with the same bowl
    follows."""
    em = default['head'].unitsPerEm
    index = bowl_lift(default['glyf'][letter], 1.0, slant, em)[0]
    bowl = read(default['glyf'][letter])[index][0]
    shared = [(name, matching_contours(default['glyf'][name], bowl)) for name in default.getGlyphOrder()
              if default['glyf'][name].numberOfContours > 0]
    for font in fonts:
        glyf = font['glyf']
        rise = BOWL*(bowl_floor(glyf[like], slant, em)[0]-bowl_floor(glyf[letter], slant, em)[0])
        if rise <= 0:
            continue
        _, lift = bowl_lift(glyf[letter], rise, slant, em)
        for name, indices in shared:
            if indices:
                contours = read(glyf[name])
                for i in indices:
                    contours[i][0] = contours[i][0]+np.column_stack((lift*slant, lift))
                write(glyf[name], contours)


def redraw_ears(fonts, default, letter):
    """Turn the ear of the double-storey g upward, in every master.

    Lato's ear is a flag lying level, just under the top of the bowl. It is
    kept as Lato draws it, in shape and in weight, but turned up by EAR_TURN
    degrees about the middle of its hidden end (its two leftmost points) and
    set with its top level with the top of the bowl. So it leaves the bowl a
    little lower on the shoulder and rises to where it ended before. Every
    glyph drawn with the same ear follows."""
    def ear_of(contours):
        right = max(points[:, 0].max() for points, _ in contours)
        return next(i for i, (points, _) in enumerate(contours)
                    if points[:, 0].max() == right and points[:, 1].min() > 0.5*default['OS/2'].sxHeight)

    start = read(default['glyf'][letter])
    shared = [(name, matching_contours(default['glyf'][name], start[ear_of(start)][0])) for name in default.getGlyphOrder()
              if default['glyf'][name].numberOfContours > 0]
    turn = math.radians(EAR_TURN)
    turned = np.array([[math.cos(turn), math.sin(turn)], [-math.sin(turn), math.cos(turn)]])
    for font in fonts:
        glyf = font['glyf']
        contours = read(glyf[letter])
        old, flags = contours.pop(ear_of(contours))
        root = old[np.argsort(old[:, 0])[:2]].mean(axis=0)
        ear = (old-root) @ turned
        height = max(points[:, 1].max() for points, _ in contours)-ear[:, 1].max()  # of the hidden end
        # The middle of the bowl's stroke at that height, from the bowl as an
        # oval midway between its outline and its counter: this high, a level
        # line no longer crosses the right side of the bowl alone.
        outer = max(contours, key=lambda contour: contour[0][:, 1].max())[0]
        inside = [points for points, _ in contours if points is not outer and points[:, 1].min() > outer[:, 1].min()
                  and points[:, 0].min() > outer[:, 0].min() and points[:, 0].max() < outer[:, 0].max()]
        hole = min(inside, key=lambda points: np.ptp(points[:, 0])*np.ptp(points[:, 1]))
        middle = (outer.min(axis=0)+outer.max(axis=0)+hole.min(axis=0)+hole.max(axis=0))/4
        reach = (np.ptp(outer, axis=0)+np.ptp(hole, axis=0))/4
        across = middle[0]+reach[0]*math.sqrt(max(0.0, 1-((height-middle[1])/reach[1])**2))
        new = ear+[across, height]
        for name, indices in shared:
            if indices:
                contours = read(glyf[name])
                for i in indices:
                    contours[i] = [new+contours[i][0][0]-old[0], list(flags)]
                write(glyf[name], contours)


# --------------------------------------------------------------------------
# Master outlines


class Outline:
    """One glyph across the masters: x is held upright, slant removed."""

    def __init__(self, x, y, ends, flags, advance):
        self.x, self.y, self.ends, self.flags, self.advance = x, y, ends, flags, advance
        # Where the outline can reach its edges: on-curve points, and the
        # midpoints TrueType implies between two off-curve points.
        on = np.array(flags, bool)
        keep, pairs, start = list(np.nonzero(on)[0]), [], 0
        for end in ends:
            for i in range(start, end+1):
                j = start if i == end else i+1
                if not on[i] and not on[j]:
                    pairs.append((i, j))
            start = end+1
        if pairs:
            a, b = np.array(pairs).T
            self.edge = np.concatenate([x[:, keep], (x[:, a]+x[:, b])/2], axis=1)
            self.rise = np.concatenate([y[:, keep], (y[:, a]+y[:, b])/2], axis=1)
        else:
            self.edge, self.rise = x[:, keep], y[:, keep]

    @property
    def empty(self):
        return not self.edge.shape[1]


def polylines(x, y, ends, flags):
    """Flatten TrueType contours to closed polylines."""
    result, start = [], 0
    for end in ends:
        points = [((x[i], y[i]), flags[i]) for i in range(start, end+1)]
        start = end+1
        full = []
        for i, (point, on) in enumerate(points):
            after, after_on = points[(i+1) % len(points)]
            full.append((point, on))
            if not on and not after_on:
                full.append((((point[0]+after[0])/2, (point[1]+after[1])/2), 1))
        first = next((i for i, (_, on) in enumerate(full) if on), None)
        if first is None:
            continue
        full = full[first:]+full[:first]+[full[first]]
        line, i = [full[0][0]], 1
        while i < len(full):
            point, on = full[i]
            if on:
                line.append(point)
                i += 1
                continue
            a, b = line[-1], full[i+1][0]
            for t in (0.25, 0.5, 0.75, 1.0):
                u = 1-t
                line.append((u*u*a[0]+2*u*t*point[0]+t*t*b[0], u*u*a[1]+2*u*t*point[1]+t*t*b[1]))
            i += 2
        result.append(np.array(line))
    return result


def ink_runs(lines, level, axis):
    """Runs of ink along a horizontal (axis 1) or vertical (axis 0) line."""
    a = np.concatenate([line[:-1] for line in lines])
    b = np.concatenate([line[1:] for line in lines])
    other = 1-axis
    crossing = (np.minimum(a[:, axis], b[:, axis]) <= level) & (level < np.maximum(a[:, axis], b[:, axis]))
    p, q = a[crossing], b[crossing]
    at = p[:, other]+(level-p[:, axis])/(q[:, axis]-p[:, axis])*(q[:, other]-p[:, other])
    order = np.argsort(at)
    runs, inside, entered = [], False, 0.0
    for position, count in zip(at[order], np.cumsum(np.sign(q[:, axis]-p[:, axis])[order])):
        if count and not inside:
            inside, entered = True, position
        elif not count and inside:
            inside = False
            runs.append((entered, position))
    return runs


def stem_and_bar(font, name):
    """Exact thickness, in font units, of a letter's main stroke and of the
    bar on its left (the crossbar of f and t, the bar of i, j and l), read
    off the outline. The bar is None where there is none."""
    glyf = font['glyf']
    coordinates, ends, flags = glyf[name].getCoordinates(glyf)
    points = np.array(coordinates, float).reshape(-1, 2)
    slant = math.tan(math.radians(-font['post'].italicAngle))
    x_height = font['OS/2'].sxHeight
    lines = polylines(points[:, 0]-points[:, 1]*slant, points[:, 1], list(ends), [f & 1 for f in flags])
    low = name.split('.')[0] in ('r', 'n', 'm', 'h', 'k', 'H', 'M', 'N', 'K')  # measured under arms and arches
    stem = ink_runs(lines, (0.2 if low else 0.45)*x_height+0.3, 1)[0]
    left = min(line[:, 0].min() for line in lines)
    bars = []
    for share in (0.3, 0.4, 0.5, 0.6, 0.7):
        bars += [b-a for a, b in ink_runs(lines, left+share*(stem[0]-left)+0.3, 0) if a > 0.6*x_height]
    return stem[1]-stem[0], float(np.median(bars)) if bars else None


def storeys(lines):
    """The levels of a double-storey g, read up through the middle of its
    lower counter: the top of the stroke under the loop, the underside and
    the top of the stroke over it, and the underside of the bowl. None for a
    letter that is not built that way."""
    left = min(line[:, 0].min() for line in lines)
    right = max(line[:, 0].max() for line in lines)
    found = []
    for x in np.linspace(left+0.35*(right-left), left+0.65*(right-left), 9)+0.3:
        runs = ink_runs(lines, x, 0)
        if len(runs) == 4:
            found.append(runs)
    if len(found) < 3:
        return None
    found = np.array(found)
    return found[:, 0, 1].min(), found[:, 1, 0].min(), found[:, 1, 1].max(), found[:, 2, 0].min()


def centre_of_mass(paths):
    """x where the ink of a shape balances: the centroid of its filled area,
    overlapping contours merged first."""
    clipper = pyclipper.Pyclipper()
    clipper.AddPaths([[(round(x*16), round(y*16)) for x, y in path] for path in paths if len(path) > 2],
                     pyclipper.PT_SUBJECT, True)
    area = moment = 0.0
    for path in clipper.Execute(pyclipper.CT_UNION, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO):
        x, y = np.array(path, float).T/16
        cross = x*np.roll(y, -1)-np.roll(x, -1)*y
        area += cross.sum()/2
        moment += ((x+np.roll(x, -1))*cross).sum()/6
    return moment/area


def spine_and_arcs(lines):
    """Measure a letter built like s: a spine between two arcs.

    Upward scanlines through the middle of the letter each cross the bottom
    arc, the spine and the top arc. Returns their mean thicknesses across
    the stroke, in that order, and four heights: the top of the bottom arc,
    the foot and head of the spine, and the underside of the top arc, as far
    as those scanlines reach. None if the letter is not built that way."""
    a = np.concatenate([line[:-1] for line in lines])
    b = np.concatenate([line[1:] for line in lines])
    found = []
    for crossing, share, rise in Scan(a[:, 0], b[:, 0], 0.3).levels:
        run = b[crossing, 1]-a[crossing, 1]
        at = a[crossing, 1]+share*run
        lean = np.abs(rise)/np.hypot(run, rise)
        order = np.argsort(at)
        inside, entered, runs = False, 0, []
        for i, count in zip(order, np.cumsum(np.sign(rise)[order])):
            if count and not inside:
                inside, entered = True, i
            elif not count and inside:
                inside = False
                runs.append((at[entered], at[i], (at[i]-at[entered])*(lean[i]+lean[entered])/2))
        if len(runs) == 3:
            found.append(runs)
    if len(found) < 3:
        return None
    found = np.array(found)
    return found[:, :, 2].mean(axis=0), (found[:, 0, 1].max(), found[:, 1, 0].min(), found[:, 1, 1].max(), found[:, 2, 0].min())


class Scan:
    """Runs of ink along scanlines through the middle of an outline whose y
    coordinates are settled, for any x coordinates: used to try one fit after
    another. Pass the coordinates the other way round to scan upwards."""

    def __init__(self, ya, yb, margin=0.2):
        low, high = min(ya.min(), yb.min()), max(ya.max(), yb.max())
        self.levels = []
        for level in np.linspace(low+margin*(high-low), high-margin*(high-low), 9)+0.37:
            crossing = np.nonzero((np.minimum(ya, yb) <= level) & (level < np.maximum(ya, yb)))[0]
            if len(crossing):
                rise = yb[crossing]-ya[crossing]
                self.levels.append((crossing, (level-ya[crossing])/rise, rise))

    def runs(self, xa, xb):
        """(length, lean of the edge entered, lean of the edge left) per run;
        the lean is 1 for an edge square to the scanline."""
        found = []
        for crossing, share, rise in self.levels:
            run = xb[crossing]-xa[crossing]
            at = xa[crossing]+share*run
            lean = np.abs(rise)/np.hypot(run, rise)
            order = np.argsort(at)
            winding = np.cumsum(np.sign(rise)[order])
            inside, entered = False, 0
            for i, count in zip(order, winding):
                if count and not inside:
                    inside, entered = True, i
                elif not count and inside:
                    inside = False
                    found.append((at[i]-at[entered], lean[entered], lean[i]))
        return found

    def counters(self, xa, xb):
        """(how many gaps the scanlines cross between runs of ink, their mean
        width): whether the counters are open. The mean, because where
        diagonals meet the gap narrows to nothing by design."""
        gaps = []
        for crossing, share, rise in self.levels:
            at = xa[crossing]+share*(xb[crossing]-xa[crossing])
            order = np.argsort(at)
            inside, left = False, None
            for position, count in zip(at[order], np.cumsum(np.sign(rise)[order])):
                if count and not inside:
                    inside = True
                    if left is not None:
                        gaps.append(position-left)
                elif not count and inside:
                    inside, left = False, position
        return len(gaps), (float(np.mean(gaps)) if gaps else np.inf)

    def thickness(self, xa, xb):
        """Typical stroke thickness. Each run is turned to the thickness
        across the stroke by the lean of its edges, so that a diagonal counts
        by its true thickness. Runs between upright edges weigh most: where a
        glyph has stems they speak for it, and the sides of a bowl count at
        their thickest. The median leaves out crossbars and joins."""
        runs = self.runs(xa, xb)
        if not runs:
            return None
        length, a, b = np.array(runs).T
        across, weight = length*(a+b)/2, (a*b)**UPRIGHT
        order = np.argsort(across)
        heap = np.cumsum(weight[order])
        return float(across[order][np.searchsorted(heap, heap[-1]/2)])


def load_masters(vf, axis, slant, pivot):
    """Instantiate each master, redraw its stem letters, and flatten every glyph.

    Italics are held upright about `pivot`, half the x-height, so that a glyph
    centred in the cell stays centred where the eye reads it once slanted."""
    fonts = [instantiateVariableFont(vf, {'wght': axis.weight(p)}, inplace=False,
                                     overlap=OverlapMode.KEEP_AND_DONT_SET_FLAGS) for p in axis.peaks]
    default = fonts[int(np.nonzero(axis.peaks == 0)[0][0])]
    for font in fonts:
        replace_plain(font, slant)
    plan, origin = plan_edits(default)
    # Where each redrawn stem stood before the edit, to line glyphs up on it later.
    stems = {name: np.array([upright(read(f['glyf'][name])[index][0], slant)[:, 0].min() for f in fonts])
             for name, (source, index) in origin.items()}
    for font in fonts:
        upper = edit_master(font, plan, MODEL, slant)
    # The a the mono uses, and the g its bowl is judged against.
    chosen, cmap = default_alternates(vf)[0], vf.getBestCmap()
    thicken_bowls(fonts, default, chosen.get(cmap[ord('a')], cmap[ord('a')]), 'g.salt', slant)
    if not slant:  # Lato's italic g has two storeys as well, but is built another way and is left as it is
        redraw_ears(fonts, default, cmap[ord(STOREYED)])

    tables = [font['glyf'] for font in fonts]
    outlines = {}
    for name in vf.getGlyphOrder():
        advances = np.array([font['hmtx'][name][0] for font in fonts], float)
        outlines[name] = master_outline(name, tables, advances, slant, pivot)
    tails = {name: indices for kind, name, indices in plan if kind == 'flag+tail'}
    return fonts, default, outlines, origin, stems, tails, upper


def master_outline(name, tables, advances, slant, pivot):
    xs, ys = [], []
    for table in tables:
        coordinates, ends, flags = table[name].getCoordinates(table)
        points = np.array(coordinates, float).reshape(-1, 2)
        xs.append(points[:, 0]-(points[:, 1]-pivot)*slant)
        ys.append(points[:, 1])
    outline = Outline(np.array(xs), np.array(ys), list(ends), [f & 1 for f in flags], advances)
    # The outline as line segments, master by master: flattening is
    # linear, so segments interpolate exactly as the points do.
    lines = [polylines(x, y, outline.ends, outline.flags) for x, y in zip(outline.x, outline.y)]
    if lines[0]:
        start = np.array([np.concatenate([line[:-1] for line in master]) for master in lines], np.float32)
        end = np.array([np.concatenate([line[1:] for line in master]) for master in lines], np.float32)
        outline.segments = start[:, :, 0], end[:, :, 0], start[:, :, 1], end[:, :, 1]
        outline.paths = np.cumsum([len(line)-1 for line in lines[0]])[:-1]  # where one contour's segments end
    else:
        outline.segments = None
    return outline


def hook_segment(points, flags, level):
    """The continuous run below a cut across the two straight sides of a stem."""
    below = points[:, 1] < level
    starts = np.flatnonzero(below & ~np.roll(below, 1))
    if len(starts) != 1:
        raise ValueError('Expected one hook below the stem cut')
    indices = (starts[0]+np.arange(below.sum())) % len(points)
    return points[indices].copy(), [flags[i] for i in indices]


def cap_j(glyf, name, slant, em, lead):
    """Bring the single-storey g hook up to J's baseline and cap stem weight."""
    points = upright(read(glyf[name])[0][0], slant)
    top = points[:, 1].max()
    head = points[points[:, 1] == top, 0]
    left, right = head.min(), head.max()
    donor, flags = read(glyf['g.salt'])[0]
    hook, flags = hook_segment(upright(donor, slant), flags, 0.16*em)
    outer, inner = hook[0, 0], hook[-1, 0]
    # Keep a cap-weight stem, extending the curved part left of its inner edge.
    x = hook[:, 0]
    reach = max(inner-x.min(), left-points[:, 0].min()+0.09*em)
    hook[:, 0] = left + np.where(x < inner, (x-inner)*reach/(inner-x.min()),
                                 (x-inner)*(right-left)/(outer-inner))
    hook[:, 1] = points[:, 1].min()+(hook[:, 1]-hook[:, 1].min())*(right-left)/(outer-inner)
    contour = np.vstack(([right, top], hook, [left, top]))
    thickness = np.ptp(read(glyf['I.ss05'])[1][0][:, 1])
    return [[slanted(contour, slant), [1, *flags, 1]],
            led_bar(lead, left-0.17*em, left, right, top-thickness, top, slant, along=False)]


def run_of(mask):
    """Indices of the one unbroken run of a closed contour picked out by `mask`."""
    starts = np.flatnonzero(mask & ~np.roll(mask, 1))
    if len(starts) != 1:
        raise ValueError('Expected one unbroken run')
    return (starts[0]+np.arange(mask.sum())) % len(mask)


def finished(fitter, name, weight):
    """A glyph as the mono will draw it at `weight`, unplaced: upright points (n, 2)."""
    outline = fitter.outlines[name]
    position, rise, scale = fitter.own(name, weight)
    fitted = Fit(position, rise, scale, 0.0, (name, None))
    return np.column_stack((fitter.axis.at(outline.x, position)*scale, fitter.heights(name, weight, fitted)))


def lead_in(fitter, weight):
    """The left end of the fitted t's crossbar: a rounded lower corner and a
    top edge that rises to the stem. Returned as the points of that end, each
    held either to the end of the bar or to the stem, with its height as a
    share of the bar's thickness, ready to be set on another bar."""
    t = fitter.outlines['t']
    points = finished(fitter, 't', weight)
    stem = polylines(points[:t.ends[0]+1, 0], points[:t.ends[0]+1, 1], [t.ends[0]], t.flags[:t.ends[0]+1])
    bar_points, flags = points[t.ends[0]+1:], t.flags[t.ends[0]+1:]
    # Walk the crossbar from its lower right corner round the left end to its upper right.
    corners = np.argsort(bar_points[:, 0])[-2:]  # the right end; in the italic it is not quite square
    lower = corners[np.argmin(bar_points[corners, 1])]
    order = (lower+1+np.arange(len(bar_points)-2)) % len(bar_points)
    assert set(corners) == set(range(len(bar_points)))-set(order), 'unexpected t crossbar'
    bottom, top = bar_points[:, 1].min(), bar_points[corners, 1].max()
    left = bar_points[:, 0].min()
    stem_left = ink_runs(stem, bottom-0.02*fitter.em, 1)[0][0]
    end = bar_points[order, 0] < (left+stem_left)/2
    return {'from end': np.where(end, bar_points[order, 0]-left, np.nan),
            'from stem': np.where(end, np.nan, bar_points[order, 0]-stem_left),
            'height': (bar_points[order, 1]-bottom)/(top-bottom), 'flags': [flags[i] for i in order]}


def led_bar(lead, left, stem_left, right, bottom, top, slant, along=True):
    """A bar from `left` to `right` under `top`, its left end shaped as `lead`.

    The top never passes `top`: on t the crossbar peaks a hair above itself
    where it meets the cut stem, and these stems are square. `top`-`bottom`
    is the weight the bar should have: along its arm, where a crossbar is
    measured and where the rising edge makes it a little thinner than at the
    stem (`along`), or at the stem itself, to match a square-ended bar."""
    thickness = top-bottom
    if along:
        end = np.nanmax(np.where(np.isnan(lead['from end']), np.nan, lead['height']))  # the top of the bar at its left end
        thickness /= (min(end, 1)+1)/2
    x = np.where(np.isnan(lead['from end']), stem_left+lead['from stem'], left+lead['from end'])
    y = np.minimum(top-thickness+lead['height']*thickness, top)
    contour = np.vstack(([right, top], [right, top-thickness], np.column_stack((x, y))))
    return [slanted(contour, slant), [1, 1, *lead['flags']]]


def hooked_f(fitter, weight):
    """f with the hook Lato gives it: the foot of t, turned over.

    Widening f by half, as the references do, draws its hook out flat. The
    foot of the fitted t is the same curve in Lato and has the room it needs,
    so the top of the stem is replaced with that foot upside down, raised
    until the hook reaches as high as Roboto Mono's f. Returns the finished
    contours, upright, and the height of the old top."""
    axis, f, t = fitter.axis, fitter.outlines['f'], fitter.outlines['t']
    drawn = {name: finished(fitter, name, weight) for name in 'ft'}
    end = t.ends[0]+1  # the first contour is the stem and foot, the second the crossbar
    cut = 0.55*fitter.x_height
    foot = run_of(axis.at(t.y, weight)[:end] < cut)  # as l takes it: from the right side of the stem round to the left
    turned = drawn['t'][foot][::-1]*[1, -1]  # now from the left side, over the top, to the right
    turned_flags = [t.flags[i] for i in foot][::-1]
    top = float(np.interp(fitter.declared, fitter.f_top[:, 0], fitter.f_top[:, 1]))*fitter.em

    end = f.ends[0]+1
    stem, flags = drawn['f'][:end], f.flags[:end]
    level = top-(turned[:, 1].max()-turned[0, 1])  # where the turned foot joins the stem
    old = run_of(stem[:, 1] > level)
    below = np.roll(np.arange(end), -((old[-1]+1) % end))[:end-len(old)]  # from the right side down and round to the left
    sides = stem[below[0], 0], stem[below[-1], 0]
    turned = turned+[sum(sides)/2-(turned[0, 0]+turned[-1, 0])/2, top-turned[:, 1].max()]
    contours = [[np.vstack((stem[below], turned)), [flags[i] for i in below]+turned_flags]]
    start = end
    for end in f.ends[1:]:
        contours.append([drawn['f'][start:end+1], f.flags[start:end+1]])
        start = end+1
    return contours, stem[:, 1].max()


def slab_r(fitter, weight, lead):
    """r with a bar at its head and a foot, as Google Sans Code draws it:
    the r of a typewriter face, which fills its cell as Lato's bare r cannot.

    The fitted r is kept whole. Its stem gains the bars of i: the upper one
    with the same lead-in, the foot square, both as heavy as those of i.
    To the left they reach SLAB_LEFT as far as i's, since the stem of r
    stands left of the middle; to the right the foot reaches as far as i's.
    Returns the contours, upright and unplaced, as finished() gives r."""
    def parts(name):
        outline, points = fitter.outlines[name], finished(fitter, name, weight)
        starts = [0]+[end+1 for end in outline.ends[:-1]]
        return [[points[a:end+1], outline.flags[a:end+1]] for a, end in zip(starts, outline.ends)]

    r, (i_stem, i_flag, i_foot) = parts('r'), (points for points, _ in parts('idotless'))
    stem = min((points for points, _ in r), key=lambda points: points[:, 0].min())
    top = stem[:, 1].max()
    head = stem[stem[:, 1] > top-2, 0]
    left, right = head.min(), stem[:, 0].max()
    i_left, i_right = i_stem[:, 0].min(), i_stem[:, 0].max()
    reach = SLAB_LEFT*(i_left-i_flag[:, 0].min())
    flag = led_bar(lead, left-reach, left, head.max(), top-np.ptp(i_flag[:, 1]), top, 0.0)
    foot = bar(left-SLAB_LEFT*(i_left-i_foot[:, 0].min()), right+i_foot[:, 0].max()-i_right,
               stem[:, 1].min(), stem[:, 1].min()+np.ptp(i_foot[:, 1]), 0.0)
    return r+[flag, foot]


def add_slab(font, fitter, done, follow):
    """Give a built font the slab r, and a slab form of every accented r that
    follows the plain one. They take the place of the plain ones, which are
    kept as new glyphs for the stylistic set. Returns {glyph: its plain form}."""
    glyf, hmtx = font['glyf'], font['hmtx']
    pivot, slant = fitter.pivot, fitter.slant
    points = np.vstack([points for points, _ in fitter.slab])
    space = fitter.cell-np.ptp(points[:, 0])
    shift = float(np.clip(space*SLAB_SPACE, EDGE, max(EDGE, space-EDGE)))-points[:, 0].min()
    moved = shift-done['r'].shift
    mapping = {}
    for name in list(font.getGlyphOrder()):
        fitted = done.get(name)
        base = name == 'r' or (name in follow and follow[name][0] == 'r' and follow[name][2] is not None
                               and fitted is not None and fitted.levelled == ('r', follow[name][2]))
        if not base:
            continue
        # The base of an accented r stands where the plain r does, give or take the offset it follows at.
        offset = fitted.shift-done['r'].shift
        contours = [[np.column_stack((part[:, 0]+shift+offset+(part[:, 1]-pivot)*slant, part[:, 1])), list(flags)]
                    for part, flags in fitter.slab]
        if name != 'r':
            count = follow[name][2]
            old = read(glyf[name])
            total = 0
            for part, flags in old:
                if total >= count:
                    contours.append([part+[moved, 0], [flag & 1 for flag in flags]])
                total += len(part)
        glyph = Glyph()
        glyph.program = ttProgram.Program()
        glyph.program.fromBytecode(b'')
        write(glyph, [[np.round(part), flags] for part, flags in contours])
        glyph.recalcBounds(glyf)
        new = name+PLAIN
        glyf[new], hmtx[new] = glyf[name], hmtx[name]
        glyf[name], hmtx[name] = glyph, (hmtx[name][0], glyph.xMin)
        mapping[name] = new
    font.setGlyphOrder(list(glyf.glyphOrder))
    classes = font['GDEF'].table.GlyphClassDef.classDefs
    for name, new in mapping.items():
        if name in classes:
            classes[new] = classes[name]
    for lookup in font['GPOS'].table.LookupList.Lookup:  # the plain forms keep the anchors; the slab's move with its stem
        for sub in lookup.SubTable:
            sub = getattr(sub, 'ExtSubTable', sub)
            if isinstance(sub, otTables.MarkBasePos):
                for name, record in list(zip(sub.BaseCoverage.glyphs, sub.BaseArray.BaseRecord)):
                    if name in mapping:
                        sub.BaseCoverage.glyphs.append(mapping[name])
                        sub.BaseArray.BaseRecord.append(deepcopy(record))
                        for anchor in record.BaseAnchor:
                            if anchor is not None:
                                anchor.XCoordinate = otRound(anchor.XCoordinate+moved)
    return mapping


def offer(font, mapping):
    """Put more substitutions in the mono's stylistic set."""
    table = font['GSUB'].table
    tags = {tag for tag, _ in OPTIONS.values()}
    for index in {i for r in table.FeatureList.FeatureRecord if r.FeatureTag in tags for i in r.Feature.LookupListIndex[:1]}:
        sub = table.LookupList.Lookup[index].SubTable[0]
        getattr(sub, 'ExtSubTable', sub).mapping.update(mapping)


def redraw_tails(fitter, fonts, tails, upper, weight):
    """Use the finished t at this weight, before placing l and its accents:
    its foot for the tail of l and, turned over, for the hook of f; and the
    left end of its crossbar for the upper bars of l, i, j and J."""
    t = fitter.outlines['t']
    pos, rise, scale = fitter.own('t', weight)
    points = np.column_stack((fitter.axis.at(t.x, pos)*scale, fitter.axis.at(t.y, rise)))
    end = t.ends[0]+1  # the second contour is the crossbar
    foot, flags = hook_segment(points[:end], t.flags[:end], 0.55*fitter.x_height)
    foot[:, 0] -= (foot[0, 0]+foot[-1, 0])/2
    hook, old_top = hooked_f(fitter, weight)
    lead = lead_in(fitter, weight)
    fitter.slab = slab_r(fitter, weight, lead)
    fitter.fixed.add('f')  # drawn at its final width and heights: placed, not fitted again
    fitter.finished.add('f')
    tables = []
    for font in fonts:
        glyf = font['glyf']
        changed = {}
        for name, indices in tails.items():
            contours = read(glyf[name])
            for i in indices:
                stem = upright(contours[i][0], fitter.slant)
                top = stem[:, 1].max()
                head = stem[stem[:, 1] == top, 0]
                left, right = head.min(), head.max()
                contour = np.vstack(([left, top], [right, top], foot+[(left+right)/2, 0]))
                contours[i] = [slanted(contour, fitter.slant), [1, 1, *flags]]
            changed[name] = copy(glyf[name])
            write(changed[name], contours)
        for name in ('J', 'Je-cy'):
            changed[name] = copy(glyf[name])
            write(changed[name], cap_j(glyf, name, fitter.slant, fitter.em, lead))
        for name, bars in upper.items():  # the bars added to l, i and j
            changed.setdefault(name, copy(glyf[name]))
            contours = read(changed[name])
            for index, stem_index in bars:
                box = upright(contours[index][0], fitter.slant)
                stem = upright(contours[stem_index][0], fitter.slant)
                stem_left = stem[stem[:, 1] > stem[:, 1].max()-2, 0].min()
                contours[index] = led_bar(lead, box[:, 0].min(), stem_left, box[:, 0].max(),
                                          box[:, 1].min(), box[:, 1].max(), fitter.slant)
            write(changed[name], contours)
        # The finished f, the same in every master, drawn at the slant.
        changed['f'] = copy(glyf['f'])
        write(changed['f'], [[np.column_stack((points[:, 0]+(points[:, 1]-fitter.pivot)*fitter.slant, points[:, 1])), flags]
                             for points, flags in hook])
        for name in fitter.outlines:  # a mark over f goes up with its hook
            if glyf[name].isComposite() and glyf[name].components[0].glyphName == 'f':
                changed[name] = deepcopy(glyf[name])
                for part in changed[name].components[1:]:
                    if part.y+glyf[part.glyphName].getCoordinates(glyf)[0].calcBounds()[1] > fitter.x_height:
                        part.y += otRound(hook[0][0][:, 1].max()-old_top)
        tables.append(ChainMap(changed, glyf))

    # Flatten through the revised bases, including nested accents and digraphs.
    affected = set(tables[0].maps[0])
    glyf = fonts[0]['glyf']
    composites = {n: set(glyf[n].getComponentNames(glyf)) for n in fitter.outlines if glyf[n].isComposite()}
    while more := {n for n, parts in composites.items() if n not in affected and parts & affected}:
        affected.update(more)
    for name in affected:
        fitter.outlines[name] = master_outline(name, tables, fitter.outlines[name].advance, fitter.slant, fitter.pivot)


def bases(default, fonts, outlines, origin, stems, marks, twins):
    """Glyphs that take their fit from another: a letter with accents follows
    the bare letter, so that its base comes out identical."""
    glyf = default['glyf']
    follow = {}
    for name in default.getGlyphOrder():
        glyph = glyf[name]
        if glyph.isComposite():
            first = glyph.components[0]
            base = outlines[first.glyphName]
            if (first.glyphName in marks or base.empty or hasattr(first, 'transform')
                    or any(f['glyf'][name].components[0].y for f in fonts)):
                continue
            area = np.ptp(base.edge[1])*np.ptp(base.rise[1])
            if all(c.glyphName in marks or outlines[c.glyphName].empty
                   or np.ptp(outlines[c.glyphName].edge[1])*np.ptp(outlines[c.glyphName].rise[1]) < ACCENT_AREA*area
                   for c in glyph.components[1:]):
                follow[name] = (first.glyphName, np.array([f['glyf'][name].components[0].x for f in fonts], float),
                                len(base.flags))
        elif name in origin and origin[name][0] != name and origin[name][0] in origin:
            source = origin[name][0]
            follow[name] = (source, stems[name]-stems[source], None)
    # A letter drawn exactly as a box capital (Greek Eta and Cyrillic En are
    # H) keeps step with it.
    for name, outline in outlines.items():
        if name in follow or name in twins or glyf[name].isComposite():
            continue
        for twin in twins:
            base = outlines[twin]
            if outline.ends == base.ends and outline.flags == base.flags:
                moved = outline.x[1]-base.x[1]
                if np.abs(moved-moved[0]).max() <= 1 and np.abs(outline.y[1]-base.y[1]).max() <= 1:
                    follow[name] = (twin, outline.x[:, 0]-base.x[:, 0], None)
    return follow


# --------------------------------------------------------------------------
# Fitting a glyph to the cell


def kinds(outlines, cmap):
    """Capital, lowercase or other, for every glyph: alternates take the kind
    of the encoded glyph they are named after."""
    encoded = {}
    for code, name in cmap.items():
        category = unicodedata.category(chr(code))
        encoded.setdefault(name, 'upper' if category == 'Lu' else 'lower' if category.startswith('L') else 'other')
    return {name: encoded.get(name, encoded.get(name.split('.')[0], 'other')) for name in outlines}


class Fit(NamedTuple):
    """How one glyph is fitted at one weight."""
    position: float  # where on the weight axis x is taken from
    rise: float  # and y
    scale: float  # horizontal scale
    shift: float  # horizontal shift, after scaling
    # The glyph whose heights y is brought back to when it comes from another
    # weight, and how many leading points that covers: all of them (None), or
    # a base letter's, leaving the accents after it at the weight asked for.
    # No glyph at all for a symbol placed by `lift`.
    levelled: Optional[tuple]
    lift: tuple = (1.0, 0.0)  # vertical scale and shift, for symbols set to Roboto Mono's box


class Fitter:
    def __init__(self, axis, outlines, marks, em, x_height, cmap, defaults, composites, slant, pivot, declared,
                 optional=None):
        self.axis, self.outlines, self.marks = axis, outlines, marks
        self.slant, self.pivot = slant, pivot
        # The weight the font is sold as. Everything taken from Roboto Mono is
        # read at this weight, whichever weight of Lato the outlines come from.
        self.declared = declared
        self.em = em
        self.cell = MODEL['cell']*em
        self.x_height = x_height
        # Stroke weight along the axis, for telling bare strokes from letters.
        self.stem = np.array([(self.thickness(outlines['n'], p)+self.thickness(outlines['H'], p))/2
                              for p in axis.peaks])
        self.dot = np.ptp(outlines['period'].edge, axis=1)
        self.curves = {kind: np.array(curve) for kind, curve in MODEL['ink_width'].items()}
        self.kinds = kinds(outlines, cmap)
        skipped = {cmap[ord(ch)] for ch in SKIPPED}

        def letter(ch):  # the form the mono shows for a character
            return outlines[defaults.get(cmap[ord(ch)], cmap[ord(ch)])]

        # Lato's own mean widths along the axis, the yardsticks its glyphs are read against.
        self.units = {kind: np.mean([np.ptp(letter(ch).edge, axis=1) for ch in members
                                     if cmap[ord(ch)] not in skipped], axis=0)
                      for kind, members in (('upper', string.ascii_uppercase), ('lower', string.ascii_lowercase),
                                            ('other', string.digits))}
        self.named = {cmap[ord(ch)]: MODEL['named_ink_width'][ch]*em for ch in NAMED}
        # H, M, N, U and r are set to Roboto Mono's width for them at each weight.
        self.box = {defaults.get(cmap[ord(ch)], cmap[ord(ch)]): np.array(rows) for ch, rows in MODEL['matched_widths'].items()}
        # Some stand with their left side where Roboto Mono's is, and are not balanced.
        self.lefts = {defaults.get(cmap[ord(ch)], cmap[ord(ch)]): np.array(MODEL['left_edges'][ch]) for ch in FLUSH}
        # Every printable ASCII character balances, left to right, where Roboto Mono's does.
        self.masses = {defaults.get(cmap[ord(ch)], cmap[ord(ch)]): np.array(rows)
                       for ch, rows in MODEL['centre_of_mass'].items()}
        # ASCII punctuation and symbols sit where Roboto Mono puts them.
        # A form offered in place of a default one is balanced as the default is.
        for name, alternate in (optional or {}).items():
            if name in self.masses:
                self.masses.setdefault(alternate, self.masses[name])
        # Lato's italic g has two storeys as well, but is built another way and is left as it is.
        self.storeyed = set() if slant else {cmap[ord(ch)] for ch in STOREYED}
        self.loops = {}
        self.symbols = {cmap[ord(ch)]: np.array(rows) for ch, rows in MODEL['symbol_boxes'].items()}
        self.fixed = {'I.ss05', 'I', 'J', 'Je-cy'} | {name for _, _, names in STEM_LETTERS for name in names}
        # The x-height is raised to the share of the cap height it has in
        # Roboto Mono, for lowercase letters that stand on the baseline (or
        # below it) and reach the x-height.
        self.x_share = np.array(MODEL['x_height'])
        self.f_top = np.array(MODEL['f_height'])
        self.finished = set()  # glyphs drawn with their final heights already
        # Letters built as a spine between two arcs, whose spine is rebalanced after fitting.
        self.spined = {defaults.get(cmap[ord(ch)], cmap[ord(ch)]) for ch in SPINED}
        self.spines = {}
        self.clears = {}
        self.x_top, self.cap_top = outlines[cmap[ord('x')]].rise.max(axis=1), outlines[cmap[ord('H')]].rise.max(axis=1)
        self.raised = {name for name, outline in outlines.items()
                       if name not in marks and outline.segments is not None and self.kinds.get(name) == 'lower'
                       and outline.rise[1].min() <= 0.1*self.x_top[1] and outline.rise[1].max() >= 0.9*self.x_top[1]}
        # Descenders: Lato's are shallower than Roboto Mono's and look tight in
        # the mono, so they are drawn down to Roboto Mono's depth.
        self.depth = np.array(MODEL['descender'])
        self.deepest = np.max([self.reach(letter(ch)) for ch in DESCENDING], axis=0)
        self.deep = {name for name, outline in outlines.items()
                     if name not in composites and name not in marks and outline.segments is not None
                     and self.kinds.get(name) == 'lower' and self.reach(outline)[1] >= DEEP*self.deepest[1]
                     and outline.rise[1].max() >= 0.5*x_height}  # a letter standing on the line, not a mark below it
        self.widest = MODEL['widest_ink']*em  # at Regular
        grown = MODEL['weight_growth']
        self.grows = {}
        for ch, rows in grown['glyphs'].items():
            self.grows[cmap[ord(ch)]] = self.grows[defaults.get(cmap[ord(ch)], cmap[ord(ch)])] = np.array(rows)
        for name, alternate in (optional or {}).items():
            if name in self.grows:
                self.grows.setdefault(alternate, self.grows[name])
        # 9 is the 6 turned over, and widens with weight as the 6 does.
        self.grows.update({nine: self.grows[six] for nine, six in NINES.items() if six in self.grows})
        self.grows_kind = {kind: np.array(rows) for kind, rows in grown['kinds'].items()}
        self.grows_widest = np.array(grown['widest'])
        # How much of the squeeze the stems give way to, from M, W, m and w.
        self.give = (1-MODEL['squeezed_vertical_stroke'])/(1-MODEL['squeezed_width'])

    def width(self, outline, position):
        return np.ptp(self.axis.at(outline.edge, position))

    @staticmethod
    def reach(outline):
        """How far below the baseline an outline goes, master by master."""
        return -np.concatenate(outline.segments[2:], axis=1).min(axis=1)

    def descend(self, y, depth, weight):
        """Draw a descender down to Roboto Mono's depth. Everything below the
        baseline is stretched except the lowest band, one stroke thick, which
        only moves: the foot of a hook keeps its weight."""
        factor = float(np.interp(self.declared, self.depth[:, 0], self.depth[:, 1]))*self.em/self.axis.at(self.deepest, weight)
        if factor <= 1:
            return y
        drop = depth*(factor-1)
        body = depth-self.axis.at(self.stem, weight)  # from the baseline down to the lowest band
        if body < 0.4*depth:
            return np.where(y < 0, y*factor, y)
        return np.where(y >= 0, y, np.where(y >= -body, y*(body+drop)/body, y-drop))

    def growth(self, name, weight):
        """How much wider than at Regular a glyph is drawn at `weight`: what
        Roboto Mono does for the same letter, or for its kind of glyph."""
        rows = self.grows.get(name, self.grows_kind[self.kinds.get(name, 'other')])
        return float(np.interp(self.declared, rows[:, 0], rows[:, 1]))

    def target(self, name, weight):
        """Ink width for a glyph at `weight`: its width in the Regular mono,
        read off the curves from Lato's own Regular proportions, then widened
        or narrowed with weight as Roboto Mono's letters are. Without that
        last step a bold y is four fifths the width of Roboto Mono's."""
        if name in self.box:
            rows = self.box[name]
            return float(np.interp(self.declared, rows[:, 0], rows[:, 1]))*self.em
        if name in self.named:
            return self.named[name]*self.growth(name, weight)
        kind = self.kinds.get(name, 'other')
        curve = self.curves[kind]
        width, unit = self.width(self.outlines[name], 0.0), self.axis.at(self.units[kind], 0.0)
        if width/unit < curve[0, 0]:  # narrower than anything measured: keep the first ratio
            target = width*curve[0, 1]/curve[0, 0]*self.em/unit
        else:
            target = min(self.widest, float(np.interp(width/unit, curve[:, 0], curve[:, 1]))*self.em)
        if name in self.storeyed:
            target = min(self.widest, target*WIDER)
        # Figures and symbols are squeezed where they must be, never widened:
        # the references leave them alone, and small forms such as superiors
        # would otherwise be read as narrow letters.
        if kind == 'other':
            target = min(target, width)
        return target*self.growth(name, weight)

    def thickness(self, outline, weight, position=None, scale=1.0, scan=None):
        """Stroke thickness with y taken at `weight` and x at `position`."""
        xa, xb, ya, yb = outline.segments
        scan = scan or Scan(self.axis.at(ya, weight), self.axis.at(yb, weight))
        position = weight if position is None else position
        return scan.thickness(self.axis.at(xa, position)*scale, self.axis.at(xb, position)*scale)

    def barless(self, outline, weight):
        """True for a glyph none of whose strokes lies nearer level than
        upright: W, v, N, a slash. An r or a k has no bar, but its arm
        carries horizontal weight all the same."""
        xa, xb, ya, yb = (self.axis.at(v, weight) for v in outline.segments)
        height = max(ya.max(), yb.max())-min(ya.min(), yb.min())
        runs = Scan(xa, xb, 0.1).runs(ya, yb)
        return sum(length < 0.4*height and a > LEVEL and b > LEVEL for length, a, b in runs) < 2

    def solve(self, outline, target, weight):
        """(x position, y position) on the weight axis, such that scaling the
        glyph to `target` leaves its strokes as thick as they are at `weight`.

        The thickness is measured on the fitted outline itself, not assumed
        from the stems of the masters: diagonals gain weight at their own
        rate. A glyph with horizontal strokes keeps its y coordinates, and
        with them the weight of those strokes. One without has nothing to
        protect there, and taking x and y from different weights would pull
        the two edges of each diagonal out of parallel, so it takes both from
        the same heavier weight."""
        axis = self.axis
        if outline.segments is None:
            return weight, weight
        width = self.width(outline, weight)
        scan = Scan(axis.at(outline.segments[2], weight), axis.at(outline.segments[3], weight))
        now = self.thickness(outline, weight, scan=scan)
        if now is None or now > STEMLESS*width:
            return weight, weight
        together = self.barless(outline, 0.0)  # judged on the default master, so every weight agrees
        squeeze = target/width
        wanted = now*(1-self.give*(1-squeeze) if squeeze < 1 else 1.0)

        def excess(position):
            scale = target/self.width(outline, position)
            if together:
                return self.thickness(outline, position, position, scale)-wanted
            return self.thickness(outline, weight, position, scale, scan)-wanted

        xa, xb, ya, yb = outline.segments

        def counters(position):
            rise = position if together else weight
            return Scan(axis.at(ya, rise), axis.at(yb, rise)).counters(
                axis.at(xa, position)*target/self.width(outline, position),
                axis.at(xb, position)*target/self.width(outline, position))

        gaps = counters(weight)[0]

        def open_at(position):
            """Past the heaviest master the outline is Lato drawn on: allowed
            only while most of the counters the scanlines cross are still
            there (strokes that meet may merge a scanline sooner) and average
            a third of a stroke in width."""
            found, gap = counters(position)
            return found >= MERGED*gaps and gap >= OPEN*wanted

        position = self.seek(excess, weight, BEYOND, open_at)
        return position, (position if together else weight)

    def seek(self, excess, weight, beyond=0.0, allowed=None):
        """Where on the weight axis `excess` (strokes too thick: positive)
        comes to nothing. Walk from the weight asked for towards heavier or
        lighter until it changes sign, then close in. Far-apart x and y can
        cross an outline over itself, so the ends of the axis are not tried
        first. `beyond` lets the walk run past the heaviest master, for as
        long as `allowed` says the outline holds up there."""
        heavier = excess(weight) < 0
        heaviest = float(self.axis.peaks[-1])
        near, limit = weight, heaviest+beyond if heavier else float(self.axis.peaks[0])
        while True:
            far = min(near+STRIDE, limit) if heavier else max(near-STRIDE, limit)
            if far > heaviest and allowed is not None and not allowed(far):
                return max(near, min(heaviest, far))
            try:
                crossed = (excess(far) < 0) != heavier
            except TypeError:  # the outline has no strokes left to measure there
                return near
            if crossed:
                break
            if far == limit:
                return limit
            near = far
        for _ in range(14):
            middle = (near+far)/2
            near, far = (middle, far) if (excess(middle) < 0) == heavier else (near, middle)
        return (near+far)/2

    def dot_weight(self, weight):
        """The heavier weight a full stop is taken from, to enlarge it."""
        return float(np.interp(MODEL['dot_scale']*self.axis.at(self.dot, weight), self.dot, self.axis.peaks))

    def boxed(self, name, weight):
        """Fit an ASCII symbol to the place Roboto Mono gives it in the cell.

        Its ink is centred where Roboto Mono's is, across and up. Its size
        follows too wherever size is form: the span of a bracket, the reach
        of an asterisk, the length of a hyphen. Where a dimension is simply
        the thickness of a stroke (the width of a bar, the height of a
        hyphen, a dot either way) it stays Lato's. And where a shape is
        resized its strokes keep their weight, x and y each taken from the
        point on the weight axis that makes them so."""
        outline, axis = self.outlines[name], self.axis
        rows = self.symbols[name]
        left, right, bottom, top = (float(np.interp(self.declared, rows[:, 0], rows[:, i]))*self.em for i in (1, 2, 3, 4))
        left, right = max(left, 0.0), min(right, self.cell)  # Roboto Mono's bold ampersand leans out of its cell
        base = self.dot_weight(weight) if name in DOTS else weight
        xa, xb, ya, yb = outline.segments
        span, level = np.concatenate([xa, xb], axis=1), np.concatenate([ya, yb], axis=1)  # every point of the flattened outline

        def wide(position):
            return float(np.ptp(axis.at(span, position)))

        def tall(position):
            return float(np.ptp(axis.at(level, position)))

        def across(nx, ny, sx, sy):  # thickness of upright strokes
            return Scan(axis.at(ya, ny)*sy, axis.at(yb, ny)*sy).thickness(axis.at(xa, nx)*sx, axis.at(xb, nx)*sx)

        def up(nx, ny, sx, sy):  # thickness of level strokes
            return Scan(axis.at(xa, nx)*sx, axis.at(xb, nx)*sx).thickness(axis.at(ya, ny)*sy, axis.at(yb, ny)*sy)

        def kind(thickness, size, other):
            if thickness is not None and thickness < STEMLESS*size:
                return 'form'
            return 'length' if size > LONG*other else 'stroke'

        # What each dimension is, is judged on the default master, so that
        # every weight treats the symbol alike; a bold asterisk is still a form.
        # Lato's italic keeps | upright, so with the slant removed it leans
        # back and its box is far wider than its stroke. Width is judged in
        # whichever frame, upright or as drawn, shows the shape narrower;
        # read the first way the bar was squeezed to half its weight.
        drawn = float(np.ptp(axis.at(span, 0.0)+(axis.at(level, 0.0)-self.pivot)*self.slant))
        x_kind = kind(across(0.0, 0.0, 1, 1), min(wide(0.0), drawn), tall(0.0))
        y_kind = kind(up(0.0, 0.0, 1, 1), tall(0.0), wide(0.0))
        stem, bar = across(base, base, 1, 1), up(base, base, 1, 1)
        if stem is None and x_kind == 'form':  # nothing to measure at this weight: resize freely
            x_kind = 'length'
        if bar is None and y_kind == 'form':
            y_kind = 'length'

        def sx(position):
            return 1.0 if x_kind == 'stroke' else (right-left)/wide(position)

        def sy(position):
            return 1.0 if y_kind == 'stroke' else (top-bottom)/tall(position)

        nx = ny = base
        if x_kind == y_kind == 'form' and self.barless(outline, 0.0):
            nx = ny = self.seek(lambda n: across(n, n, sx(n), sy(n))-stem, base)
        else:
            if x_kind == 'form':
                nx = self.seek(lambda n: across(n, base, sx(n), sy(base))-stem, base)
            if y_kind == 'form':
                ny = self.seek(lambda n: up(nx, n, sx(nx), sy(n))-bar, base)
        edge, rise = axis.at(span, nx)*sx(nx), axis.at(level, ny)*sy(ny)
        return Fit(nx, ny, sx(nx), (left+right)/2-(edge.min()+edge.max())/2, None,
                   (sy(ny), (bottom+top)/2-(rise.min()+rise.max())/2))


    def own(self, name, weight):
        """(x position, y position, x scale) for a glyph fitted on its own."""
        outline = self.outlines[name]
        if name in DOTS:
            position = self.dot_weight(weight)
            return position, position, 1.0
        width = self.width(outline, weight)
        height = np.ptp(self.axis.at(outline.rise, weight))
        stem = self.axis.at(self.stem, weight)
        letter = height >= TALL*self.x_height and width >= NARROW*stem
        if name in self.fixed or (not letter and name not in self.named):
            widest = self.widest*float(np.interp(self.declared, self.grows_widest[:, 0], self.grows_widest[:, 1]))
            if width <= widest:
                return weight, weight, 1.0
            target = widest
        else:
            target = self.target(name, weight)
        position, rise = self.solve(outline, target, weight)
        if name in self.box:
            # A width taken from Roboto Mono is met exactly: by the whole outline, where a
            # curve swells past its points, not by its on-curve points alone.
            return position, rise, target/np.ptp(self.axis.at(np.concatenate(outline.segments[:2], axis=1), position))
        return position, rise, target/self.width(outline, position)

    def place(self, outline, weight, position, scale):
        """Shift that splits the leftover space much as the side bearings did."""
        edge = self.axis.at(outline.edge, weight)
        left, right = edge.min(), self.axis.at(outline.advance, weight)-edge.max()
        share = 0.5
        if left+right > 0.02*self.em:
            share = 0.5+MODEL['placement']*(float(np.clip(left/(left+right), 0, 1))-0.5)
        # Every point of the flattened outline: a curve can swell past its
        # on-curve points, most of all when x is taken from past the heaviest master.
        fitted = self.axis.at(np.concatenate(outline.segments[:2], axis=1), position)*scale
        shift = (self.cell-np.ptp(fitted))*share-fitted.min()
        if np.ptp(fitted) <= self.cell:  # and so keep the ink inside the cell wherever it fits
            shift = float(np.clip(shift, -fitted.min(), self.cell-fitted.max()))
        return shift

    def fit(self, name, weight, done):
        """The Fit of one glyph at one weight."""
        if name in done:
            return done[name]
        outline = self.outlines[name]
        result = None
        if name in self.follow:
            base, offset, count = self.follow[name]
            led = self.fit(base, weight, done)
            shift = led.shift-led.scale*self.axis.at(offset, led.position)
            edge = self.axis.at(np.concatenate(outline.segments[:2], axis=1), led.position)*led.scale+shift
            if edge.min() >= 0 and edge.max() <= self.cell:
                result = led._replace(shift=shift, levelled=led.levelled and (led.levelled[0], count))
        if result is None:
            if name in self.symbols:
                result = self.boxed(name, weight)
            else:
                position, rise, scale = self.own(name, weight)
                result = Fit(position, rise, scale, self.place(outline, weight, position, scale), (name, None))
            # A glyph that an ASCII character follows (the dotless i that i
            # is built on) is balanced as that character, so the two agree.
            judged, offset = self.led.get(name, (name, None))
            # (Not the reshaped g: Roboto Mono's has one storey, and balances elsewhere.)
            if judged in self.lefts:
                result = self.flush(judged, weight, result, offset)
            elif judged in self.masses and judged not in self.storeyed:
                result = self.balance(judged, weight, result, offset)
        done[name] = result
        return result

    def flush(self, name, weight, fitted, offset=None):
        """Shift a fit so that the ink of `name` begins where the same
        character of Roboto Mono begins, as far as the cell allows."""
        outline, rows = self.outlines[name], self.lefts[name]
        x = self.axis.at(np.concatenate(outline.segments[:2], axis=1), fitted.position)*fitted.scale+fitted.shift
        if offset is not None:
            x -= fitted.scale*self.axis.at(offset, fitted.position)
        wanted = float(np.interp(self.declared, rows[:, 0], rows[:, 1]))*self.em
        low, high = EDGE-x.min(), self.cell-EDGE-x.max()
        if low > high:
            return fitted
        return fitted._replace(shift=fitted.shift+float(np.clip(wanted-x.min(), low, high)))

    def balance(self, name, weight, fitted, offset=None):
        """Shift a fit so that the ink of `name` balances, left to right,
        where the same character of Roboto Mono does, as far as the cell
        allows. `offset` is where `name` stands from the glyph being fitted."""
        outline, rows = self.outlines[name], self.masses[name]
        x = self.axis.at(outline.x, fitted.position)*fitted.scale+fitted.shift
        if offset is not None:
            x -= fitted.scale*self.axis.at(offset, fitted.position)
        paths = polylines(x, self.heights(name, weight, fitted), outline.ends, outline.flags)
        wanted = float(np.interp(self.declared, rows[:, 0], rows[:, 1]))*self.em
        low, high = EDGE-x.min(), self.cell-EDGE-x.max()
        if low > high:
            return fitted
        return fitted._replace(shift=fitted.shift+float(np.clip(wanted-centre_of_mass(paths), low, high)))

    def heights(self, name, weight, fitted):
        """y coordinates for a fitted glyph. Where they are taken from another
        weight they are stretched back, by a hair, to the top and bottom the
        glyph has at the weight asked for; a descender is then drawn down; a
        symbol goes where its lift puts it."""
        outline = self.outlines[name]
        if fitted.levelled is None:
            return self.axis.at(outline.y, fitted.rise)*fitted.lift[0]+fitted.lift[1]
        levelled, count = fitted.levelled
        y = self.axis.at(outline.y, weight)
        if fitted.rise != weight:
            level = np.concatenate(self.outlines[levelled].segments[2:], axis=1)  # every point of the flattened outline
            there, here = self.axis.at(level, fitted.rise), self.axis.at(level, weight)
            moved = here.min()+(self.axis.at(outline.y, fitted.rise)-there.min())*np.ptp(here)/np.ptp(there)
            y[:count] = moved[:count]
        if levelled in self.finished:
            return y
        if levelled in self.deep:
            y[:count] = self.descend(y[:count], self.axis.at(self.reach(self.outlines[levelled]), weight), weight)
        if levelled in self.raised:
            y = self.raise_x_height(y, outline.ends, self.clear_above(name), weight)
        if levelled in self.spined:
            y[:count] = self.thin_spine(levelled, weight, fitted, y[:count])
        if levelled in self.storeyed:
            y[:count] = self.open_loop(levelled, weight, fitted, y[:count])
        return y

    def open_loop(self, name, weight, fitted, y):
        """Give the lower counter of a double-storey g more room.

        In Lato the loop is pressed flat between the bowl and the descender
        line: its counter is shallower than the bowl's, and it is the first
        thing to close up at text sizes. The gap between bowl and loop is
        drawn in to LINK of itself, which lifts the stroke over the loop.
        The other descenders are drawn down to Roboto Mono's depth, which
        would deepen the loop by a sixth; it reaches DEPTH as deep, about
        where Lato has it. The loop is made to fill that room as a
        letter is made wider: its heights are taken from a lighter weight
        of Lato and scaled up, until the strokes over and under it are as
        heavy as they were. So it keeps the round of Lato's loop; stretching
        only its counter would square it off. The bowl and the ear do not
        change, and the link between the storeys is eased from one to the
        other. The letter is also fitted WIDER (see target), which widens
        loop and bowl in step with the taller loop."""
        if name not in self.loops:
            outline = self.outlines[name]
            x = self.axis.at(outline.x, fitted.position)*fitted.scale

            def levels(heights):
                return storeys(polylines(x, heights, outline.ends, outline.flags))

            self.loops[name] = None
            now = levels(y)
            if now:
                floor, under, over, bowl = now
                top, bottom = over+(1-LINK)*(bowl-over), y.min()*DEPTH  # where the loop is to reach
                strokes = floor-y.min()+over-under

                def drawn(position):
                    """The loop as Lato draws it at `position`, scaled to reach from `bottom` to `top`."""
                    light = self.axis.at(outline.y, position)
                    found = levels(light)
                    if not found:
                        return None
                    scale = (top-bottom)/(found[2]-light.min())
                    return light.min(), scale, scale*(found[0]-light.min()+found[2]-found[1])-strokes

                # (Lighter if the loop is to be taller than Lato's, heavier if shorter.)
                low, high = float(self.axis.peaks.min()), float(self.axis.peaks.max())
                for _ in range(14):
                    middle = (low+high)/2
                    trial = drawn(middle)
                    low, high = (middle, high) if trial is None or trial[2] < 0 else (low, middle)
                if drawn(high):
                    self.loops[name] = (over, bowl, bottom, high)+drawn(high)[:2]
        if self.loops[name] is None:
            return y
        over, bowl, bottom, position, foot, scale = self.loops[name]
        loop = bottom+(self.axis.at(self.outlines[name].y, position)[:len(y)]-foot)*scale
        share = np.clip((y-over)/(bowl-over), 0, 1)  # 0 in the loop, 1 from the bowl up
        return loop*(1-share)+y*share

    def thin_spine(self, name, weight, fitted, y):
        """Bring the spine of s back into proportion with its arcs.

        Widening s lays its spine flatter, and raising the x-height deepens
        it, so across the stroke it comes out heavier while the arcs, which
        are level, keep Lato's weight exactly. The band the spine runs
        through is drawn in about its middle, and the counters either side
        take up the room, until spine and arcs stand in the proportion they
        have in Lato at this weight. The arcs do not move."""
        if name not in self.spines:
            outline = self.outlines[name]
            x = self.axis.at(outline.x, fitted.position)*fitted.scale
            before = spine_and_arcs(polylines(self.axis.at(outline.x, weight), self.axis.at(outline.y, weight),
                                              outline.ends, outline.flags))
            after = spine_and_arcs(polylines(x, y, outline.ends, outline.flags))
            self.spines[name] = None
            if before and after:
                wanted = before[0][1]/(before[0][0]+before[0][2])
                arc, foot, head, under = after[1]
                middle = (foot+head)/2

                def drawn_in(share):
                    return [arc, middle-share*(middle-foot), middle+share*(head-middle), under]

                def excess(share):
                    moved = np.where((y > arc) & (y < under), np.interp(y, [arc, foot, head, under], drawn_in(share)), y)
                    strokes = spine_and_arcs(polylines(x, moved, outline.ends, outline.flags))[0]
                    return strokes[1]/(strokes[0]+strokes[2])-wanted

                if arc < foot < head < under and excess(1.0) > 0:
                    low, high = 0.7, 1.0
                    for _ in range(12):
                        middle_share = (low+high)/2
                        low, high = (middle_share, high) if excess(middle_share) < 0 else (low, middle_share)
                    self.spines[name] = [arc, foot, head, under], drawn_in((low+high)/2)
        if self.spines[name] is None:
            return y
        knots, moved = self.spines[name]
        return np.where((y > knots[0]) & (y < knots[3]), np.interp(y, knots, moved), y)

    def clear_above(self, name):
        """For each contour of a glyph, whether it stands clear above the
        letter: wholly over the x-height and touching nothing that comes
        down below it. A dot or an accent does; the bar added to the top of
        l does not, though it is a contour of its own."""
        if name not in self.clears:
            outline = self.outlines[name]
            line = self.x_top[1]*CLEAR
            boxes, start = [], 0
            for end in outline.ends:
                x, y = outline.x[1][start:end+1], outline.y[1][start:end+1]
                boxes.append((x.min(), x.max(), y.min(), y.max()))
                start = end+1
            letter = [b for b in boxes if b[2] <= line]
            self.clears[name] = [b[2] > line and not any(b[0] < o[1] and o[0] < b[1] and b[2] < o[3] and o[2] < b[3]
                                                          for o in letter) for b in boxes]
        return self.clears[name]

    def x_heights(self, weight):
        """(Lato's x-height, how far it is raised) at `weight`: up to the share
        of the cap height that Roboto Mono's x-height has."""
        rows = self.x_share
        before = self.axis.at(self.x_top, weight)
        after = float(np.interp(self.declared, rows[:, 0], rows[:, 1]))*self.axis.at(self.cap_top, weight)
        return before, max(after-before, 0.0)

    def raise_x_height(self, y, ends, clears, weight):
        """Raise the x-height of a lowercase letter without touching its
        strokes or its other heights.

        One stroke's depth at the baseline stays put and one at the x-height
        moves up whole, so the feet, bars, arches and bowl tops keep their
        weight; the body between them is stretched. Above the x-height an
        ascender is taken up less and less, and its top, one stroke deep,
        not at all. A dot or an accent standing clear above the letter moves
        up by half the rise, which keeps its distance in proportion."""
        before, rise = self.x_heights(weight)
        if not rise:
            return y
        stroke = self.axis.at(self.stem, weight)
        # The band that moves up whole: a stroke deep, and never so shallow
        # that it misses the crossbar of t, which sits a little under the
        # x-height however light the weight.
        band = max(stroke, BAND*before)
        clear = before*CLEAR  # above the overshoot of the roundest letter
        result, start = y.copy(), 0
        for end, apart in zip(ends, clears):
            part = y[start:end+1]
            if apart:
                moved = part+rise/2
            else:
                body = (before-stroke-band+rise)/(before-stroke-band)
                crown = part.max()-stroke  # where the top stroke of an ascender begins
                above = (part+rise*(crown-part)/(crown-clear)) if crown > clear else part+rise
                moved = np.select([part <= stroke, part <= before-band, part <= clear, part < crown],
                                  [part, stroke+(part-stroke)*body, part+rise, above],
                                  part if crown > clear else part+rise)
            result[start:end+1] = moved
            start = end+1
        return result


# --------------------------------------------------------------------------
# Assembling a font


def simple_glyph(x, y, outline):
    glyph = Glyph()
    glyph.numberOfContours = len(outline.ends)
    glyph.coordinates = GlyphCoordinates([(otRound(a), otRound(b)) for a, b in zip(x, y)])
    glyph.flags = array('B', outline.flags)
    glyph.endPtsOfContours = list(outline.ends)
    glyph.program = ttProgram.Program()
    glyph.program.fromBytecode(b'')
    return glyph


def move_anchors(font, mapping, lifts):
    """Carry mark attachment points on base glyphs along with their outlines:
    across by `mapping`, and those at the x-height up by `lifts`, as far as
    the accents drawn into the font were moved."""

    def place(name, anchor):
        if anchor is None or name not in mapping:
            return
        anchor.XCoordinate = otRound(mapping[name](anchor.XCoordinate, anchor.YCoordinate))
        if name in lifts:
            height, rise = lifts[name]
            if 0.9*height <= anchor.YCoordinate <= 1.1*height:
                anchor.YCoordinate = otRound(anchor.YCoordinate+rise)

    for lookup in font['GPOS'].table.LookupList.Lookup:
        for sub in lookup.SubTable:
            kind = lookup.LookupType
            if kind == 9:
                kind, sub = sub.ExtensionLookupType, sub.ExtSubTable
            if kind == 4:
                for name, record in zip(sub.BaseCoverage.glyphs, sub.BaseArray.BaseRecord):
                    for anchor in record.BaseAnchor:
                        place(name, anchor)
            elif kind == 5:
                for name, attach in zip(sub.LigatureCoverage.glyphs, sub.LigatureArray.LigatureAttach):
                    for component in attach.ComponentRecord:
                        for anchor in component.LigatureAnchor:
                            place(name, anchor)


def default_alternates(font):
    """Glyph -> the alternate that stands in for it, from DEFAULT_SETS; and
    the lookups of those sets, by feature tag."""
    table = font['GSUB'].table
    mapping, lookups = {}, {}
    for record in table.FeatureList.FeatureRecord:
        if record.FeatureTag in DEFAULT_SETS:
            for index in record.Feature.LookupListIndex:
                lookups[index] = record.FeatureTag
                for sub in table.LookupList.Lookup[index].SubTable:
                    sub = getattr(sub, 'ExtSubTable', sub)
                    mapping.update({name: alternate for name, alternate in sub.mapping.items()
                                    if not name.startswith(DEFAULT_SETS[record.FeatureTag])})
    return mapping, lookups


def optional_alternates(font):
    """Glyph -> the alternate the mono offers for it in its stylistic set."""
    table = font['GSUB'].table
    mapping = {}
    for record in table.FeatureList.FeatureRecord:
        if record.FeatureTag in OPTIONS:
            for index in record.Feature.LookupListIndex:
                for sub in table.LookupList.Lookup[index].SubTable:
                    mapping.update(getattr(sub, 'ExtSubTable', sub).mapping)
    return mapping


def admit(item, mapping, order):
    """Wherever a context names a plain form, let it name the alternate too."""
    if isinstance(item, otTables.Coverage):
        item.glyphs = sorted(set(item.glyphs) | {mapping[name] for name in item.glyphs if name in mapping},
                             key=order.__getitem__)
    elif isinstance(item, otTables.ClassDef):
        item.classDefs.update({mapping[name]: value for name, value in list(item.classDefs.items())
                               if name in mapping and mapping[name] not in item.classDefs})
    elif isinstance(item, otBase.BaseTable):
        for value in vars(item).values():
            admit(value, mapping, order)
    elif isinstance(item, list):
        for value in item:
            admit(value, mapping, order)


def restyle(font):
    """Make the alternates of DEFAULT_SETS the defaults and drop Lato's
    stylistic sets.

    Characters are re-encoded to the alternates. Every remaining substitution
    that started from a plain form starts from its alternate as well (so the
    superior of the new e is still found, and a mark after the barred I still
    takes its capital form), and one that led to a plain form leads to the
    alternate. Each set in OPTIONS is kept, under a new tag and name."""
    table = font['GSUB'].table
    mapping, own = default_alternates(font)
    order = font.getReverseGlyphMap()
    for cmap in font['cmap'].tables:
        if cmap.isUnicode():
            for code, name in list(cmap.cmap.items()):
                if name in mapping:
                    cmap.cmap[code] = mapping[name]
    for index, lookup in enumerate(table.LookupList.Lookup):
        for sub in lookup.SubTable:
            sub = getattr(sub, 'ExtSubTable', sub)
            if index in own:
                continue  # dropped below, with its feature
            if sub.LookupType == 1:
                moved = {name: mapping.get(result, result) for name, result in sub.mapping.items()}
                for name, result in list(moved.items()):
                    if name in mapping:
                        moved.setdefault(mapping[name], result)
                sub.mapping = moved
            elif sub.LookupType in (5, 6):
                admit(sub, mapping, order)

    tags = {r.FeatureTag for r in table.FeatureList.FeatureRecord}
    font['GSUB'].subset_feature_tags({t for t in tags if t not in DROPPED_FEATURES
                                      and (t in OPTIONS or not STYLISTIC.fullmatch(t))})
    font['GSUB'].prune_lookups()
    for record in table.FeatureList.FeatureRecord:
        if record.FeatureTag in OPTIONS:
            record.FeatureTag, label = OPTIONS[record.FeatureTag]
            record.Feature.FeatureParams = otTables.FeatureParamsStylisticSet()
            record.Feature.FeatureParams.Version = 0
            record.Feature.FeatureParams.UINameID = font['name'].addName(label)
    # Feature records are kept in order of tag; the scripts refer to them by position.
    records = table.FeatureList.FeatureRecord
    order = sorted(range(len(records)), key=lambda i: records[i].FeatureTag)
    place = {old: new for new, old in enumerate(order)}
    table.FeatureList.FeatureRecord = [records[i] for i in order]
    for script in table.ScriptList.ScriptRecord:
        for system in [script.Script.DefaultLangSys]+[r.LangSys for r in script.Script.LangSysRecord]:
            if system is not None:
                system.FeatureIndex = sorted(place[i] for i in system.FeatureIndex)
                if system.ReqFeatureIndex != 0xFFFF:
                    system.ReqFeatureIndex = place[system.ReqFeatureIndex]
    return mapping


def prune_glyphs(font):
    """Drop the glyphs nothing leads to any more: Lato's other alternates, and
    the plain forms the defaults replaced."""
    options = subset.Options()
    options.layout_features = ['*']
    options.layout_scripts = ['*']
    options.name_IDs = ['*']
    options.name_languages = ['*']
    options.name_legacy = True
    options.legacy_cmap = True
    options.symbol_cmap = True
    options.glyph_names = True
    options.notdef_outline = True
    options.prune_unicode_ranges = False
    options.prune_codepage_ranges = False
    options.drop_tables = []
    subsetter = subset.Subsetter(options)
    subsetter.populate(unicodes=set(font.getBestCmap()))
    subsetter.subset(font)


def set_names(font, label, italic, bold):
    names = font['name']
    for nid, value in {1: FAMILY, 2: label, 4: FAMILY+' '+label, 6: FAMILY.replace(' ', '')+'-'+label,
                       16: FAMILY, 17: label}.items():
        names.setName(value, nid, 3, 1, 0x409)
        names.setName(value, nid, 1, 0, 0)
    names.names = [n for n in names.names if n.nameID != 25]
    unique = names.getDebugName(5).split(';')[0]+';'+FAMILY.replace(' ', '')+'-'+label
    names.setName(unique, 3, 3, 1, 0x409)
    names.setName(unique, 3, 1, 0, 0)
    font['OS/2'].fsSelection = (font['OS/2'].fsSelection & ~0x61) | (1 if italic else 0) | (0x20 if bold else (0 if italic else 0x40))
    font['head'].macStyle = (1 if bold else 0) | (2 if italic else 0)


def build(vf, axis, slant, pivot, masters, label, weight, italic, source=None):
    """One font: `weight` is what it is sold as, `source` the weight of Lato
    its outlines are fitted from (the same unless told otherwise)."""
    source = weight if source is None else source
    fonts, default, originals, origin, stems, tails, upper = masters
    outlines = originals.copy()
    em = vf['head'].unitsPerEm
    cell = otRound(MODEL['cell']*em)
    font = instantiateVariableFont(vf, {'wght': source}, inplace=False, overlap=OverlapMode.KEEP_AND_DONT_SET_FLAGS)
    classes = font['GDEF'].table.GlyphClassDef.classDefs
    marks = {n for n in font.getGlyphOrder() if classes.get(n) == 3 or not default['hmtx'][n][0]}
    fitter = Fitter(axis, outlines, marks, em, font['OS/2'].sxHeight, vf.getBestCmap(),
                    default_alternates(font)[0], {n for n in font.getGlyphOrder() if default['glyf'][n].isComposite()},
                    slant, pivot, weight, optional_alternates(font))
    here = axis.position(source)
    redraw_tails(fitter, fonts, tails, upper, here)
    chosen = default_alternates(font)[0]
    follow = bases(default, fonts, outlines, origin, stems, marks,
                   [chosen.get(name, name) for name in (vf.getBestCmap()[ord(ch)] for ch in MODEL['matched_widths'])])
    fitter.follow = follow
    fitter.led = {follow[n][0]: (n, follow[n][1]) for n in fitter.masses if n in follow}

    glyf, hmtx = font['glyf'], font['hmtx']
    anchors, done, report = {}, {}, {}
    for name in font.getGlyphOrder():
        outline = outlines[name]
        if name in marks or outline.empty:
            x, y = axis.at(outline.x, here), axis.at(outline.y, here)
            advance = 0 if name in marks else cell
        else:
            fitted = fitter.fit(name, here, done)
            position, scale, shift = fitted.position, fitted.scale, fitted.shift
            y = fitter.heights(name, here, fitted)
            x = axis.at(outline.x, position)*scale+shift
            advance = cell
            before, after = axis.at(outline.edge, here), axis.at(outline.edge, position)
            anchors[name] = (lambda ax, ay, b=before, a=after, s=scale, d=shift:
                             ((ax-(ay-pivot)*slant-b.min())/max(np.ptp(b), 1)*np.ptp(a)+a.min())*s+d+(ay-pivot)*slant)
            report[name] = {'x_weight': round(axis.weight(position)), 'scale': round(scale, 3),
                            'ink': round(float(np.ptp(axis.at(outline.edge, position))*scale))}
        glyph = glyf[name] = simple_glyph(x+(y-pivot)*slant, y, outline) if not outline.empty else Glyph()
        if outline.empty:
            glyph.numberOfContours = 0
        glyph.recalcBounds(glyf)
        hmtx[name] = (advance, getattr(glyph, 'xMin', 0))

    x_height, rise = fitter.x_heights(here)
    move_anchors(font, anchors, {name: (x_height, rise/2) for name, fitted in done.items()
                                 if fitted.levelled and fitted.levelled[0] in fitter.raised})
    font['OS/2'].sxHeight = otRound(x_height+rise)
    plain = add_slab(font, fitter, done, follow)
    restyle(font)
    offer(font, plain)
    font['GPOS'].subset_feature_tags({r.FeatureTag for r in font['GPOS'].table.FeatureList.FeatureRecord}-DROPPED_FEATURES)
    font['GPOS'].prune_lookups()
    carets = font['GDEF'].table.LigCaretList
    if carets is not None:
        font['GDEF'].table.LigCaretList = None  # positions inside ligatures that no longer apply
    font['post'].isFixedPitch = 1
    font['OS/2'].xAvgCharWidth = cell
    font['OS/2'].panose.bFamilyType, font['OS/2'].panose.bProportion = 2, 9
    font['hhea'].advanceWidthMax = cell
    for tag in ('STAT',):
        if tag in font:
            del font[tag]
    # Line metrics are Roboto Mono's, so that the mono can stand in for it
    # without lines moving: it is taller above and deeper below than Lato's.
    line = {key: otRound(value*em) for key, value in MODEL['line'].items()}
    font['hhea'].ascent = font['OS/2'].sTypoAscender = font['OS/2'].usWinAscent = line['ascent']
    font['hhea'].descent = font['OS/2'].sTypoDescender = -line['descent']
    font['OS/2'].usWinDescent = line['descent']
    font['hhea'].lineGap = font['OS/2'].sTypoLineGap = line['gap']
    font['OS/2'].usWeightClass = weight
    set_names(font, label, italic, weight == 700)
    prune_glyphs(font)
    return font, report


# --------------------------------------------------------------------------
# Hinting the storeys of g apart


def storey_rows(path, ppem):
    """The hinted g at one size as rows of pixels, top to bottom: the runs of
    dark rows (its level strokes) and of light rows (its counters, and the
    gap between its storeys), as [(is dark, rows), ...], read through the
    middle of the letter."""
    from PIL import Image, ImageDraw, ImageFont
    image = Image.new('L', (ppem*2, ppem*3), 0)
    ImageDraw.Draw(image).text((ppem//2, ppem*2), STOREYED, font=ImageFont.truetype(str(path), ppem), fill=255, anchor='ls')
    ink = np.asarray(image)/255
    columns = np.nonzero(ink.sum(axis=0) > 0)[0]
    left, right = columns.min(), columns.max()
    rows = ink[:, left+round((right-left)*0.4):left+round((right-left)*0.6)+1].mean(axis=1)
    inked = np.nonzero(rows > 0.08)[0]
    dark = rows[inked.min():inked.max()+1] >= 0.5*rows.max()
    edges = np.flatnonzero(np.diff(dark))+1
    return [(bool(dark[a]), b-a) for a, b in zip([0, *edges], [*edges, len(dark)])]


def storey_controls(path):
    """ttfautohint control instructions for the two storeys of g, from the
    font at `path` as it is hinted so far.

    Between the bowl of g and its loop there is a gap of 0.07 em: under a
    pixel below 15 px. The autohinter rounds the stroke under the bowl and
    the stroke over the loop each to whole pixels, and at some sizes sets
    them on neighbouring rows, so that the two counters are parted by one
    thick bar. At each size where g shows three level strokes and not four,
    one of the two is moved a pixel away from the other, into whichever
    counter has more rows: the stroke under the bowl up, or the stroke over
    the loop down. The top of g and its foot stay where the hinter puts
    those of every letter.

    Every accented g gets the same instructions. A stroke is moved by
    shifting the points along its two level edges; the rest follow."""
    font = TTFont(path)
    glyf, em = font['glyf'], font['head'].unitsPerEm
    letter = font.getBestCmap()[ord(STOREYED)]
    lines, contours = glyph_lines(glyf[letter], 0.0)
    levels = storeys(lines)
    if levels is None:
        return []
    _, under, over, bowl = levels
    # The counters are the two smallest contours: the loop's below the bowl's.
    inner = sorted(range(len(contours)), key=lambda i: np.ptp(contours[i][0][:, 0])*np.ptp(contours[i][0][:, 1]))[:2]
    low, high = sorted(inner, key=lambda i: contours[i][0][:, 1].min())
    reach = 0.003*em  # a level edge: the points this near its height
    box = {i: (*contours[i][0][:, 0][[contours[i][0][:, 0].argmin(), contours[i][0][:, 0].argmax()]],
               contours[i][0][:, 1].min(), contours[i][0][:, 1].max()) for i in (low, high)}
    # stroke -> (the counter it bounds, whether it lies under that counter, the height of its other edge)
    strokes = {'under the bowl': (high, True, bowl), 'over the loop': (low, False, over)}

    def edges(glyph, stroke):
        """Point numbers of the two edges of one level stroke of g, in a
        glyph that holds g moved sideways. None if g is not in the glyph."""
        parts = read(glyph)
        hole = {i: matching_contours(glyph, contours[i][0]) for i in (low, high)}
        if any(len(found) != 1 for found in hole.values()):
            return None
        hole = {i: found[0] for i, found in hole.items()}
        moved = parts[hole[high]][0][0, 0]-contours[high][0][0, 0]
        counter, below, level = strokes[stroke]
        x0, x1, y0, y1 = box[counter]
        found, start = [], 0
        for index, (part, _) in enumerate(parts):
            for number, (x, y) in enumerate(part, start):
                if index == hole[counter]:  # the counter's own edge of the stroke
                    edge = y <= y0+reach if below else y >= y1-reach
                else:  # its other edge, on the outline
                    edge = index not in hole.values() and abs(y-level) <= reach and x0 <= x-moved <= x1
                if edge:
                    found.append(number)
            start += len(part)
        return found

    moves = {}  # (stroke, shift in pixels) -> sizes
    for ppem in range(*HINTED):
        rows = storey_rows(path, ppem)
        dark = [is_dark for is_dark, _ in rows]
        if dark == [True, False, True, False, True] and rows[2][1] >= 2:  # the storeys have run together
            if rows[1][1] >= max(2, rows[3][1]):
                moves.setdefault(('under the bowl', 1), []).append(ppem)
            elif rows[3][1] >= 2:
                moves.setdefault(('over the loop', -1), []).append(ppem)
    controls = []
    for name in font.getGlyphOrder():
        if glyf[name].numberOfContours >= len(contours):
            for (stroke, shift), sizes in moves.items():
                numbers = edges(glyf[name], stroke)
                if numbers:
                    controls.append(f'{name} touch {", ".join(map(str, numbers))} y {shift} @ {", ".join(map(str, sizes))}')
    return controls


def calibrate():
    """Find, for each weight in CALIBRATED, the weight of Lato whose mono
    carries the ink of Roboto Mono at that weight: the ink of an average
    letter or figure, measured on the upright as 55_measure_mono_references.py
    measures Roboto Mono. The italic is fitted from the same weights."""
    import tempfile
    measure = importlib.import_module('55_measure_mono_references')
    vf = TTFont(ROOT/'build/Lato26-Variable/Lato26-Variable.ttf')
    axis, pivot = Axis(vf), vf['OS/2'].sxHeight/2
    masters = load_masters(vf, axis, 0.0, pivot)
    wanted = np.array(MODEL['ink'])
    heaviest = float(axis.triple[2])

    def ink(name, source):
        font, _ = build(vf, axis, 0.0, pivot, masters, name, WEIGHTS[name], False, source)
        with tempfile.TemporaryDirectory() as directory:
            font.save(Path(directory)/'trial.ttf')
            return measure.mean_ink(measure.load(Path(directory)/'trial.ttf', None))

    sources = dict(WEIGHTS)
    for name in CALIBRATED:
        target = float(np.interp(WEIGHTS[name], wanted[:, 0], wanted[:, 1]))
        a, b = float(WEIGHTS[name]), min(WEIGHTS[name]+80.0, heaviest)
        fa, fb = ink(name, a)-target, ink(name, b)-target
        for _ in range(6):
            if abs(fb) < 0.002*target or fa == fb:
                break
            a, b, fa = b, float(np.clip(b-fb*(b-a)/(fb-fa), WEIGHTS[name], heaviest)), fb
            fb = ink(name, b)-target
        sources[name] = round(b)
        print(f'{name}: fitted from Lato {sources[name]}; ink {(fb+target):.4f}, Roboto Mono {target:.4f}', flush=True)
    SOURCES_FILE.write_text(json.dumps(sources, indent=1)+'\n')
    print('Wrote', SOURCES_FILE)


def main():
    global MODEL
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--style', choices=['Upr', 'Ita', 'all'], default='all')
    ap.add_argument('--weights', nargs='*', choices=list(WEIGHTS), default=list(WEIGHTS))
    ap.add_argument('--model', type=Path, default=ROOT/'sources/data/mono-references.json')
    ap.add_argument('--output', type=Path, default=ROOT/'build/Lato26-Mono')
    ap.add_argument('--no-hint', action='store_true', help='Skip ttfautohint and the CFF export, for quick proofs')
    ap.add_argument('--calibrate', action='store_true',
                    help='Find the weight of Lato each of CALIBRATED must be fitted from to carry as much ink as Roboto '
                         'Mono at the weight it is sold as, write them to SOURCES_FILE, and stop')
    args = ap.parse_args()
    MODEL = json.loads(args.model.read_text())['model']
    if args.calibrate:
        return calibrate()
    sources = dict(WEIGHTS, **(json.loads(SOURCES_FILE.read_text()) if SOURCES_FILE.exists() else {}))
    upstream = importlib.import_module('47_build_upstream_ss05')
    from static_overlaps import remove_overlaps
    upstream.CACHE.mkdir(parents=True, exist_ok=True)

    record = ROOT/'.cache/lato-mono/fit.json'
    record.parent.mkdir(parents=True, exist_ok=True)
    reports = json.loads(record.read_text()) if record.exists() else {}
    for style in (['Upr', 'Ita'] if args.style == 'all' else [args.style]):
        italic = style == 'Ita'
        vf = TTFont(ROOT/f'build/Lato26-Variable/Lato26-Variable{"Italic" if italic else ""}.ttf')
        slant = math.tan(math.radians(-vf['post'].italicAngle))
        axis = Axis(vf)
        print('Reading masters at', [round(axis.weight(p)) for p in axis.peaks], flush=True)
        pivot = vf['OS/2'].sxHeight/2
        masters = load_masters(vf, axis, slant, pivot)
        for name in args.weights:
            label = ('Italic' if name == 'Regular' else name+'Italic') if italic else name
            font, report = build(vf, axis, slant, pivot, masters, label, WEIGHTS[name], italic, sources[name])
            overlapping = remove_overlaps(font)
            parted = []
            if not args.no_hint:
                unhinted = font
                font = upstream.hint_current(unhinted)
                # The upright g: keep its storeys apart at text sizes (the italic g is
                # Lato's own). One instruction can call for another, so the font is
                # hinted again until its g asks for nothing more.
                for _ in range(0 if italic else 3):
                    more = [line for line in storey_controls(upstream.CACHE/'static-hinted.ttf') if line not in parted]
                    if not more:
                        break
                    parted += more
                    font = upstream.hint_current(unhinted, parted)
            path = args.output/'TTF'/f'{FAMILY.replace(" ", "")}-{label}.ttf'
            path.parent.mkdir(parents=True, exist_ok=True)
            font.save(path)
            if not args.no_hint:
                otf = args.output/'OTF'/path.with_suffix('.otf').name
                otf.parent.mkdir(parents=True, exist_ok=True)
                upstream.export_otf(font, otf)
            reports[label] = report
            print('Built', label+('; overlaps kept in '+' '.join(overlapping) if overlapping else '')
                  + ('; g hinted: '+'; '.join(dict.fromkeys(line.split(' y ')[1] for line in parted)) if parted else ''), flush=True)
    # For each glyph: the weight its x coordinates were taken from, the
    # horizontal scale applied, and the ink width it arrived at.
    if args.output != ap.get_default('output'):
        return  # a trial build: the record and the package are of the family as it ships
    record.write_text(json.dumps(reports, indent=1)+'\n')
    if not args.no_hint:
        upstream.package(('Mono',))


if __name__ == '__main__':
    main()
