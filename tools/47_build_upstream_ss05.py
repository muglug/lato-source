#!/usr/bin/env python3
"""Build upstream Lato 3 with Lato26 lowercase forms and spacing in ss09.

Pinned Git objects are the reproducible inputs. Default glyphs, features and
kerning come from upstream; only alternate glyphs and pairs involving them are
customized. Upstream's ss05 keeps its own glyphs and gains spacing after its
tailed l. No Lato 2.015 rebase or connected-ligature replacement is applied.
"""
import argparse
import copy
import importlib
import io
import json
import re
import subprocess
import zipfile
from pathlib import Path
from types import SimpleNamespace

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import OverlapMode, instantiateVariableFont
from glyphsLib import GSFont, to_designspace
from glyphsLib import classes as gs
from fontmake.font_project import FontProject

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = '83bd714f5'  # latofonts/lato-source master, fetched November 2026
DONOR = 'fe9eda744'  # last reviewed Lato26 3.100 shapes and spacing
CARLITO = '70ca4aaee'  # original Carlito Light, before lowercase revisions
CACHE = ROOT / '.cache/ss05'
ALTERNATE_SET = 'ss09'  # The first free set: upstream's italic uses ss08.
SUFFIX = '.'+ALTERNATE_SET
LO_SPACING = 25  # A 0.0125 em increase, at every weight.
# More room between our tailed l and our a in the upright, by master design
# location: 0.015 em from Hairline to Regular, half that at Bold, none at Black,
# where the existing spacing already reads well. Every ss09 l form against every
# ss09 a form.
LA_SPACING = {0: 30, 540: 30, 780: 15, 1000: 0}
CAPITAL_SPACING = {'J': 60, 'I'+SUFFIX: 40}  # After our l.
UPSTREAM_TAIL_SPACING = {'J': 60, 'I.ss05': 40}  # After upstream's longer-tailed l.ss05.
HINT_OPTIONS = ('--no-info', '--ttfa-table', '--stem-width-mode=qsq', '--fallback-script=latn')
# The barred I in our set trims upstream's I.ss05 bars, keeping its stem.
# Regular's bounding box becomes 2.5 times as tall as it is wide, about IBM
# Plex Sans Regular's 698/280. Other weights follow Plex's bar overhang curve
# past the stem, in units of cap height, at wght 100, 400 and 700 (107, 98 and
# 90 of 698), scaled by the same factor as Regular; Black continues Plex's
# 500-700 trend. Keyed by master design location. Advances shrink by the
# trimmed length, keeping upstream's sidebearings.
I_ASPECT_REGULAR = 2.5
PLEX_I_OVERHANG = {0: 107/698, 540: 98/698, 780: 90/698, 1000: 85.4/698}
# Upstream's upright b is up to 1 unit narrower than p (Hairline 0, Black 1),
# and p's accented forms were built at b's width. With glyph origins snapped to
# whole pixels, as in TextEdit and iOS, that unit decides where the next letter
# lands: at 40 ppem b is 22.98 px wide and drops a pixel, so "blog" spaces
# differently from "plog". These glyphs take p's advance at every master;
# outlines and kerning are unchanged.
B_TAKES_P_ADVANCE = ('b', 'btopbar', 'bdotaccent', 'bdotbelow', 'blinebelow', 'bmiddletilde',
                     'bpalatalhook', 'f_b', 'f_f_b', 'pacute', 'pdotaccent', 'pstroke',
                     'pmiddletilde', 'ertick-cy')
# iOS draws a label's glyphs on whole pixels from 36 px per em up, each origin
# moved down from where the advances put it. At 15 pt on a 3x screen (45 px per
# em, 44.44 units to the pixel) upstream's Black b and p are 25.88 px wide, so
# the letter after a line-initial b or p sits 0.88 px to the left and "bl"
# closes up beside "lo". The same holds for d and q (25.85 px), c (21.89) and
# z (20.97). Each takes the first advance that clears the next pixel, so the
# second letter of a line keeps its place.
# h, n and u (25.65 px) take it too, a larger step of 16 units: with b, d, p
# and q they then share one advance of 26.01 px, and a run of them steps 26,
# 26, 26, as it does in Lato 1, instead of 25, 26, 26.
# Only the Black master changes, so the gain fades to nothing at Bold;
# outlines, left side bearings and kerning are unchanged.
BLACK_ADVANCES = {'p': 1156, 'd': 1156, 'q': 1156, 'c': 978, 'z': 934, 'h': 1156, 'n': 1156, 'u': 1156}
# The accented forms that share a letter's advance gain what it gains. Forms
# with an advance of their own (dcaron, dcroat, cstroke, napostrophe, the
# hooked forms), ligatures, digraphs, other letters of the same width (eng) and
# the Greek and Cyrillic lookalikes stay as they are.
BLACK_FOLLOWERS = {
    'p': B_TAKES_P_ADVANCE,
    'd': ('dcedilla', 'dmiddletilde', 'ddotaccent', 'ddotbelow', 'dlinebelow', 'dcircumflexbelow'),
    'q': (),
    'c': ('ccedilla', 'cacute', 'ccircumflex', 'ccaron', 'cdotaccent'),
    'z': ('zacute', 'zcaron', 'zdotaccent', 'zcircumflex', 'zdotbelow', 'zlinebelow'),
    'h': ('hbar', 'hcircumflex', 'hcaron', 'hdotaccent', 'hdotbelow', 'hdieresis', 'hcedilla',
          'hbrevebelow', 'hlinebelow'),
    'n': ('nacute', 'ncaron', 'ntilde', 'ncommaaccent', 'ngrave', 'ndotaccent', 'ndotbelow',
          'nlinebelow', 'ncircumflexbelow'),
    'u': ('uogonek', 'utilde', 'ugrave', 'uacute', 'ucircumflex', 'udieresis', 'umacron', 'ubreve',
          'uring', 'uhungarumlaut', 'udotbelow', 'uhookabove', 'ucaron', 'udieresismacron',
          'udieresisacute', 'udieresiscaron', 'udieresisgrave', 'udieresisbelow', 'utildebelow',
          'ucircumflexbelow', 'utildeacute', 'umacrondieresis', 'uinvertedbreve', 'udblgrave'),
}
GLYPHS_HINT_OPTIONS =' '.join(option for option in HINT_OPTIONS if option != '--ttfa-table')
export = importlib.import_module('11_export_editable_glyphs')
build = importlib.import_module('07_build_revised_lato')


def git_bytes(revision, path):
    return subprocess.check_output(['git', 'show', f'{revision}:{path}'], cwd=ROOT)


def upstream_reference(style):
    label = 'Italic' if style == 'Ita' else 'Regular'
    return TTFont(io.BytesIO(git_bytes(UPSTREAM, f'build/Lato3{style}2M/ds-ufo/masters/Lato-{label}.ttf')))


def preserve_vertical_metrics(font, style):
    reference = upstream_reference(style)
    for tag, fields in [('hhea', ('ascent','descent','lineGap')),
                        ('OS/2', ('sTypoAscender','sTypoDescender','sTypoLineGap','usWinAscent','usWinDescent'))]:
        for field in fields:
            setattr(font[tag], field, getattr(reference[tag], field))
    font['OS/2'].fsSelection = (font['OS/2'].fsSelection & ~128) | (reference['OS/2'].fsSelection & 128)


def load_donor(style):
    suffix = 'Italic' if style == 'Ita' else 'Upright'
    path = CACHE / f'donor-{style}.glyphs'
    path.write_bytes(git_bytes(DONOR, f'sources/Lato26-{suffix}.glyphs'))
    return GSFont(path)


def upstream_source(style, donor):
    """Convert upstream VFJ without any of the historical revision hooks."""
    data = json.loads(git_bytes(UPSTREAM, f'sources/Lato3{style}2M.vfj'))['font']
    font = copy.deepcopy(donor)
    font.glyphs = []
    font.classes = []
    font.features = []
    font.featurePrefixes = []
    font.kerning = {}
    font.userData = {}
    font.note = f'Upstream {UPSTREAM}; custom lowercase forms are available only through {ALTERNATE_SET}.'
    # Use upstream vertical metrics, including in the editable sources.
    ma, mb = [m['fontMaster'] for m in data['masters']]
    reference = upstream_reference(style)
    hhea, os2 = reference['hhea'], reference['OS/2']
    metrics = {'hheaAscender':hhea.ascent, 'hheaDescender':hhea.descent,
               'hheaLineGap':hhea.lineGap, 'typoAscender':os2.sTypoAscender,
               'typoDescender':os2.sTypoDescender, 'typoLineGap':os2.sTypoLineGap,
               'winAscent':os2.usWinAscent, 'winDescent':os2.usWinDescent}
    for key, value in metrics.items():
        font.customParameters[key] = value
    font.customParameters['Use Typo Metrics'] = bool(os2.fsSelection & 128)
    font.customParameters['Use Extension Kerning'] = True
    originals = {g['name']: g for g in data['glyphs']}
    source = SimpleNamespace(glyphs=originals, style=style)
    def width(name, design):
        a, b, t = build.layer_pair(originals[name], design)
        return a['advanceWidth']*(1-t)+b['advanceWidth']*t
    source.width = width
    suffix = 'Italic' if style == 'Ita' else ''
    masters = [TTFont(io.BytesIO(git_bytes(UPSTREAM,
        f'build/Lato3{style}2M/ds-ufo/masters/Lato.~VF/master_ttf_interpolatable/Lato-{w}{suffix}.ttf')))
        for w in ('Hairline', 'Black')]
    fallback = []
    for original in data['glyphs']:
        name = original['name']
        glyph = gs.GSGlyph(name)
        glyph.unicodes = ([original['unicode'].upper()] if 'unicode' in original
                          else [f'{u:04X}' for u in original.get('unicodes', [])])
        font.glyphs.append(glyph)
        layers = [export.normalize_layer(build.revision.master(original, black)) for black in (False, True)]
        incompatible = export.topology(layers[0]) != export.topology(layers[1])
        if incompatible:
            fallback.append(name)
        for master in font.masters:
            layer = gs.GSLayer()
            layer.layerId = layer.associatedMasterId = master.id
            glyph.layers.append(layer)
            if incompatible:
                export.fallback_layer(layer, name, master.axes[0], source, masters)
                from glyphsLib.types import Point
                t = master.axes[0]/1000
                aa = {a['name']: a for a in layers[0].get('anchors', [])}
                bb = {a['name']: a for a in layers[1].get('anchors', [])}
                for key, value in aa.items():
                    point = export.pts(value.get('point', '0 0'))*(1-t)+export.pts(bb.get(key, value).get('point', '0 0'))*t
                    layer.anchors.append(gs.GSAnchor(key, Point(*map(float, point[0]))))
            else:
                export.fill_layer(layer, export.blended_layer(original, master.axes[0]))
    prefix = data['openTypeFeatures'][0]['feature']
    for cls in data['classes']:
        if not re.search(r'@'+re.escape(cls['name'])+r'\s*=', prefix):
            font.classes.append(gs.GSClass(cls['name'], ' '.join(cls['names'])))
    font.featurePrefixes.append(gs.GSFeaturePrefix('FontLab layout', prefix))
    for feature in data['openTypeFeatures'][1:]:
        tag = feature['name']
        match = re.fullmatch(r'\s*feature\s+'+tag+r'\s*\{(.*)\}\s*'+tag+r';\s*', feature['feature'], re.S)
        assert match, tag
        font.features.append(gs.GSFeature(tag, match[1].strip()))
    for cls in ma['kerning']['kerningClasses']:
        for name in cls['names']:
            if cls.get('1st'):
                font.glyphs[name].rightKerningGroup = cls['name']
            if cls.get('2nd'):
                font.glyphs[name].leftKerningGroup = cls['name']
    pa, pb = ma['kerning']['pairs'], mb['kerning']['pairs']
    for master in font.masters:
        t = master.axes[0]/1000
        for left in sorted(set(pa)|set(pb)):
            for right in sorted(set(pa.get(left, {}))|set(pb.get(left, {}))):
                value = round(float(pa.get(left, {}).get(right, 0))*(1-t)+float(pb.get(left, {}).get(right, 0))*t)
                font.setKerningForPair(master.id,
                    '@MMK_L_'+left[1:] if left.startswith('@') else left,
                    '@MMK_R_'+right[1:] if right.startswith('@') else right, value)
    font.userData['Lato26.compatibleOutlineFallbacks'] = fallback
    configure_hinting(font)
    return font


def configure_hinting(font):
    for instance in font.instances:
        instance.customParameters['Autohint'] = True
        instance.customParameters['TTFAutohint options'] = GLYPHS_HINT_OPTIONS


def effective(font, master_id, left, right):
    pairs = font.kerning[master_id]
    if not hasattr(font, "_glyphs_by_name"):
        font._glyphs_by_name = {g.name: g for g in font.glyphs}
    gl, gr = font._glyphs_by_name[left], font._glyphs_by_name[right]
    # Glyphs stores glyph-specific keys as IDs (names in this generated font).
    lk = '@MMK_L_'+gl.rightKerningGroup if gl.rightKerningGroup else left
    rk = '@MMK_R_'+gr.leftKerningGroup if gr.leftKerningGroup else right
    for a, b in ((left, right), (left, rk), (lk, right), (lk, rk)):
        if a in pairs and b in pairs[a]:
            return pairs[a][b]
    return 0


def stem_edges(stem, y):
    """x of the stem's left and right edges at height y, for upright or slanted stems."""
    nodes = sorted((n.position for n in stem.nodes), key=lambda p: p.y)
    bottom, top = sorted(nodes[:2], key=lambda p: p.x), sorted(nodes[2:], key=lambda p: p.x)
    return [b.x+(t.x-b.x)*(y-b.y)/(t.y-b.y) for b, t in zip(bottom, top)]


def trim_i_bars(layer, ratio):
    """Shorten both bars of a barred I so each extends ratio*cap height past the stem.

    Returns the left trim and the total advance reduction."""
    spans = [max(n.position.y for n in p.nodes)-min(n.position.y for n in p.nodes) for p in layer.paths]
    assert len(layer.paths) == 3 and all(len(p.nodes) == 4 for p in layer.paths), layer
    stem = layer.paths[spans.index(max(spans))]
    cap = max(n.position.y for p in layer.paths for n in p.nodes)
    target = ratio*cap
    xs = [n.position.x for p in layer.paths for n in p.nodes]
    bounds = min(xs), max(xs)
    for bar in layer.paths:
        if bar is stem:
            continue
        ys = [n.position.y for n in bar.nodes]
        outer = max(ys) if min(ys) > cap/2 else min(ys)
        left, right = stem_edges(stem, outer)
        ends = sorted(bar.nodes, key=lambda n: n.position.x)
        outer_x = lambda pair: next(n.position.x for n in pair if n.position.y == outer)
        shift_left = left-outer_x(ends[:2])-target
        shift_right = outer_x(ends[2:])-right-target
        assert shift_left >= 0 and shift_right >= 0, (layer, shift_left, shift_right)
        for node, shift in [(n, shift_left) for n in ends[:2]]+[(n, -shift_right) for n in ends[2:]]:
            node.position = type(node.position)(round(node.position.x+shift), node.position.y)
    # Keep upstream's sidebearings: the advance loses what the bars lose.
    xs = [n.position.x for p in layer.paths for n in p.nodes]
    left_trim, right_trim = min(xs)-bounds[0], bounds[1]-max(xs)
    shift_layer(layer, -left_trim)
    layer.width = float(round(layer.width-left_trim-right_trim, 2))
    return left_trim, left_trim+right_trim


def shift_layer(layer, dx, after=None, far=None):
    """Move outlines, anchors and components; those at or past x=after move by far instead."""
    def moved(x):
        return x+(far if after is not None and x >= after-1 else dx)
    for path in layer.paths:
        for node in path.nodes:
            node.position = type(node.position)(float(moved(node.position.x)), node.position.y)
    for anchor in layer.anchors:
        anchor.position = type(anchor.position)(float(round(moved(anchor.position.x), 2)), anchor.position.y)
    for component in layer.components:
        if component.name != 'I'+SUFFIX:
            x, y = component.position
            component.position = type(component.position)(float(round(moved(x), 2)), y)


def i_overhang_ratios(font):
    """Bar overhang per master, in units of cap height, giving Regular its aspect ratio."""
    regular = next(m for m in font.masters if m.axes[0] == 540)
    layer = font.glyphs['I.ss05'].layers[regular.id]
    spans = [max(n.position.y for n in p.nodes)-min(n.position.y for n in p.nodes) for p in layer.paths]
    stem = layer.paths[spans.index(max(spans))]
    cap = max(n.position.y for p in layer.paths for n in p.nodes)
    left, right = stem_edges(stem, cap)
    overhang = (cap/I_ASPECT_REGULAR-(right-left))/2/cap
    scale = overhang/PLEX_I_OVERHANG[540]
    return {design: ratio*scale for design, ratio in PLEX_I_OVERHANG.items()}


def add_barred_i(font):
    """Our barred I and its composites, from upstream's ss05 forms with shorter bars."""
    upstream = dict(re.findall(r'sub\s+(\S+)\s+by\s+(\S+);', font.features['ss05'].code))
    def uses_barred_i(name):
        return name == 'I.ss05' or any(c.name == 'I.ss05' for l in font.glyphs[name].layers for c in l.components)
    mapping = {name: name+SUFFIX for name, alt in upstream.items() if uses_barred_i(alt)}
    renamed = {upstream[name]: alt for name, alt in mapping.items()}
    ratios = i_overhang_ratios(font)
    trims = {}
    for name in sorted(mapping, key=lambda name: name != 'I'):
        glyph = copy.deepcopy(font.glyphs[upstream[name]], {id(font): None})
        glyph.name = mapping[name]
        glyph.unicodes = []
        for master, layer in zip(font.masters, glyph.layers):
            assert layer.layerId == master.id
            for component in layer.components:
                component.name = renamed.get(component.name, component.name)
            if name == 'I':
                trims[master.id] = trim_i_bars(layer, ratios[master.axes[0]])
            else:
                # Accents follow the I; what follows it, such as the J of IJ,
                # closes up by the whole advance reduction.
                left, total = trims[master.id]
                shift_layer(layer, -left, after=font.glyphs['I.ss05'].layers[master.id].width, far=-total)
                layer.width = float(round(layer.width-total, 2))
        font.glyphs.append(glyph)
    # Pairs kerned against the ss05 glyphs themselves, not their groups.
    for master in font.masters:
        pairs = font.kerning.get(master.id, {})
        for left, rights in list(pairs.items()):
            for right, value in list(rights.items()):
                if left in renamed or right in renamed:
                    font.setKerningForPair(master.id, renamed.get(left, left), renamed.get(right, right), value)
    return mapping, ratios


def lift_e_crossbar(layer, loss):
    # In the donor's cubic contour, nodes 44–45 are the lower edge of
    # the overlapping bar. Its rounded end rejoins the outside at node 51.
    nodes = layer.paths[0].nodes
    bottom = nodes[44].position.y
    shoulder = nodes[51].position.y
    assert bottom == nodes[45].position.y and bottom < shoulder
    for node in nodes[44:51]:
        x, y = node.position
        node.position = x, round(y + loss * (shoulder - y) / (shoulder - bottom), 3)


def add_alternates(font, donor, style):
    manifest = json.loads(git_bytes(DONOR, 'sources/data/lowercase-revision.json'))
    names = [n for n in manifest['styles'][style]['glyphs'] if not n.endswith('.ss05')]
    mapping = {name: name+SUFFIX for name in names}
    for name, alternate in mapping.items():
        glyph = copy.deepcopy(donor.glyphs[name], {id(donor): None})
        glyph.name = alternate
        glyph.unicodes = []
        glyph.leftKerningGroup = font.glyphs[name].leftKerningGroup
        glyph.rightKerningGroup = font.glyphs[name].rightKerningGroup
        for layer in glyph.layers:
            for component in layer.components:
                component.name = mapping.get(component.name, component.name)
        font.glyphs.append(glyph)
    if style == 'Upr':
        for master in font.masters:
            # 13 of 201 units at Black (6.5%), with a partial lift at Bold.
            loss = {780: 8, 1000: 13}.get(master.axes[0], 0)
            if loss:
                lift_e_crossbar(font.glyphs['e.ss09'].layers[master.id], loss)
    # The new set stands alone: it carries upstream's other ss05 alternates,
    # and replaces upstream's tailed l forms when both sets are enabled.
    upstream = dict(re.findall(r'sub\s+(\S+)\s+by\s+(\S+);', font.features['ss05'].code))
    capitals, overhang = add_barred_i(font)
    replaced = {**mapping, **capitals}
    rules = [f'sub {name} by {alt};' for name, alt in replaced.items()]
    rules += [f'sub {alt} by {replaced[name]};' for name, alt in upstream.items() if name in replaced]
    rules += [f'sub {name} by {alt};' for name, alt in upstream.items() if name not in replaced]
    index = next(i for i, feature in enumerate(font.features) if feature.name == 'ss05')+1
    font.features.insert(index, gs.GSFeature(ALTERNATE_SET, '\n'.join(rules)))
    # Preserve explicit and class-based Lato26 spacing, but only on alternate
    # pairs. Keeping the original groups supplies upstream's unmodified pairs.
    all_names = [g.name for g in donor.glyphs if not g.name.endswith('.ss05')]
    changed = 0
    for master in font.masters:
        for left in all_names:
            rights = all_names if left in mapping else names
            for right in rights:
                a, b = mapping.get(left, left), mapping.get(right, right)
                value = effective(donor, master.id, left, right)
                if value != effective(font, master.id, a, b):
                    font.setKerningForPair(master.id, a, b, value)
                    changed += 1
    for master in font.masters:
        font.setKerningForPair(master.id, 'l'+SUFFIX, 'o',
            effective(donor, master.id, 'l', 'o') + LO_SPACING)
    la_pairs = add_la_spacing(font, mapping) if style == 'Upr' else {}
    policy = json.loads(git_bytes(DONOR, 'sources/data/lowercase-spacing.json'))['punctuation_allowance']
    tails = [name for name in policy['lefts'][style] if name.endswith('.ss05') and font.glyphs[name]]
    font.userData['Lato26.'+ALTERNATE_SET] = {'upstream': UPSTREAM, 'donor': DONOR,
                                  'alternates': mapping, 'barredCapitalAlternates': capitals,
                                  'barOverhang': {str(k): v for k, v in overhang.items()},
                                  'loSpacingAddition': LO_SPACING,
                                  'upstreamTailGlyphs': tails}
    if la_pairs:
        font.userData['Lato26.'+ALTERNATE_SET].update(
            laSpacingAddition={str(k): v for k, v in LA_SPACING.items()}, laSpacingPairs=la_pairs)
    return mapping, changed


def add_la_spacing(font, mapping):
    """Add LA_SPACING to every ss09 l form followed by every ss09 a form; return the glyph lists."""
    alternates = set(mapping.values())
    group = lambda side, name: getattr(font.glyphs[name], side)
    lefts = sorted(n for n in alternates if group('rightKerningGroup', n) == group('rightKerningGroup', 'l'+SUFFIX))
    rights = sorted(n for n in alternates if group('leftKerningGroup', n) == group('leftKerningGroup', 'a'+SUFFIX))
    for master in font.masters:
        extra = LA_SPACING[master.axes[0]]
        if extra:
            for left in lefts:
                for right in rights:
                    font.setKerningForPair(master.id, left, right, effective(font, master.id, left, right)+extra)
    return {'lefts': lefts, 'rights': rights}


def designspace(font):
    ds = to_designspace(font)
    axis = ds.axes[0]
    axis.minimum, axis.default, axis.maximum = 100, 400, 900
    axis.map = [(100+i*100, design) for i, design in enumerate(build.WEIGHTS.values())]
    return ds


def match_b_to_p(font):
    """Widen the upright b family by p's extra advance; return the additions per master."""
    added = {}
    for master in font.masters:
        extra = round(font.glyphs['p'].layers[master.id].width-font.glyphs['b'].layers[master.id].width, 2)
        added[master.name] = extra
        for name in B_TAKES_P_ADVANCE:
            layer = font.glyphs[name].layers[master.id]
            layer.width = float(round(layer.width+extra, 2))
    font.userData['Lato26.bTakesPAdvance'] = {'glyphs': list(B_TAKES_P_ADVANCE), 'added': added}
    return added


def widen_black(font):
    """Give the BLACK_ADVANCES letters and their followers those advances at the Black master.

    Returns what each letter gained.
    """
    master = max(font.masters, key=lambda m: m.axes[0])
    added = {}
    for letter, advance in BLACK_ADVANCES.items():
        extra = round(advance-font.glyphs[letter].layers[master.id].width, 2)
        assert 0 < extra < 20, (letter, extra)
        added[letter] = extra
        for name in (letter,)+BLACK_FOLLOWERS[letter]:
            layer = font.glyphs[name].layers[master.id]
            layer.width = float(round(layer.width+extra, 2))
    result = {'master': master.name, 'advances': BLACK_ADVANCES, 'added': added,
              'followers': {letter: list(names) for letter, names in BLACK_FOLLOWERS.items()}}
    font.userData['Lato26.blackAdvances'] = result
    return result


def add_capital_spacing(font):
    pairs = {}
    for master in font.masters:
        pairs[master.id] = {}
        for left, additions in (('l'+SUFFIX, CAPITAL_SPACING), ('l.ss05', UPSTREAM_TAIL_SPACING)):
            pairs[master.id][left] = {}
            for right, extra in additions.items():
                before = effective(font, master.id, left, right)
                font.setKerningForPair(master.id, left, right, before+extra)
                pairs[master.id][left][right] = {'before': before, 'after': before+extra}
    spec = font.userData['Lato26.'+ALTERNATE_SET]
    spec['capitalSpacingAddition'] = CAPITAL_SPACING
    spec['upstreamTailSpacingAddition'] = UPSTREAM_TAIL_SPACING
    spec['capitalSpacingPairs'] = pairs
    return pairs


def compile_variable(font, path):
    font.customParameters['Variable Font Origin'] = next(m.id for m in font.masters if m.axes[0] == 540)
    ds = designspace(font)
    spec = font.userData.get('Lato26.'+ALTERNATE_SET)
    policy = None
    if spec:
        from punctuation_kerning import adjustment
        style = 'Ita' if font.masters[0].italicAngle else 'Upr'
        policy = json.loads(git_bytes(DONOR, 'sources/data/lowercase-spacing.json'))['punctuation_allowance']
        mapping = spec['alternates']
        # Our alternates carry the allowance in their master kerning, which the
        # exact nine-weight curve replaces below.
        policy['lefts'][style] = [mapping[n] for n in policy['lefts'][style] if n in mapping]
        for descriptor in ds.sources:
            if descriptor.layerName:
                continue
            design = descriptor.location[ds.axes[0].name]
            master = next(m for m in font.masters if m.axes[0] == design)
            for left in policy['lefts'][style]:
                for right in policy['rights']:
                    descriptor.font.kerning[left, right] = effective(font, master.id, left, right)-adjustment(policy, right, design)
    FontProject().run_from_designspace(ds, output=['variable'],
        output_path=str(path), use_production_names=False, filters=[])
    if policy:
        from punctuation_kerning import append_variable_adjustments
        result = TTFont(path)
        # Upstream's tailed l forms have no allowance of their own; they gain
        # the same curve here.
        policy['lefts'][style] += spec['upstreamTailGlyphs']
        append_variable_adjustments(result, style, policy)
        result.save(path)


def export_otf(font, path):
    """Make CFF from the same static outlines and preserve all layout tables."""
    from fontTools.fontBuilder import FontBuilder
    from fontTools.pens.t2CharStringPen import T2CharStringPen
    from fontTools.pens.qu2cuPen import Qu2CuPen
    from fontTools.pens.filterPen import ContourFilterPen
    from fontTools.pens.reverseContourPen import ReverseContourPen

    class ExplicitStartPen(ContourFilterPen):
        """Start contours that have no on-curve point at their implied one.

        Overlap removal drops implied on-curve points, so a round contour can
        consist of off-curve points only; the cubic conversion needs a start.
        """
        def filterContour(self, contour):
            operator, points = contour[0]
            if operator != 'qCurveTo' or points[-1] is not None:
                return contour
            (ax, ay), (bx, by) = points[-2], points[0]
            start = ((ax+bx)/2, (ay+by)/2)
            return [('moveTo', (start,)), ('qCurveTo', points[:-1]+(start,)), ('closePath', ())]

    result = copy.deepcopy(font)
    glyph_set = font.getGlyphSet()
    strings = {}
    for name in font.getGlyphOrder():
        pen = T2CharStringPen(font['hmtx'][name][0], glyph_set)
        glyph_set[name].draw(ExplicitStartPen(Qu2CuPen(ReverseContourPen(pen), max_err=.01, all_cubic=True)))
        strings[name] = pen.getCharString()
    for tag in ('glyf','loca','fpgm','prep','cvt ','gasp','TTFA','hdmx','VDMX','LTSH'):
        if tag in result:
            del result[tag]
    result.sfntVersion = 'OTTO'
    builder = FontBuilder(font=result, isTTF=False)
    builder.setupCFF(result['name'].getDebugName(6),
        {'FullName':result['name'].getDebugName(4), 'FamilyName':result['name'].getDebugName(1),
         'Weight':result['name'].getDebugName(2), 'version':'3.100',
         'ItalicAngle':result['post'].italicAngle,
         'UnderlinePosition':result['post'].underlinePosition,
         'UnderlineThickness':result['post'].underlineThickness,
         'Notice':result['name'].getDebugName(0)}, strings, {})
    builder.setupMaxp()
    result.save(path)


def hint_current(font, controls=()):
    """Hint the current topology with the native ttfautohint-py engine.
    `controls` are lines of ttfautohint control instructions, if any."""
    import sys
    from truetype_hinting import assert_same_outlines
    unhinted, hinted = CACHE/'static-unhinted.ttf', CACHE/'static-hinted.ttf'
    font.save(unhinted)
    font = TTFont(unhinted)  # Compare the rounded serialized outlines.
    options = list(HINT_OPTIONS)
    if controls:
        (CACHE/'static-controls.txt').write_text('\n'.join(controls)+'\n')
        options += ['--control-file', str(CACHE/'static-controls.txt')]
    subprocess.run([sys.executable, '-m', 'ttfautohint', *options,
        str(unhinted), str(hinted)], check=True)
    result = TTFont(hinted)
    assert_same_outlines(font, result)
    assert font['hmtx'].metrics == result['hmtx'].metrics
    for tag in ('GPOS', 'GSUB', 'GDEF', 'cmap', 'OS/2', 'hhea', 'name'):
        assert font[tag].compile(font) == result[tag].compile(result), tag
    return result


def rehint_existing(styles, skip_carlito):
    import hashlib
    from truetype_hinting import assert_same_outlines
    report = {'options': HINT_OPTIONS, 'fonts': [], 'status': 'passed'}
    paths = []
    for style in styles:
        suffix = 'Italic' if style == 'Ita' else ''
        source_path = ROOT/f'sources/Lato26-{"Italic" if suffix else "Upright"}.glyphs'
        source = GSFont(source_path)
        configure_hinting(source)
        source.save(source_path)
        for name in build.WEIGHTS:
            label = 'Italic' if suffix and name == 'Regular' else name+suffix
            path = ROOT/f'build/Lato3{style}2M/ds-ufo/masters/Lato26-{label}.ttf'
            paths.append((path, ROOT/'build/Lato26-Desktop/Lato26/TTF'/path.name))
        if not skip_carlito:
            path = ROOT/f'build/Carlito26/Carlito26-Light{suffix}.ttf'
            paths.append((path, ROOT/'build/Lato26-Desktop/Carlito26'/path.name))
    for path, desktop in paths:
        before_bytes = path.read_bytes()
        before = TTFont(io.BytesIO(before_bytes))
        hinted = hint_current(before)
        assert_same_outlines(before, hinted)
        hinted.save(path)
        desktop.write_bytes(path.read_bytes())
        report['fonts'].append({
            'path': str(path.relative_to(ROOT)),
            'before_sha256': hashlib.sha256(before_bytes).hexdigest(),
            'after_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'outlines_metrics_layout_names_preserved': True,
            'ttfa': hinted['TTFA'].data.decode(),
        })
        print('Rehinted', path.name, flush=True)
    package(('Desktop',))
    report_path = ROOT/'build/proofs/default-latin-hinting.json'
    report_path.write_text(json.dumps(report, indent=2)+'\n')
    build_report_path = ROOT/'build/proofs/upstream-ss05-build.json'
    build_report = json.loads(build_report_path.read_text())
    build_report['static_hinting_options'] = HINT_OPTIONS
    build_report_path.write_text(json.dumps(build_report, indent=2)+'\n')


def restore_carlito():
    from modified_font_names import rename_font
    report = {}
    for style, suffix in [('Upr', ''), ('Ita', 'Italic')]:
        original = TTFont(io.BytesIO(git_bytes(CARLITO, f'build/Carlito/Carlito-Light{suffix}.ttf')))
        path = ROOT/f'build/Carlito26/Carlito26-Light{suffix}.ttf'
        current = TTFont(path)
        affected = json.loads(git_bytes(DONOR, 'sources/data/lowercase-revision.json'))['styles'][style]['glyphs']
        before = {tag: current[tag].compile(current) for tag in ('GPOS','GSUB','GDEF')}
        for name in affected:
            assert current['hmtx'][name][0] == original['hmtx'][name][0]
            current['glyf'][name] = copy.deepcopy(original['glyf'][name])
            current['hmtx'][name] = original['hmtx'][name]
        current = hint_current(current)
        for tag, data in before.items():
            assert data == current[tag].compile(current), tag
        for name in affected:
            a, b = current['glyf'][name], original['glyf'][name]
            assert a.getCoordinates(current['glyf'])[:2] == b.getCoordinates(original['glyf'])[:2], name
        rename_font(current)
        current.save(path)
        desktop = ROOT/'build/Lato26-Desktop/Carlito26'/path.name
        desktop.parent.mkdir(parents=True, exist_ok=True)
        current.save(desktop)
        path.with_name('report-'+path.stem+'.tsv').write_bytes(git_bytes(CARLITO, f'build/Carlito/report-Carlito-Light{suffix}.tsv'))
        report[style] = {'restored_glyphs':len(affected), 'layout_preserved':True}
        print('Restored', path, flush=True)
    return report


def package(kinds=('Desktop', 'Variable')):
    for kind in kinds:
        directory = ROOT/f'build/Lato26-{kind}'
        directory.mkdir(parents=True, exist_ok=True)
        (directory/'README.txt').write_bytes((ROOT/f'sources/data/{kind.lower()}-readme.txt').read_bytes())
        with zipfile.ZipFile(directory.with_suffix('.zip'), 'w', zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(directory.rglob('*')):
                if path.is_file() and path.name != 'LICENSE.txt' and not path.name.startswith('.') and path.suffix in {'.ttf', '.otf', '.woff2', '.txt'}:
                    archive.write(path, str(path.relative_to(directory)))
            archive.write(ROOT/'LICENSE.txt', 'LICENSE.txt')


def build_statics(style, variable):
    """Instantiate, hint and export the nine static weights of one style."""
    import shutil
    from static_overlaps import remove_overlaps
    italic = 'Italic' if style == 'Ita' else ''
    for weight, name in enumerate(build.WEIGHTS, 1):
        label = 'Italic' if italic and name == 'Regular' else name+italic
        static = instantiateVariableFont(variable, {'wght':weight*100}, inplace=False,
                                         overlap=OverlapMode.KEEP_AND_DONT_SET_FLAGS)
        # Statics drop the variable font's overlapping contours. ttfautohint
        # reads overlaps as extra stems, which clots joins such as the waist
        # of 8 and opens gaps where the arches of h, m and u meet their stems.
        overlapping = remove_overlaps(static)
        family = 'Lato26'
        for nid, value in {1:family,2:label,4:family+' '+label,6:family+'-'+label,16:family,17:label}.items():
            static['name'].setName(value,nid,3,1,0x409)
            static['name'].setName(value,nid,1,0,0)
        static['OS/2'].fsSelection = (static['OS/2'].fsSelection & ~0x61) | (1 if italic else 0) | (0x20 if weight == 7 else (0x40 if not italic else 0))
        static['head'].macStyle = (1 if weight == 7 else 0) | (2 if italic else 0)
        # Fresh hints use this font's own topology; historical Bold-a point
        # controls refer to the former default a and must not be reused.
        static = hint_current(static)
        dest = ROOT/f'build/Lato3{style}2M/ds-ufo/masters/Lato26-{label}.ttf'
        static.save(dest)
        desktop = ROOT/f'build/Lato26-Desktop/Lato26/TTF/Lato26-{label}.ttf'
        desktop.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(dest, desktop)
        export_otf(static, dest.with_suffix('.otf'))
        desktop_otf = ROOT/f'build/Lato26-Desktop/Lato26/OTF/Lato26-{label}.otf'
        desktop_otf.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(dest.with_suffix('.otf'), desktop_otf)
        print('Built', label+('; overlaps kept in '+' '.join(overlapping) if overlapping else ''), flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--sources-only', action='store_true')
    ap.add_argument('--style', choices=['Upr', 'Ita', 'all'], default='all')
    ap.add_argument('--skip-carlito', action='store_true')
    ap.add_argument('--rehint-only', action='store_true',
                    help='Rehint existing static TTFs and refresh the desktop archive without rebuilding outlines')
    ap.add_argument('--statics-only', action='store_true',
                    help='Rebuild the static TTFs and OTFs and the desktop archive from the existing variable fonts')
    args = ap.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    if args.rehint_only:
        if args.sources_only:
            ap.error('--rehint-only cannot be combined with --sources-only')
        rehint_existing(['Upr', 'Ita'] if args.style == 'all' else [args.style], args.skip_carlito)
        return
    if args.statics_only:
        if args.sources_only:
            ap.error('--statics-only cannot be combined with --sources-only')
        for style in (['Upr', 'Ita'] if args.style == 'all' else [args.style]):
            italic = 'Italic' if style == 'Ita' else ''
            build_statics(style, TTFont(ROOT/f'build/Lato26-Variable/Lato26-Variable{italic}.ttf'))
        package(('Desktop',))
        return
    report = {'upstream': subprocess.check_output(['git','rev-parse',UPSTREAM],cwd=ROOT,text=True).strip(),
              'donor': DONOR, 'static_hinting_options': HINT_OPTIONS, 'styles': {}}
    previous_report = ROOT/'build/proofs/upstream-ss05-build.json'
    previous = json.loads(previous_report.read_text()) if previous_report.exists() else {}
    if args.skip_carlito and 'carlito' in previous:
        report['carlito'] = previous['carlito']
    if args.style != 'all':
        # The style left alone keeps what the last build recorded for it.
        report['styles'] = dict(previous.get('styles', {}))
    for style in (['Upr','Ita'] if args.style == 'all' else [args.style]):
        print('Loading', style, flush=True)
        donor = load_donor(style)
        font = upstream_source(style, donor)
        print('Converted upstream', style, flush=True)
        baseline = copy.deepcopy(font)
        mapping, pairs = add_alternates(font, donor, style)
        capital_pairs = add_capital_spacing(font)
        b_advance = match_b_to_p(font) if style == 'Upr' else None
        black_advances = widen_black(font) if style == 'Upr' else None
        suffix = 'Italic' if style == 'Ita' else 'Upright'
        path = ROOT/f'sources/Lato26-{suffix}.glyphs'
        font.save(path)
        baseline.save(CACHE/f'upstream-{style}.glyphs')
        report['styles'][style] = {'alternate_set':ALTERNATE_SET, 'alternates':mapping, 'kerning_overrides':pairs,
                                    'lo_spacing_addition':LO_SPACING,
                                    'capital_spacing_addition':CAPITAL_SPACING,
                                    'upstream_tail_spacing_addition':UPSTREAM_TAIL_SPACING,
                                    'capital_spacing_pairs':capital_pairs,
                                    'b_takes_p_advance':b_advance,
                                    'black_advances':black_advances}
        print(path, len(mapping), 'alternates;', pairs, 'pair overrides', flush=True)
        if args.sources_only:
            continue
        directory = ROOT/'build/Lato26-Variable'
        directory.mkdir(parents=True, exist_ok=True)
        italic = 'Italic' if style == 'Ita' else ''
        output = directory/f'Lato26-Variable{italic}.ttf'
        compile_variable(font, output)
        compile_variable(baseline, CACHE/f'upstream-{style}.ttf')
        variable = TTFont(output)
        importlib.import_module('32_build_variable_fonts').normalize_names(variable, bool(italic))
        variable.save(output)
        web = copy.deepcopy(variable); web.flavor = 'woff2'; web.save(output.with_suffix('.woff2'))
        build_statics(style, variable)
    if not args.sources_only:
        if not args.skip_carlito:
            report['carlito'] = restore_carlito()
        (ROOT/'build/Lato26-Variable/build-info.json').write_text(json.dumps(report, indent=2)+'\n')
        package()
    (ROOT/'build/proofs/upstream-ss05-build.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__ == '__main__':
    main()
