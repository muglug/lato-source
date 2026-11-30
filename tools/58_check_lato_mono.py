#!/usr/bin/env python3
"""Check every Lato26 Mono font against the Lato26 static of the same style.

  * fixed pitch: every advance is the cell or zero, and the zero-width glyphs
    are the ones Lato26 has; all ink lies inside the cell
  * no character lost; the barred I, tailed l and the ss09 a and e are the
    defaults, and the forms they replace are gone
  * features: Lato's stylistic sets are gone, ss01 gives the single-storey g
    and Lato's plain r
  * heights unchanged: each glyph reaches as high and as low as in Lato26
    (the enlarged dots and the ASCII symbols apart), except that descenders
    reach Roboto Mono's depth and the x-height is Roboto Mono's share of the
    cap height
  * g, r and 9: the loop of the upright g reaches its share of the descender
    depth, and hinted its two storeys stay apart from 12 to 20 px; r carries
    the bars of i; 9 is the 6 turned over
  * the line metrics are Roboto Mono's
  * stroke weights kept: stems and bars measured on rendered letters, mono
    against Lato26. Squeezed letters may thin as far as the references did
  * H, M, N, U, the plain r, n, h and u are as wide as Roboto Mono's at
    the same weight; C, n, h and u begin where Roboto Mono's do; ASCII
    punctuation and symbols are as high in the cell as Roboto Mono's; and
    every other ASCII character balances, left to right, where Roboto Mono's
    does (the single-storey g and the plain r standing for their own)
  * weight: from Regular up, each upright carries the ink of Roboto Mono at
    the weight it is sold as
  * layout: no kerning, no ligatures; marks still attach over their bases

Writes build/proofs/lato-mono-validation.json and exits non-zero on failure.
"""
import importlib
import json
import math
import sys
import tempfile
import unicodedata
from pathlib import Path

import numpy as np
import uharfbuzz as hb
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import OverlapMode, instantiateVariableFont
from scipy import ndimage
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
measure = importlib.import_module('55_measure_mono_references')
build = importlib.import_module('56_build_lato_mono')

MONO = ROOT/'build/Lato26-Mono/TTF'
SANS = ROOT/'build/Lato26-Desktop/Lato26/TTF'
PLAIN = 'EFLTnhuoecadbpq'  # refitted with little change of width
BARS = 'HEFLTZez'  # letters with a clean horizontal stroke
DIAGONAL = 'WwVvXxY'  # nothing but diagonals: judged by thickness across the stroke
STEMMED = 'MNKkHmnhu'  # an upright stem on the left, squeezed or not: judged by that stem
WIDENED = 'ftr'  # widened by half: the form grows, the strokes must not
LEVEL = 8  # Font units a glyph's top or bottom may move: overlap removal redraws curves.
SOURCES = dict(build.WEIGHTS, **(json.loads(build.SOURCES_FILE.read_text()) if build.SOURCES_FILE.exists() else {}))
SCRATCH = tempfile.TemporaryDirectory()
VARIABLE = {italic: TTFont(ROOT/f'build/Lato26-Variable/Lato26-Variable{"Italic" if italic else ""}.ttf')
            for italic in (False, True)}


def shape(path, text, features=None):
    font = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))
    buffer = hb.Buffer()
    buffer.add_str(text)
    buffer.guess_segment_properties()
    hb.shape(font, buffer, features or {})
    return [(font.glyph_to_string(info.codepoint), position.x_advance, position.x_offset)
            for info, position in zip(buffer.glyph_infos, buffer.glyph_positions)]


def ink(font, name):
    pen = BoundsPen(font.getGlyphSet())
    font.getGlyphSet()[name].draw(pen)
    return pen.bounds


def upright_lines(font, name):
    glyf = font['glyf']
    points, ends, flags = glyf[name].getCoordinates(glyf)
    slant = math.tan(math.radians(-font['post'].italicAngle))
    x, y = np.array(points, float).T
    return build.polylines(x-(y-font['OS/2'].sxHeight/2)*slant, y, ends, [f & 1 for f in flags])


def check_tails(mono, sans, expect):
    cmap = mono.getBestCmap()
    ell, tee, jay = [upright_lines(mono, cmap[ord(ch)]) for ch in 'ltJ']
    x_height = mono['OS/2'].sxHeight

    def runs(lines, height):
        return np.array(build.ink_runs(lines, height, 1))

    # Align the straight stems, then compare both edges through the rounded
    # foot and its angled terminal. Allow for integer outline rounding.
    shift = np.mean(runs(ell, 0.45*x_height)-runs(tee, 0.45*x_height))
    for height in (10.3, 40.3, 75.3, 100.3, 150.3, 200.3, 250.3, 330.3):
        a, b = runs(ell, height), runs(tee, height)
        expect(a.shape == b.shape and np.allclose(a, b+shift, atol=3),
               f'l and t feet differ at y={height}')

    stem = runs(jay, 0.8*x_height)[0]
    # The bar's top rises to the stem, as the crossbar of t does, so take it where it is longest.
    cap = max((runs(jay, mono['glyf']['J'].yMax-below)[0] for below in (8, 16, 24, 32, 48, 64)), key=np.ptp)
    expect(cap[0] < stem[0]-100 and abs(cap[1]-stem[1]) <= 2, 'J bar must extend only to the left')
    old = upright_lines(sans, 'J')
    reach = stem[0]-min(line[:, 0].min() for line in jay)
    original = runs(old, 0.8*x_height)[0, 0]-min(line[:, 0].min() for line in old)
    expect(reach > original+100, f'J hook reaches {reach:.0f} units, original {original:.0f}')


def thickness(font, ch):
    """Stroke thickness as the eye sees it: twice the distance to the nearest
    edge, along the ridge of the strokes (em). The median, so joins do not
    count; meaningful where a letter's strokes are all of one weight."""
    image = measure.raster(font, ch)
    ys, xs = np.nonzero(image)
    distance = ndimage.distance_transform_edt(image[ys.min()-2:ys.max()+3, xs.min()-2:xs.max()+3])
    ridge = (distance == ndimage.maximum_filter(distance, size=3)) & (distance > 2)
    return float(np.median(2*distance[ridge]))/measure.PX


def attachment(path, font, text):
    """How far the mark's ink is centred from the base's ink, slant removed,
    as a share of the base's ink width."""
    (base, advance, _), (mark, _, offset) = shape(path, text)[:2]
    slant = math.tan(math.radians(-font['post'].italicAngle))
    b, m = ink(font, base), ink(font, mark)
    across = (m[0]+m[2])/2+offset+advance-(b[0]+b[2])/2
    return (across-((m[1]+m[3])/2-(b[1]+b[3])/2)*slant)/(b[2]-b[0])


def check(label, failures):
    mono_path, sans_path = MONO/f'Lato26Mono-{label}.ttf', SANS/f'Lato26-{label}.ttf'
    # From Regular up the mono is fitted from a heavier weight of Lato than
    # the one it is sold as; it is judged against Lato26 at that weight.
    italic = label.endswith('Italic')
    sold = (label[:-len('Italic')] or 'Regular') if italic else label  # the weight name it is sold under
    if SOURCES[sold] != build.WEIGHTS[sold]:
        sans_path = Path(SCRATCH.name)/f'Lato26-{label}.ttf'
        instantiateVariableFont(VARIABLE[italic], {'wght': SOURCES[sold]}, inplace=False,
                                overlap=OverlapMode.KEEP_AND_DONT_SET_FLAGS).save(sans_path)
    mono, sans = TTFont(mono_path), TTFont(sans_path)
    cell = round(build.MODEL['cell']*mono['head'].unitsPerEm)
    report = {}

    def expect(condition, message):
        if not condition:
            failures.append(f'{label}: {message}')

    expect(mono['OS/2'].usWeightClass == build.WEIGHTS[sold], f'weight class {mono["OS/2"].usWeightClass}')

    # Fixed pitch.
    # Lato's plain r, and each accented r, kept beside the slab ones for ss01.
    added = [name for name in mono.getGlyphOrder() if name.endswith(build.PLAIN) and name not in sans.getGlyphOrder()]

    def lato(name):  # the Lato26 glyph a glyph of the mono is judged against
        return name[:-len(build.PLAIN)] if name in added else name

    advances = {name: mono['hmtx'][name][0] for name in mono.getGlyphOrder()}
    zero = {name for name, advance in advances.items() if not advance}
    expect(set(advances.values()) == {0, cell}, f'advances {sorted(set(advances.values()))}')
    expect(zero == {name for name in mono.getGlyphOrder() if not sans['hmtx'][lato(name)][0]}, 'zero-width glyphs differ')
    expect(mono['post'].isFixedPitch == 1 and mono['OS/2'].panose.bProportion == 9, 'not flagged fixed pitch')
    glyf = mono['glyf']
    # An italic is judged upright: it leans about half the x-height, so its
    # ascenders overhang to the right and its descenders to the left.
    slant = math.tan(math.radians(-mono['post'].italicAngle))
    pivot = VARIABLE[bool(mono['post'].italicAngle)]['OS/2'].sxHeight/2  # the build's pivot: Lato's x-height
    glyphs = mono.getGlyphSet()
    outside = []
    for name in mono.getGlyphOrder():
        if name in zero or not glyf[name].numberOfContours:
            continue
        pen = BoundsPen(glyphs)
        glyphs[name].draw(TransformPen(pen, (1, 0, -slant, 1, pivot*slant, 0)))
        if pen.bounds[0] < -1 or pen.bounds[2] > cell+1:
            outside.append(name)
    expect(not outside, f'ink outside the cell: {outside[:8]}')

    # No character lost. Glyphs go only where nothing leads to them any more:
    # Lato's stylistic alternates, ligatures, and the plain forms replaced.
    kept = set(mono.getGlyphOrder())
    expect([name for name in sans.getGlyphOrder() if name in kept]+added == mono.getGlyphOrder(), 'glyphs added or reordered')
    expect('r'+build.PLAIN in added and all(lato(name) in kept and lato(name).startswith('r') for name in added),
           f'glyphs added: {added[:8]}')
    before, after = sans.getBestCmap(), mono.getBestCmap()
    expect(before.keys() == after.keys(), 'encoded characters differ')
    moved = {chr(code): after[code] for code in before if before[code] != after[code]}
    expect(all(name.endswith(('.ss05', '.ss09')) for name in moved.values()), 'unexpected re-encoding')
    replaced = {before[ord(ch)] for ch in moved}
    expect(not kept & replaced, f'replaced plain forms still in the font: {sorted(kept & replaced)[:8]}')
    expect(after[ord('I')] == 'I.ss05' and after[ord('l')] == 'l.ss05', 'barred I and tailed l are not the defaults')
    # Lato26's revised a and e. The italic a has no ss09 form; its e has.
    for ch in 'ae':
        revised = before[ord(ch)]+'.ss09'
        expect(after[ord(ch)] == (revised if revised in sans.getGlyphOrder() else before[ord(ch)]),
               f'{ch} is {after[ord(ch)]}')
    expect([name for name, _, _ in shape(mono_path, 'e', {'sups': True})] == ['e.sups.ss09'], 'superior e is not the ss09 form')
    # Lato's double-storey g and the slab r by default; the single-storey g
    # and Lato's plain r are the mono's only stylistic set.
    expect(after[ord('g')] == 'g' and after[0x11F] == 'gbreve' and after[ord('r')] == 'r', 'g or r re-encoded')
    expect([name for name, _, _ in shape(mono_path, 'g'+chr(0x11F)+'r'+chr(0x155), {'ss01': True})]
           == ['g.salt', 'gbreve.salt', 'r'+build.PLAIN, 'racute'+build.PLAIN], 'ss01 does not give the single-storey g and plain r')
    report['re-encoded'], report['glyphs'] = len(moved), [len(kept), len(sans.getGlyphOrder())]

    # Heights unchanged.
    # The enlarged dots, and glyphs composed of nothing else, are the exception.
    dots = set(build.DOTS)
    dots |= {name for name in sans.getGlyphOrder() if sans['glyf'][name].isComposite()
             and all(c.glyphName in dots for c in sans['glyf'][name].components)}
    # ASCII punctuation and symbols are set to Roboto Mono's box (checked below).
    symbols = {before[ord(ch)] for ch in build.MODEL['symbol_boxes']}
    dots |= symbols | {name for name in sans.getGlyphOrder() if sans['glyf'][name].isComposite()
                       and sans['glyf'][name].components[0].glyphName in symbols}
    # Plain I and l, and letters composed on them, now carry the ss05 outline.
    source = VARIABLE[bool(mono['post'].italicAngle)]['glyf']
    dots |= set(build.REPLACED) | {name for name in sans.getGlyphOrder() if source[name].isComposite()
                                   and any(c.glyphName in build.REPLACED for c in source[name].components)}
    em = mono['head'].unitsPerEm
    rows = build.MODEL['descender']
    wanted_depth = np.interp(mono['OS/2'].usWeightClass, [r[0] for r in rows], [r[1] for r in rows])*em
    stretch = wanted_depth/max(-sans['glyf'][before[ord(ch)]].yMin for ch in build.DESCENDING)
    capitals = {name for code, name in before.items() if unicodedata.category(chr(code)) == 'Lu'}
    capitals |= {name for name in sans.getGlyphOrder() if name.split('.')[0] in capitals}
    rows = build.MODEL['x_height']
    share = np.interp(mono['OS/2'].usWeightClass, [r[0] for r in rows], [r[1] for r in rows])
    rise = share*sans['glyf']['H'].yMax-sans['glyf']['x'].yMax
    expect(abs(glyf['x'].yMax/glyf['H'].yMax-share) < 0.004 and glyf['H'].yMax == sans['glyf']['H'].yMax,
           f'x-height is {glyf["x"].yMax/glyf["H"].yMax:.3f} of the cap height, Roboto Mono\'s is {share:.3f}')
    expect(abs(glyf[after[ord("l")]].yMax-sans['glyf']['l'].yMax) <= LEVEL and abs(glyf['h'].yMax-sans['glyf']['h'].yMax) <= LEVEL,
           'ascenders moved')
    report['x-height'] = [sans['glyf']['x'].yMax, glyf['x'].yMax]
    # 9 is the 6 turned over: as tall as the 6, standing as high as Lato26's 9.
    turned = {}
    for nine, six in build.NINES.items():
        turned.update({name: six for name in sans.getGlyphOrder() if name == nine or (
            source[name].isComposite() and source[name].components[0].glyphName == nine
            and not hasattr(source[name].components[0], 'transform'))})
    taller = []
    for name in mono.getGlyphOrder():
        a, b = sans['glyf'][lato(name)], glyf[name]
        if not a.numberOfContours or not b.numberOfContours or name in dots:
            continue
        if name in turned:
            six = sans['glyf'][turned[name]]
            if abs(b.yMax-a.yMax) > LEVEL or abs((b.yMax-b.yMin)-(six.yMax-six.yMin)) > LEVEL:
                taller.append(name)
            continue
        # A descender may be drawn down, to Roboto Mono's depth and no further.
        deeper = a.yMin < -0.1*em and a.yMin*stretch-LEVEL <= b.yMin <= a.yMin
        # Lowercase letters, and the accents on them, may rise with the x-height.
        risen = name not in capitals and -LEVEL <= b.yMax-a.yMax <= rise+LEVEL
        risen = risen or name in ('f', 'fdotaccent', 'fpalatalhook')  # f's hook is raised to Roboto Mono's, checked below
        if (abs(a.yMin-b.yMin) > LEVEL and not deeper) or (abs(a.yMax-b.yMax) > LEVEL and not risen):
            taller.append(name)
    expect(not taller, f'heights changed: {taller[:8]}')
    depths = [-glyf[after[ord(ch)]].yMin for ch in build.DESCENDING]
    expect(abs(max(depths)-wanted_depth) <= 3, f'deepest descender is {max(depths)} units, Roboto Mono\'s is {wanted_depth:.0f}')
    expect(min(glyf[name].yMin for name in mono.getGlyphOrder() if glyf[name].numberOfContours) >= -mono['OS/2'].usWinDescent-LEVEL
           or min(sans['glyf'][lato(name)].yMin for name in mono.getGlyphOrder() if sans['glyf'][lato(name)].numberOfContours) < -sans['OS/2'].usWinDescent-LEVEL,
           'ink below the descent the font declares')
    report['descender'] = [max(-sans['glyf'][before[ord(ch)]].yMin for ch in build.DESCENDING), max(depths)]

    # Stroke weights, measured on the rendered letters. Lato26 is rendered
    # with ss09 on, so that a and e are compared with the forms the mono uses.
    a, b = measure.load(sans_path, None), measure.load(mono_path, None)
    grain = 2.5/measure.PX  # the measuring raster is 0.001 em to the pixel
    strokes = {}
    for ch in dict.fromkeys(PLAIN+BARS):
        x, y = measure.measure(a, ch, ['ss09']), measure.measure(b, ch)
        strokes[ch] = {'width': round(y['ink']/x['ink'], 3), 'vertical': round(y['vertical']/x['vertical'], 3),
                       'horizontal': round(y['horizontal']/x['horizontal'], 3)}
        if ch in PLAIN:
            expect(abs(x['vertical']-y['vertical']) <= max(0.06*x['vertical'], grain),
                   f'stem of {ch} is {strokes[ch]["vertical"]} of Lato26')
        if ch in BARS:
            expect(abs(x['horizontal']-y['horizontal']) <= max(0.06*x['horizontal'], grain),
                   f'bar of {ch} is {strokes[ch]["horizontal"]} of Lato26')
    # Squeezed letters. The references let M, W, m and w thin to 0.83-0.96
    # in Regular and as far as 0.70 in Bold; scaling alone would thin them
    # to the 'width' figure. Past Semibold a squeezed W wants strokes from a
    # master heavier than Black, which does not exist.
    weight = mono['OS/2'].usWeightClass
    floor = 0.8 if weight <= 500 else 0.65
    for ch in DIAGONAL:
        x, y = measure.measure(a, ch, ['ss09']), measure.measure(b, ch)
        kept = thickness(b, ch)/thickness(a, ch)
        strokes[ch] = {'width': round(y['ink']/x['ink'], 3), 'thickness': round(kept, 3)}
        expect(floor <= kept <= 1.08, f'strokes of {ch} are {kept:.2f} of Lato26')
        expect(y['ink'] > 0.8*x['ink'] or kept > y['ink']/x['ink']+0.1, f'{ch} was merely scaled')
    for ch in STEMMED:
        name = mono.getBestCmap()[ord(ch)]
        (stem, _), (new_stem, _) = build.stem_and_bar(sans, name), build.stem_and_bar(mono, name)
        strokes[ch] = {'width': round((ink(mono, name)[2]-ink(mono, name)[0])/(ink(sans, name)[2]-ink(sans, name)[0]), 3),
                       'stem': [round(stem, 1), round(new_stem, 1)]}
        expect(floor*stem <= new_stem <= 1.02*stem+1, f'stem of {ch} went from {stem:.0f} to {new_stem:.0f} units')
    # Widened letters, exactly: main stroke and crossbar each as in Lato26,
    # and so in the same proportion to one another.
    for name in WIDENED:
        (stem, bar), (new_stem, new_bar) = build.stem_and_bar(sans, name), build.stem_and_bar(mono, name)
        strokes[name] = {'width': round(ink(mono, name)[2]-ink(mono, name)[0])/round(ink(sans, name)[2]-ink(sans, name)[0]),
                         'stem': [round(stem, 1), round(new_stem, 1)]}
        expect(abs(new_stem-stem) <= max(2, 0.02*stem), f'main stroke of {name} went from {stem:.0f} to {new_stem:.0f} units')
        if bar and name != 'r':  # r has an arm, not a crossbar
            strokes[name]['bar'] = [round(bar, 1), round(new_bar, 1)]
            expect(abs(new_bar-bar) <= max(2.5, 0.03*bar), f'crossbar of {name} went from {bar:.0f} to {new_bar:.0f} units')
            # in proportion too, as nearly as whole font units allow at light weights
            expect(abs(new_stem/new_bar-stem/bar) <= max(0.04, 2/bar+1/stem)*stem/bar, f'stroke to crossbar of {name} went from {stem/bar:.2f} to {new_stem/new_bar:.2f}')
    # H, M, N, U, the plain r, n, h and u at Roboto Mono's widths, slant removed.
    for ch, rows in build.MODEL['matched_widths'].items():
        pen = BoundsPen(glyphs)
        glyphs[ch+build.PLAIN if ch == 'r' else after[ord(ch)]].draw(TransformPen(pen, (1, 0, -slant, 1, pivot*slant, 0)))
        wanted = np.interp(weight, [r[0] for r in rows], [r[1] for r in rows])*mono['head'].unitsPerEm
        strokes.setdefault(ch, {})['ink'] = [round(float(wanted)), round(pen.bounds[2]-pen.bounds[0])]
        expect(abs(pen.bounds[2]-pen.bounds[0]-wanted) <= 2.5, f'{ch} is {pen.bounds[2]-pen.bounds[0]:.0f} units wide, Roboto Mono\'s is {wanted:.0f}')
    # ASCII punctuation and symbols: as high in the cell as Roboto Mono's.
    astray = []
    for ch, rows in build.MODEL['symbol_boxes'].items():
        bounds = glyf[after[ord(ch)]]
        bottom, top = (np.interp(weight, [r[0] for r in rows], [r[i] for r in rows])*em for i in (3, 4))
        if abs((bounds.yMin+bounds.yMax)/2-(bottom+top)/2) > 3:
            astray.append(ch)
    expect(not astray, f'symbols not as high as Roboto Mono\'s: {" ".join(astray)}')
    # Every printable ASCII character balances, left to right, where Roboto
    # Mono's does, slant removed, unless that would push it out of the cell.
    astray, balance = [], {}
    # Roboto Mono's g has one storey and its r no bars: the forms in ss01 answer for those.
    forms = {'r': 'r'+build.PLAIN} if slant else {'r': 'r'+build.PLAIN, 'g': 'g.salt'}
    # C, n, h and u begin where Roboto Mono's do, slant removed, and are not balanced.
    for ch, rows in ((ch, build.MODEL['left_edges'][ch]) for ch in build.FLUSH):
        pen = BoundsPen(glyphs)
        glyphs[after[ord(ch)]].draw(TransformPen(pen, (1, 0, -slant, 1, pivot*slant, 0)))
        wanted = np.interp(weight, [r[0] for r in rows], [r[1] for r in rows])*em
        strokes.setdefault(ch, {})['left'] = [round(float(wanted)), round(pen.bounds[0])]
        expect(abs(pen.bounds[0]-wanted) <= 2.5 or pen.bounds[2] > cell-4, f'{ch} begins at {pen.bounds[0]:.0f} units, Roboto Mono\'s at {wanted:.0f}')
    for ch, rows in build.MODEL['centre_of_mass'].items():
        if ch in build.FLUSH:
            continue
        name = forms.get(ch, after[ord(ch)])
        lines = upright_lines(mono, name)
        wanted = np.interp(weight, [r[0] for r in rows], [r[1] for r in rows])*em
        balance[ch] = round(float(build.centre_of_mass(lines)-wanted), 1)
        held = min(line[:, 0].min() for line in lines) < 4 or max(line[:, 0].max() for line in lines) > cell-4
        if abs(balance[ch]) > 5 and not held:
            astray.append(ch)
    expect(not astray, f'not balanced where Roboto Mono\'s are: {" ".join(astray)}')
    report['off balance, held by the cell'] = {ch: v for ch, v in balance.items() if abs(v) > 5}
    # s: spine and arcs in the proportion they have in Lato26.
    def spine(font, name):
        table = font['glyf']
        coordinates, ends, flags = table[name].getCoordinates(table)
        points = np.array(coordinates, float).reshape(-1, 2)
        lean = math.tan(math.radians(-font['post'].italicAngle))
        strokes = build.spine_and_arcs(build.polylines(points[:, 0]-points[:, 1]*lean, points[:, 1], list(ends), [f & 1 for f in flags]))[0]
        return strokes[1]/(strokes[0]+strokes[2])
    strokes['s'] = {'spine to arcs': [round(spine(sans, 's'), 3), round(spine(mono, 's'), 3)]}
    expect(abs(spine(mono, 's')/spine(sans, 's')-1) < 0.03, f's spine to arcs went from {spine(sans, "s"):.3f} to {spine(mono, "s"):.3f}')
    # a: the stroke under its bowl thickened part of the way to g's.
    names = [after[ord('a')], 'g.salt']
    was, like = (build.bowl_floor(sans['glyf'][name], slant, em)[0] for name in names)
    now = build.bowl_floor(glyf[names[0]], slant, em)[0]
    strokes['a bowl floor'] = [round(was), round(now), round(like)]
    expect(abs(now-(was+build.BOWL*max(like-was, 0))) <= 5, f'floor of the a bowl is {now:.0f} units; Lato26 has {was:.0f} and g {like:.0f}')
    # f: its hook reaches Roboto Mono's height, on Lato's stem.
    rows = build.MODEL['f_height']
    f_top = np.interp(weight, [r[0] for r in rows], [r[1] for r in rows])*em
    expect(abs(glyf['f'].yMax-f_top) <= 3, f'f reaches {glyf["f"].yMax}, Roboto Mono\'s reaches {f_top:.0f}')
    # The bars added to i, j, l and r: as heavy as Lato26's own lowercase
    # crossbars, on stems that have not changed.
    crossbar = np.mean([build.stem_and_bar(sans, name)[1] for name in 'ft'])
    for ch in 'ijlr':
        (stem, _), (new_stem, bar) = build.stem_and_bar(sans, mono.getBestCmap()[ord(ch)].split('.')[0]), \
            build.stem_and_bar(mono, mono.getBestCmap()[ord(ch)])
        strokes[ch] = {'stem': [round(stem, 1), round(new_stem, 1)], 'bar': [round(float(crossbar), 1), round(bar, 1)]}
        expect(abs(new_stem-stem) <= 3, f'stem of {ch} went from {stem:.0f} to {new_stem:.0f} units')
        expect(abs(bar-crossbar) <= max(2, 0.03*crossbar), f'bar of {ch} is {bar:.0f} units, crossbars are {crossbar:.0f}')
    check_tails(mono, sans, expect)
    # r: Lato's, with bars either side of its stem.
    slab, bare = ink(mono, 'r'), ink(mono, 'r'+build.PLAIN)
    expect(slab[2]-slab[0] > bare[2]-bare[0]+0.08*em and abs((slab[3]-slab[1])-(bare[3]-bare[1])) <= LEVEL,
           f'r is {slab[2]-slab[0]:.0f} units wide, the plain r {bare[2]-bare[0]:.0f}')
    # g: two counters, and a loop that reaches its share of the depth of the other descenders.
    if not slant:
        contours = sorted(build.read(glyf['g']), key=lambda contour: np.ptp(contour[0][:, 0])*np.ptp(contour[0][:, 1]))
        (loop, bowl) = sorted((contour[0][:, 1] for contour in contours[:2]), key=np.min)
        strokes['g counters'] = [round(float(np.ptp(loop))), round(float(np.ptp(bowl)))]
        reach = build.DEPTH*stretch*-sans['glyf']['g'].yMin
        strokes['g depth'] = [round(float(reach)), -glyf['g'].yMin]
        expect(len(contours) == 3 and abs(-glyf['g'].yMin-reach) <= LEVEL, f'g reaches {-glyf["g"].yMin} units down, not {reach:.0f}')
        # Hinted, the stroke under the bowl and the stroke over the loop keep a row of pixels between them.
        joined = [ppem for ppem in range(*build.HINTED)
                  if [dark for dark, _ in build.storey_rows(mono_path, ppem)] != [True, False]*3+[True]]
        strokes['g storeys joined at'] = joined
        expect(not joined, f'the storeys of g run together at {joined} px')
    # 9: the 6 turned over. Half a turn about the middle of the two takes
    # the outline of one onto the other; the furthest they stand apart, in units.
    def traced(ch):
        points, ends, flags = glyf[after[ord(ch)]].getCoordinates(glyf)
        x, y = np.array(points, float).T
        lines = build.polylines(x, y, ends, [f & 1 for f in flags])
        return np.vstack([np.column_stack([np.interp(np.linspace(0, 1, 9), [0, 1], [p, q]) for p, q in zip(start, end)])
                          for line in lines for start, end in zip(line[:-1], line[1:])])
    six, nine = traced('6'), traced('9')
    turned = (six.min(axis=0)+six.max(axis=0)+nine.min(axis=0)+nine.max(axis=0))/2-six
    apart = float(max(cKDTree(nine).query(turned)[0].max(), cKDTree(turned).query(nine)[0].max()))
    strokes['9 from the 6 turned over'] = round(apart, 1)
    expect(apart <= 0.006*em, f'9 stands {apart:.0f} units from the 6 turned over')
    report['strokes'] = strokes

    # Weight: the ink of an average letter or figure, against Roboto Mono's
    # at the weight this font is sold as, for the weights that are calibrated.
    if sold in build.CALIBRATED and not italic:
        rows = build.MODEL['ink']
        wanted = np.interp(build.WEIGHTS[sold], [r[0] for r in rows], [r[1] for r in rows])
        carried = measure.mean_ink(b)
        report['ink'] = [round(float(wanted), 4), round(carried, 4)]
        expect(abs(carried/wanted-1) < 0.015, f'carries {carried/wanted:.3f} of Roboto Mono\'s ink')

    # Layout.
    gsub = {r.FeatureTag for r in mono['GSUB'].table.FeatureList.FeatureRecord}
    wanted = {r.FeatureTag for r in sans['GSUB'].table.FeatureList.FeatureRecord}-build.DROPPED_FEATURES
    expect(gsub == {t for t in wanted if not build.STYLISTIC.fullmatch(t)} | {'ss01'}, f'GSUB features are {sorted(gsub)}')
    expect({r.FeatureTag for r in mono['GPOS'].table.FeatureList.FeatureRecord} == {'mark', 'mkmk'}, 'GPOS features')
    text = 'AVATAR To fi fl ffi office Illi1'
    shaped = shape(mono_path, text)
    expect(len(shaped) == len(text), 'ligatures formed')
    expect(all(advance == cell and not offset for _, advance, offset in shaped), 'text is not on the grid')
    marks = {}
    # Pairs with no precomposed character, so that the mark is really positioned.
    for base, mark in (('x', 0x301), ('q', 0x308), ('G', 0x300), ('n', 0x304), ('k', 0x302), ('I', 0x329), ('l', 0x308)):
        text = base+chr(mark)
        x, y = attachment(sans_path, sans, text), attachment(mono_path, mono, text)
        marks[f'{base}+U+{mark:04X}'] = [round(x, 3), round(y, 3)]
        if base in 'Il':  # redrawn: the mark belongs over the stem, near the middle of the new form
            expect(abs(y) < 0.15, f'mark on {base} sits {y:.2f} of its width off centre')
        else:
            expect(abs(x-y) < 0.08, f'mark on {base} moved from {x:.2f} to {y:.2f}')
    report['marks'] = marks
    expect(mono['name'].getDebugName(1) == build.FAMILY, 'family name')
    # Line metrics: Roboto Mono's, in all three places a font states them.
    line = {key: round(value*em) for key, value in build.MODEL['line'].items()}
    stated = {'hhea': (mono['hhea'].ascent, -mono['hhea'].descent, mono['hhea'].lineGap),
              'typo': (mono['OS/2'].sTypoAscender, -mono['OS/2'].sTypoDescender, mono['OS/2'].sTypoLineGap),
              'win': (mono['OS/2'].usWinAscent, mono['OS/2'].usWinDescent, 0)}
    report['line'] = stated['hhea']
    expect(all(values == (line['ascent'], line['descent'], line['gap']) for values in stated.values()), f'line metrics are {stated}')
    return report


def main():
    build.MODEL = json.loads((ROOT/'sources/data/mono-references.json').read_text())['model']
    failures, reports = [], {}
    for path in sorted(MONO.glob('Lato26Mono-*.ttf')):
        label = path.stem.split('-', 1)[1]
        reports[label] = check(label, failures)
        strokes = reports[label]['strokes']
        print(f'{label:<15} '
              + '  '.join(f'{ch} {strokes[ch]["stem"][0]:.0f}>{strokes[ch]["stem"][1]:.0f}' for ch in 'nHM')
              + '  ' + '  '.join(f'{ch} {strokes[ch]["thickness"]:.2f}' for ch in 'WwV')
              + '  ' + '  '.join(f'{ch} stem {strokes[ch]["stem"][0]:.0f}>{strokes[ch]["stem"][1]:.0f} bar '
                                 f'{strokes[ch]["bar"][0]:.0f}>{strokes[ch]["bar"][1]:.0f}' for ch in 'ft'), flush=True)
    output = ROOT/'build/proofs/lato-mono-validation.json'
    output.write_text(json.dumps({'status': 'failed' if failures else 'passed', 'failures': failures,
                                  'fonts': reports}, indent=1)+'\n')
    for failure in failures:
        print('FAIL', failure)
    print('failed' if failures else 'passed', len(reports), 'fonts;', output)
    sys.exit(1 if failures else 0)


if __name__ == '__main__':
    main()
