#!/usr/bin/env python3
"""Verify default upstream outlines/layout, ss05 spacing and opt-in Lato26 forms."""
import copy
import importlib
import json
from functools import lru_cache
from pathlib import Path

import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.misc.roundTools import otRound
from lowercase_kerning import pair_advance
from punctuation_kerning import adjustment
from glyphsLib import GSFont

build = importlib.import_module('47_build_upstream_ss05')
ROOT, CACHE, SET = build.ROOT, build.CACHE, build.ALTERNATE_SET


@lru_cache(maxsize=4)
def shaping_font(path):
    return hb.Face(path.read_bytes()), TTFont(path)


def shape(path, text, weight, *features):
    face, tt = shaping_font(path)
    font = hb.Font(face)
    font.set_variations({'wght': weight})
    buf = hb.Buffer(); buf.add_str(text); buf.guess_segment_properties()
    hb.shape(font, buf, {tag: True for tag in features})
    return [(tt.getGlyphName(g.codepoint), p.x_advance, p.x_offset, p.y_offset)
            for g,p in zip(buf.glyph_infos,buf.glyph_positions)]


def black_gains():
    """Per glyph, the upright letter whose Black gain it shares (see build.BLACK_ADVANCES)."""
    return {name: letter for letter, names in build.BLACK_FOLLOWERS.items() for name in (letter,)+names}


def la_extra(weight):
    """LA_SPACING interpolated between the master design locations at a wght value."""
    stops = [(100+i*100, design) for i, design in enumerate(build.build.WEIGHTS.values())]
    (w0, d0), (w1, d1) = next((lo, hi) for lo, hi in zip(stops, stops[1:]) if lo[0] <= weight <= hi[0])
    design = d0+(d1-d0)*(weight-w0)/(w1-w0)
    masters = sorted(build.LA_SPACING.items())
    (m0, v0), (m1, v1) = next((lo, hi) for lo, hi in zip(masters, masters[1:]) if lo[0] <= design <= hi[0])
    return v0+(v1-v0)*(design-m0)/(m1-m0)


def black_share(letter, weight):
    """What a BLACK_ADVANCES letter gains at a weight: all of it at Black, nothing up to Bold."""
    stops = [(100+i*100, design) for i, design in enumerate(build.build.WEIGHTS.values())]
    (w0, d0), (w1, d1) = next((lo, hi) for lo, hi in zip(stops, stops[1:]) if lo[0] <= weight <= hi[0])
    design = d0+(d1-d0)*(weight-w0)/(w1-w0)
    bold, black = build.build.WEIGHTS['Bold'], build.build.WEIGHTS['Black']
    upstream = shape(CACHE/'upstream-Upr.ttf', letter, 900)[0][1]
    return max(0, design-bold)/(black-bold)*(build.BLACK_ADVANCES[letter]-upstream)


def main(styles=("Upr", "Ita")):
    result = {'status':'passed','styles':{}}
    for style, suffix in [('Upr',''),('Ita','Italic')]:
        if style not in styles:
            continue
        path = ROOT/f'build/Lato26-Variable/Lato26-Variable{suffix}.ttf'
        base_path = CACHE/f'upstream-{style}.ttf'
        current, original = TTFont(path), TTFont(base_path)
        source = GSFont(ROOT/f'sources/Lato26-{"Italic" if suffix else "Upright"}.glyphs')
        for instance in source.instances:
            assert instance.customParameters['Autohint']
            assert instance.customParameters['TTFAutohint options'] == build.GLYPHS_HINT_OPTIONS
        spec = source.userData['Lato26.'+SET]
        mapping = dict(spec['alternates'])
        tails = list(spec['upstreamTailGlyphs'])
        # Names as shaped by the new set, from default or upstream ss05 names.
        capitals = dict(spec['barredCapitalAlternates'])
        to_alt = {**mapping, **{name+'.ss05': alt for name, alt in mapping.items()},
                  **capitals, **{name+'.ss05': alt for name, alt in capitals.items()}}
        spacing_path = CACHE/f'spacing-baseline-{style}.ttf'
        spacing_path.write_bytes(build.git_bytes('3cb00ee1b', str(path.relative_to(ROOT))))
        donor = build.load_donor(style)
        # Check the authored alternate paths and widths, including all accents,
        # at all four masters before quadratic conversion.
        for name, alt in mapping.items():
            for master in source.masters:
                a, b = source.glyphs[alt].layers[master.id], donor.glyphs[name].layers[master.id]
                if style == 'Upr' and name == 'e' and master.axes[0] in (780, 1000):
                    b = copy.deepcopy(b, {id(donor): None})
                    loss = 8 if master.axes[0] == 780 else 13
                    build.lift_e_crossbar(b, loss)
                    nodes = a.paths[0].nodes
                    assert nodes[43].position.y - nodes[44].position.y == (156 if loss == 8 else 188)
                assert a.width == b.width, (style,name,'advance')
                assert [[(tuple(n.position),n.type,n.smooth) for n in p.nodes] for p in a.paths] == [[(tuple(n.position),n.type,n.smooth) for n in p.nodes] for p in b.paths], (style,name,'paths')
                assert [(c.name,tuple(c.transform)) for c in a.components] == [
                    (mapping.get(c.name,c.name),tuple(c.transform)) for c in b.components], (style,name,'components')
        policy = json.loads(build.git_bytes(build.DONOR, 'sources/data/lowercase-spacing.json'))['punctuation_allowance']
        assert not set(('J.ss05', 'Jcircumflex.ss05', 'Jstroke.ss05', 'LJ.ss05', 'NJ.ss05')) & set(current.getGlyphOrder())
        # The barred I keeps upstream's stem, bar heights, sidebearings and
        # accents; its bars are shorter and its advance loses the same length.
        def extent(layer):
            xs = [n.position.x for p in layer.paths for n in p.nodes]
            return min(xs), layer.width-max(xs)
        for master in source.masters:
            a, b = source.glyphs[capitals['I']].layers[master.id], source.glyphs['I.ss05'].layers[master.id]
            assert all(abs(x-y) < .02 for x, y in zip(extent(a), extent(b))), (style, master.name, 'sidebearings', extent(a), extent(b))
            shift = a.paths[0].nodes[0].position.x-b.paths[0].nodes[0].position.x
            total = b.width-a.width
            assert all(abs(n.position.x-shift-o.position.x) < .02 and n.position.y == o.position.y
                       for n, o in zip(a.paths[0].nodes, b.paths[0].nodes, strict=True)), (style, 'stem')
            target = float(spec['barOverhang'][str(master.axes[0])])*max(n.position.y for p in a.paths for n in p.nodes)
            for bar, old in zip(a.paths[1:], b.paths[1:]):
                assert [n.position.y for n in bar.nodes] == [n.position.y for n in old.nodes], (style, 'bar height')
                ys = [n.position.y for n in bar.nodes]
                outer = max(ys) if min(ys) > 700 else min(ys)
                left, right = build.stem_edges(a.paths[0], outer)
                ends = [n.position.x for n in bar.nodes if n.position.y == outer]
                assert abs(left-min(ends)-target) <= 1 and abs(max(ends)-right-target) <= 1, (style, master.name, ends, target)
            for name, alt in capitals.items():
                a, b = source.glyphs[alt].layers[master.id], source.glyphs[name+'.ss05'].layers[master.id]
                assert abs(b.width-a.width-total) < .02, (style, alt, 'advance')
                assert len(a.anchors) == len(b.anchors) and all(abs(x.position.x-y.position.x-shift) < .02 or abs(x.position.x-y.position.x+total) < .02
                    for x, y in zip(a.anchors, b.anchors)), (style, alt, 'anchors')
                assert [c.name for c in a.components] == [to_alt.get(c.name, c.name) for c in b.components], (style, alt)
                for x, y in zip(a.components, b.components):
                    dx = x.position[0]-y.position[0]
                    assert x.name == capitals['I'] and dx == 0 or abs(dx-shift) < .02 or abs(dx+total) < .02, (style, alt, x.name)
                if name != 'I':
                    assert not a.paths and not b.paths, (style, alt)
        unchanged = set(original.getGlyphOrder())-set(mapping.values())-set(capitals.values())
        widened = set(build.B_TAKES_P_ADVANCE) if style == 'Upr' else set()
        # Some letters and their accented forms are also wider at Black, by a
        # share that is nothing up to Bold.
        heavier = black_gains() if style == 'Upr' else {}
        assert widened <= unchanged and set(heavier) <= unchanged
        if style == 'Upr':
            black = instantiateVariableFont(current,{'wght':900},inplace=False)
            for letter, advance in build.BLACK_ADVANCES.items():
                assert black_share(letter, 700) == 0 and 0 < black_share(letter, 900) < 20, letter
                assert black['hmtx'][letter][0] == advance, (letter, advance)
            assert black['hmtx']['b'][0] == build.BLACK_ADVANCES['p']
        for weight in sorted(set(range(100,901,100)) | {250,550,850}):
            a = instantiateVariableFont(current,{'wght':weight},inplace=False)
            b = instantiateVariableFont(original,{'wght':weight},inplace=False)
            for name in unchanged:
                if name in heavier:
                    # Same outline and left side bearing; the b family gains p's extra
                    # width over b, and all of them the Black share.
                    extra = (b['hmtx']['p'][0]-b['hmtx']['b'][0] if name in widened else 0)+black_share(heavier[name], weight)
                    assert a['hmtx'][name][1] == b['hmtx'][name][1], (style,weight,name,'lsb')
                    assert abs(a['hmtx'][name][0]-b['hmtx'][name][0]-extra) <= 1, (style,weight,name,'advance')
                    assert a['hmtx']['b'][0] == a['hmtx']['p'][0], (style,weight,'b and p advances')
                else:
                    assert a['hmtx'][name] == b['hmtx'][name], (style,weight,name,'metrics')
                ga,gb=a['glyf'][name],b['glyf'][name]
                assert ga.getCoordinates(a['glyf']) == gb.getCoordinates(b['glyf']), (style,weight,name,'outline')
            if weight % 100 == 0:
                design = list(build.build.WEIGHTS.values())[weight//100-1]
                masters = sorted(source.masters, key=lambda m:m.axes[0])
                lo, hi = next((lo, hi) for lo, hi in zip(masters, masters[1:]) if lo.axes[0] <= design <= hi.axes[0])
                t = (design-lo.axes[0])/(hi.axes[0]-lo.axes[0])
                for left in policy['lefts'][style]:
                    if left not in mapping:
                        continue
                    for right in policy['rights']:
                        ka = build.effective(donor,lo.id,left,right)-adjustment(policy,right,lo.axes[0])
                        kb = build.effective(donor,hi.id,left,right)-adjustment(policy,right,hi.axes[0])
                        expected = otRound(ka*(1-t)+kb*t)+adjustment(policy,right,design)
                        actual = pair_advance(a,mapping[left],right)
                        assert abs(actual-expected) <= 1, (style,weight,left,right,actual,expected)
                # Upstream's tailed l forms gain the same allowance, and J spacing.
                for left in tails:
                    for right in policy['rights']:
                        extra = pair_advance(a,left,right)-pair_advance(b,left,right)
                        assert extra == adjustment(policy,right,design), (style,weight,left,right,extra)
                for right, addition in build.UPSTREAM_TAIL_SPACING.items():
                    extra = pair_advance(a,'l.ss05',right)-pair_advance(b,'l.ss05',right)
                    assert abs(extra-addition) <= 1, (style,weight,right,extra)
        texts = ['Il1 a e l á é ł ľ æ œ fl ffi ffl la le lo lc ll lt l.',
                 'The quick brown fox jumps over the lazy dog. A little elegant letter.',
                 'αβγ Ελληνικά Кириллица аллея', 'a\u0301 e\u0301 l\u0301']
        # Every encoded character also exercises upstream substitutions and
        # attachment. Compare names rather than glyph IDs (alternates append).
        texts.append(''.join(chr(c) for c in sorted(original.getBestCmap())))
        for weight in range(100,901,50):
            for text in texts:
                # Default shaping matches upstream, except that the b family gains p's extra
                # advance, and the BLACK_ADVANCES letters and their followers the Black share.
                to_p = shape(base_path,'p',weight)[0][1]-shape(base_path,'b',weight)[0][1]
                got, want = shape(path,text,weight), shape(base_path,text,weight)
                assert len(got) == len(want), (style,weight,'default shaping')
                for g, w in zip(got, want):
                    if g[0] in heavier:
                        extra = (to_p if g[0] in widened else 0)+black_share(heavier[g[0]], weight)
                        assert g[0] == w[0] and g[2:] == w[2:] and abs(g[1]-w[1]-extra) <= 1, (style,weight,g,w)
                    else:
                        assert g == w, (style,weight,'default shaping',g,w)
                # ss05 keeps upstream's glyphs; only spacing after its tailed l changes.
                assert [item[0] for item in shape(path,text,weight,'ss05')] == [
                    item[0] for item in shape(base_path,text,weight,'ss05')], (style,weight,'ss05 glyphs')
                # The new set gives the same result alone or on top of ss05.
                assert shape(path,text,weight,SET) == shape(path,text,weight,'ss05',SET), (style,weight,'combined sets')
            for text in ('la le lo lt ly ll', 'Il1 Illinois', 'fl ffl ffi', 'Jl Ja'):
                # The same holds with ss05 on, again but for the Black share.
                got, want = shape(path,text,weight,'ss05'), shape(base_path,text,weight,'ss05')
                assert len(got) == len(want) and all(
                    g == w or g[0] in heavier and g[0] not in widened and g[0] == w[0] and g[2:] == w[2:]
                    and abs(g[1]-w[1]-black_share(heavier[g[0]], weight)) <= 1
                    for g, w in zip(got, want)), (style,weight,text,'ss05 spacing')
            for char in ('a','e','l','á','é','ł','ľ'):
                before=shape(path,char,weight)
                after=shape(path,char,weight,SET)
                assert after[0][0] == mapping.get(before[0][0],before[0][0]), (style,weight,char,after)
            for text in ('fl','ffl'):
                before=shape(base_path,text,weight,'ss05')
                after=shape(path,text,weight,SET)
                assert len(after) == 2 and after[-1][0] == 'l'+build.SUFFIX, (style,weight,text,after)
                assert [p[0] for p in after] == [to_alt.get(p[0],p[0]) for p in before], (style,weight,text,after)
            assert shape(path,'ffi',weight,SET) == shape(base_path,'ffi',weight,'ss05')
            for text in ('J', 'Ĵ', 'Ɉ', 'Ǉ', 'Ǌ', 'Ĳ', 'lJ', 'Jl', 'Ja', 'J\u0302', 'I', 'Í', 'Il'):
                before = shape(base_path, text, weight, 'ss05')
                after = shape(path, text, weight, SET)
                for old, new in zip(before, after, strict=True):
                    expected_name = to_alt.get(old[0], old[0])
                    assert new[0] == expected_name, (style, weight, text, old, new)
            assert [item[1:] for item in shape(path, 'JJ', weight, SET)] == [
                item[1:] for item in shape(path, 'JJ', weight)]
            for text in ('J\u0301', 'J\u0307', 'J\u0323', 'J\u0301\u0323'):
                before = shape(path, text, weight)
                after = shape(path, text, weight, SET)
                assert before == after, (style, weight, text, 'mark attachment')
            # The reviewed spacing, when its forms were still in ss05, plus
            # the later capital additions; the barred I is narrower.
            narrower = {shape(path, char, weight, 'ss05')[0][0]:
                        shape(path, char, weight, SET)[0][1]-shape(path, char, weight, 'ss05')[0][1] for char in 'IĲ'}
            assert all(value < 0 for value in narrower.values()), narrower
            for text in ('lJ', 'lI', 'lJlI', 'lJlJ', 'lIlI', 'FillJitter', 'Jl', 'Il', 'JJ', 'II',
                         'la', 'le', 'lo', 'lĴ', 'lɈ', 'lǇ', 'lǊ', 'Ĳ'):
                before = shape(spacing_path, text, weight, 'ss05')
                after = shape(path, text, weight, SET)
                expected = []
                for index, item in enumerate(before):
                    following = before[index+1][0] if index+1 < len(before) else None
                    extra = build.CAPITAL_SPACING[to_alt.get(following, following)] if (
                        item[0] == 'l.ss05' and following in ('J', 'I.ss05')) else 0
                    la = style == 'Upr' and to_alt.get(item[0], item[0]) == 'l'+build.SUFFIX and to_alt.get(following, following) == 'a'+build.SUFFIX
                    extra += la_extra(weight) if la else 0
                    expected.append((to_alt.get(item[0], item[0]), item[1]+extra+narrower.get(item[0], 0), item[2], item[3]))
                # Interpolated additions round with the rest of the pair, so allow a unit.
                assert len(after) == len(expected) and all(a[0] == e[0] and a[2:] == e[2:] and abs(a[1]-e[1]) <= 1
                                                           for a, e in zip(after, expected)), (style, weight, text, before, after)
        for master in source.masters:
            for left, additions in (('l'+build.SUFFIX, build.CAPITAL_SPACING), ('l.ss05', build.UPSTREAM_TAIL_SPACING)):
                for right, extra in additions.items():
                    pair = spec['capitalSpacingPairs'][master.id][left][right]
                    assert pair['after']-pair['before'] == extra
                    assert build.effective(source, master.id, left, right) == pair['after']
            for left in ['l','f_l','f_f_l']:
                for char in 'abcdefghijklmnopqrstuvwxyz.,:;!?':
                    right = current.getBestCmap()[ord(char)]
                    alt = mapping[left]
                    other = mapping.get(right,right)
                    extra = build.LO_SPACING if (left, right) == ('l', 'o') else 0
                    if style == 'Upr' and right == 'a':
                        extra += build.LA_SPACING[master.axes[0]]
                    assert build.effective(source,master.id,alt,other) == build.effective(donor,master.id,left,right) + extra, (style,left,right)
        static_fonts = []
        for weight, name in enumerate(build.build.WEIGHTS, 1):
            label = 'Italic' if suffix and name == 'Regular' else name+suffix
            for extension in ('ttf', 'otf'):
                static_path = ROOT/f'build/Lato3{style}2M/ds-ufo/masters/Lato26-{label}.{extension}'
                if extension == 'ttf':
                    static = TTFont(static_path)
                    info = static['TTFA'].data.decode()
                    for setting in ('gray-stem-width-mode = quantized',
                                    'gdi-cleartype-stem-width-mode = strong',
                                    'dw-cleartype-stem-width-mode = quantized',
                                    'fallback-script = latn',
                                    'windows-compatibility = 0'):
                        assert setting in info, (static_path, setting)
                    # Overlapping contours mislead the autohinter, so statics
                    # merge the stems, arches and bowls the variable font keeps apart.
                    for name in ('h', 'm', 'n', 'u'):
                        assert static['glyf'][name].numberOfContours == 1, (static_path, name)
                    assert static['glyf']['eight'].numberOfContours == 3, static_path
                for features in ((), ('ss05',), (SET,)):
                    for text in ('lJ', 'lI', 'l. l, l: l!', 'FillJitter', 'fl', 'ffl', 'ffi', 'J\u0301\u0323'):
                        expected = shape(path, text, weight*100, *features)
                        actual = shape(static_path, text, weight*100, *features)
                        # Glyphs and advances agree exactly. A mark's offset is the
                        # difference of two anchors: HarfBuzz interpolates both and
                        # rounds the difference, while a static font holds each anchor
                        # already rounded, so between masters they can be a unit apart.
                        assert len(actual) == len(expected) and all(
                            a[:2] == e[:2] and abs(a[2]-e[2]) <= 1 and abs(a[3]-e[3]) <= 1
                            for a, e in zip(actual, expected)), (static_path, text, features, actual, expected)
                static_fonts.append(static_path.name)
        result['styles'][style]={'unchanged_upstream_glyphs':len(unchanged),'alternate_set':SET,'alternate_glyphs':len(mapping),
            'capital_spacing_addition':build.CAPITAL_SPACING,
            'capital_spacing_pairs':[f'l{build.SUFFIX} J', f'l{build.SUFFIX} I{build.SUFFIX}'],
            'barred_capital_alternates':len(capitals),
            'upstream_tail_spacing_addition':build.UPSTREAM_TAIL_SPACING,
            'upstream_tail_glyphs':tails,
            'ligatures':{'fl':f'f + l{build.SUFFIX}', 'ffl':f'f_f + l{build.SUFFIX}', 'ffi':'upstream'},
            'validated_static_fonts':static_fonts,
            'static_hinting_options':build.HINT_OPTIONS,
            'punctuation_curve_weights':list(range(100,901,100)), 'outline_weights':sorted(set(range(100,901,100)) | {250,550,850}), 'shaping_weights':list(range(100,901,50))}
        print(style, result['styles'][style], flush=True)
    for filename in ('upstream-ss05-validation.json', 'variable-ligature-validation.json'):
        (ROOT/'build/proofs'/filename).write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    main()
