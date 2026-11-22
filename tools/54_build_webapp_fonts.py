#!/usr/bin/env python3
"""Graft Lato26 spacing and alternates onto the webapp's Lato v3 WOFF2 files.

The webapp ships its own build of upstream Lato 3.100, with different glyph
names, kerning layout, font names and hinting limits. Its files are therefore
kept as they are, and only the following is added from this repository's
static fonts:

  spacing  ss05 keeps its glyphs; pairs after upstream's tailed l gain our
           allowance before punctuation and our spacing before J.
  forms    The same, plus the ss09 alternates with their substitutions,
           kerning and mark anchors. The whole font is then hinted again with
           the recipe that reproduces the webapp file's existing hints.
"""
import argparse
import copy
import importlib
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import uharfbuzz as hb
from fontTools.otlLib.builder import (buildLookup, buildPairPosGlyphs, buildSingleSubstSubtable,
                                      buildValue)
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables
from fontTools.ttLib.tables.ttProgram import Program
from punctuation_kerning import adjustment
from static_overlaps import difference, polygons

build = importlib.import_module('47_build_upstream_ss05')
ROOT, SET, SUFFIX = build.ROOT, build.ALTERNATE_SET, build.SUFFIX
WEIGHTS = build.build.WEIGHTS
FILES = {'lato-light': ('Upr', 'Light'), 'lato-regular': ('Upr', 'Regular'),
         'lato-bold': ('Upr', 'Bold'), 'lato-black': ('Upr', 'Black'),
         'lato-italic-light': ('Ita', 'LightItalic'), 'lato-italic': ('Ita', 'Italic'),
         'lato-italic-bold': ('Ita', 'BoldItalic'), 'lato-italic-black': ('Ita', 'BlackItalic')}
# The webapp hints Regular and Italic up to 16 ppem and the other styles up
# to 5 ppem. These options reproduce every existing glyph program exactly.
HINTED_TO_16 = {'lato-regular', 'lato-italic'}


def hint_options(stem):
    limit = 16 if stem in HINTED_TO_16 else 5
    return ['--no-info', f'--hinting-range-min={min(8, limit)}',
            f'--hinting-range-max={limit}', f'--hinting-limit={limit}']


def load(path):
    font = TTFont(path, recalcTimestamp=False)
    font.flavor = None
    for tag in ('GSUB', 'GPOS', 'GDEF'):
        font[tag].table.ensureDecompiled(recurse=True)
    return font


def design_weight(label):
    return WEIGHTS[label.replace('Italic', '') or 'Regular']


class Names:
    """Glyph names of the webapp build for glyph names of ours."""
    def __init__(self, source, target):
        self.target = set(target.getGlyphOrder())
        self.cmap = target.getBestCmap()
        self.codes = {}
        for code, name in source.getBestCmap().items():
            self.codes.setdefault(name, code)
        self.new = {}

    def __call__(self, name):
        if name in self.new:
            return self.new[name]
        if self.codes.get(name) in self.cmap:
            return self.cmap[self.codes[name]]
        return name if name in self.target else None


class Kerning:
    """Pair kerning as HarfBuzz applies it: one subtable per lookup, summed."""
    def __init__(self, font):
        table = font['GPOS'].table
        indices = sorted({i for record in table.FeatureList.FeatureRecord
                          if record.FeatureTag == 'kern' for i in record.Feature.LookupListIndex})
        self.lookups = []
        for subtables in map(pair_subtables, (table.LookupList.Lookup[i] for i in indices)):
            parsed = []
            for sub in subtables:
                value = lambda record: getattr(record.Value1, 'XAdvance', 0) if record.Value1 else 0
                if sub.Format == 1:
                    pairs = {}
                    for left, row in zip(sub.Coverage.glyphs, sub.PairSet):
                        for record in row.PairValueRecord:
                            pairs.setdefault((left, record.SecondGlyph), value(record))
                    parsed.append((pairs, None, None, None))
                else:
                    matrix = [[value(record) for record in row.Class2Record] for row in sub.Class1Record]
                    parsed.append((set(sub.Coverage.glyphs), sub.ClassDef1.classDefs,
                                   sub.ClassDef2.classDefs, matrix))
            self.lookups.append(parsed)

    def __call__(self, left, right):
        total = 0
        for subtables in self.lookups:
            for first, class1, class2, matrix in subtables:
                if matrix is None:
                    value = first.get((left, right))
                    if value is None:
                        continue
                else:
                    second = class2.get(right, 0)
                    if left not in first or not second:
                        continue
                    value = matrix[class1.get(left, 0)][second]
                total += value
                break
        return total


def subtables(lookup):
    return [getattr(sub, 'ExtSubTable', sub) for sub in lookup.SubTable]


def lookup_type(lookup):
    first = lookup.SubTable[0]
    return getattr(first, 'ExtensionLookupType', lookup.LookupType)


def pair_subtables(lookup):
    return subtables(lookup) if lookup_type(lookup) == 2 else []


def kern_lookups(font):
    table = font['GPOS'].table
    indices = sorted({i for record in table.FeatureList.FeatureRecord
                      if record.FeatureTag == 'kern' for i in record.Feature.LookupListIndex})
    return [table.LookupList.Lookup[i] for i in indices]


def append_pairs(font, pairs):
    """Add pair adjustments on top of the existing kerning."""
    values = {pair: (buildValue({'XAdvance': value}), None) for pair, value in pairs.items()}
    flags = kern_lookups(font)[0].LookupFlag
    lookup = buildLookup(buildPairPosGlyphs(values, font.getReverseGlyphMap()), flags=flags)
    table = font['GPOS'].table
    index = len(table.LookupList.Lookup)
    table.LookupList.Lookup.append(lookup)
    table.LookupList.LookupCount = index+1
    for record in table.FeatureList.FeatureRecord:
        if record.FeatureTag == 'kern':
            record.Feature.LookupListIndex.append(index)
            record.Feature.LookupCount = len(record.Feature.LookupListIndex)


def tail_spacing(source, target, names, style, label):
    """ss05 pairs after upstream's tailed l: the allowance before punctuation, and J."""
    policy = json.loads(build.git_bytes(build.DONOR, 'sources/data/lowercase-spacing.json'))['punctuation_allowance']
    design = design_weight(label)
    tails = [name for name in policy['lefts'][style] if name.endswith('.ss05') and name in source.getGlyphOrder()]
    pairs = {(names(left), names(right)): adjustment(policy, right, design)
             for left in tails for right in policy['rights']}
    for right, extra in build.UPSTREAM_TAIL_SPACING.items():
        pairs[names('l.ss05'), names(right)] = extra
    assert all(left and right for left, right in pairs), pairs
    # The grafted values must land on what our own build gives these pairs.
    ours, theirs = Kerning(source), Kerning(target)
    reverse = {names(name): name for name in source.getGlyphOrder() if names(name)}
    for (left, right), value in pairs.items():
        assert theirs(left, right)+value == ours(reverse[left], reverse[right]), (left, right)
    return {pair: value for pair, value in pairs.items() if value}


def rules(font, tag):
    table, mapping = font['GSUB'].table, {}
    for record in table.FeatureList.FeatureRecord:
        if record.FeatureTag == tag:
            for index in record.Feature.LookupListIndex:
                for sub in subtables(table.LookupList.Lookup[index]):
                    mapping.update(sub.mapping)
    return mapping


def same_shape(source, name, target, other):
    """Whether two glyphs fill the same area, give or take the builds' rounding."""
    return not difference(polygons(source.getGlyphSet(), name), polygons(target.getGlyphSet(), other))


def add_glyphs(source, target, names, alternates):
    """Copy our alternates, reusing the webapp build's own accents as components."""
    order = list(target.getGlyphOrder())
    for name in alternates:
        names.new[name] = names(name[:-len(SUFFIX)])+SUFFIX
    for name in alternates:
        glyph = copy.deepcopy(source['glyf'][name])
        if glyph.isComposite():
            parts = [names(component.glyphName) for component in glyph.components]
            if all(part and (component.glyphName in alternates or same_shape(source, component.glyphName, target, part))
                   for component, part in zip(glyph.components, parts)):
                for component, part in zip(glyph.components, parts):
                    component.glyphName = part
            else:
                recording, pen = DecomposingRecordingPen(source.getGlyphSet()), TTGlyphPen(None)
                source.getGlyphSet()[name].draw(recording)
                recording.replay(pen)
                glyph = pen.glyph()
        new = names.new[name]
        order.append(new)
        target['glyf'][new] = glyph
        target['hmtx'][new] = source['hmtx'][name]
        base, gdef = names(name[:-len(SUFFIX)]), target['GDEF'].table
        for classes in (gdef.GlyphClassDef, gdef.MarkAttachClassDef):
            if classes and base in classes.classDefs:
                classes.classDefs[new] = classes.classDefs[base]
        for coverage in getattr(getattr(gdef, 'MarkGlyphSetsDef', None), 'Coverage', []):
            if base in coverage.glyphs:
                coverage.glyphs.append(new)
    target.setGlyphOrder(order)
    target['glyf'].setGlyphOrder(order)


def lookup_records(item, seen):
    """Every nested lookup reference inside contextual subtables."""
    if id(item) in seen:
        return
    seen.add(id(item))
    if isinstance(item, (otTables.SubstLookupRecord, otTables.PosLookupRecord)):
        yield item
    elif isinstance(item, (list, tuple)):
        for value in item:
            yield from lookup_records(value, seen)
    elif isinstance(item, otTables.BaseTable):
        for value in vars(item).values():
            yield from lookup_records(value, seen)


def add_feature(target, mapping):
    """Add the new set right after ss05's lookup, so that it also precedes liga."""
    table = target['GSUB'].table
    ss05 = {i for record in table.FeatureList.FeatureRecord if record.FeatureTag == 'ss05'
            for i in record.Feature.LookupListIndex}
    assert len(ss05) == 1, ss05
    index = ss05.pop()+1
    seen = set()
    for lookup in table.LookupList.Lookup:
        for record in lookup_records(lookup, seen):
            record.LookupListIndex += record.LookupListIndex >= index
    for record in table.FeatureList.FeatureRecord:
        record.Feature.LookupListIndex = [i+(i >= index) for i in record.Feature.LookupListIndex]
    table.LookupList.Lookup.insert(index, buildLookup([buildSingleSubstSubtable(mapping)]))
    table.LookupList.LookupCount += 1
    # Feature records stay in tag order; every language system with ss05 gains the set.
    records = table.FeatureList.FeatureRecord
    position = next((i for i, record in enumerate(records) if record.FeatureTag > SET), len(records))
    old = {i for i, record in enumerate(records) if record.FeatureTag == 'ss05'}
    record = otTables.FeatureRecord()
    record.FeatureTag = SET
    record.Feature = otTables.Feature()
    record.Feature.FeatureParams = None
    record.Feature.LookupListIndex = [index]
    record.Feature.LookupCount = 1
    records.insert(position, record)
    table.FeatureList.FeatureCount = len(records)
    for script in table.ScriptList.ScriptRecord:
        systems = [system.LangSys for system in script.Script.LangSysRecord]
        if script.Script.DefaultLangSys:
            systems.append(script.Script.DefaultLangSys)
        for system in systems:
            has_ss05 = bool(old & set(system.FeatureIndex))
            system.FeatureIndex = [i+(i >= position) for i in system.FeatureIndex]
            if system.ReqFeatureIndex != 0xFFFF:
                system.ReqFeatureIndex += system.ReqFeatureIndex >= position
            if has_ss05:
                system.FeatureIndex = sorted(system.FeatureIndex+[position])
            system.FeatureCount = len(system.FeatureIndex)


def clone_kerning(target, bases):
    """Give each new glyph the class and pair kerning of its base glyph."""
    ids = target.getReverseGlyphMap()
    for lookup in kern_lookups(target):
        for sub in pair_subtables(lookup):
            if sub.Format == 1:
                for row in sub.PairSet:
                    present = {record.SecondGlyph: record for record in row.PairValueRecord}
                    for new, base in bases.items():
                        if base in present:
                            record = copy.deepcopy(present[base])
                            record.SecondGlyph = new
                            row.PairValueRecord.append(record)
                    row.PairValueRecord.sort(key=lambda record: ids[record.SecondGlyph])
                    row.PairValueCount = len(row.PairValueRecord)
                rows = dict(zip(sub.Coverage.glyphs, sub.PairSet))
                for new, base in bases.items():
                    if base in rows:
                        sub.Coverage.glyphs.append(new)
                        sub.PairSet.append(copy.deepcopy(rows[base]))
                sub.PairSetCount = len(sub.PairSet)
            else:
                covered = set(sub.Coverage.glyphs)
                for new, base in bases.items():
                    if base in covered:
                        sub.Coverage.glyphs.append(new)
                    for classes in (sub.ClassDef1.classDefs, sub.ClassDef2.classDefs):
                        if base in classes:
                            classes[new] = classes[base]


def alternate_pairs(source, names, alternates):
    """What our build adds to a pair of alternates beyond the kerning of their bases."""
    ours = Kerning(source)
    base = lambda name: name[:-len(SUFFIX)] if name in alternates else name
    everything = [name for name in source.getGlyphOrder() if names(name)]
    pairs = {}
    for left in everything:
        for right in (everything if left in alternates else alternates):
            extra = ours(left, right)-ours(base(left), base(right))
            if extra:
                pairs[names(left), names(right)] = extra
    return pairs


def clone_anchors(target, bases):
    """Attach marks to and with each new glyph as its base glyph does."""
    for lookup in target['GPOS'].table.LookupList.Lookup:
        kind = lookup_type(lookup)
        for sub in subtables(lookup):
            if kind == 4:
                arrays = [(sub.MarkCoverage, sub.MarkArray, 'MarkRecord', 'MarkCount'),
                          (sub.BaseCoverage, sub.BaseArray, 'BaseRecord', 'BaseCount')]
            elif kind == 5:
                arrays = [(sub.MarkCoverage, sub.MarkArray, 'MarkRecord', 'MarkCount'),
                          (sub.LigatureCoverage, sub.LigatureArray, 'LigatureAttach', 'LigatureCount')]
            elif kind == 6:
                arrays = [(sub.Mark1Coverage, sub.Mark1Array, 'MarkRecord', 'MarkCount'),
                          (sub.Mark2Coverage, sub.Mark2Array, 'Mark2Record', 'MarkCount')]
            else:
                continue
            for coverage, array, records, count in arrays:
                present = dict(zip(coverage.glyphs, getattr(array, records)))
                for new, base in bases.items():
                    if base in present:
                        coverage.glyphs.append(new)
                        getattr(array, records).append(copy.deepcopy(present[base]))
                setattr(array, count, len(getattr(array, records)))


def hint(font, stem):
    """Replace all hints, using the options the webapp file was hinted with."""
    for tag in ('fpgm', 'prep', 'cvt '):
        del font[tag]
    for name in font.getGlyphOrder():
        glyph = font['glyf'][name]
        if hasattr(glyph, 'program'):
            glyph.program = Program()
            glyph.program.fromBytecode(b'')
    with tempfile.TemporaryDirectory() as directory:
        unhinted, hinted = Path(directory)/'unhinted.ttf', Path(directory)/'hinted.ttf'
        font.save(unhinted)
        subprocess.run([sys.executable, '-m', 'ttfautohint', *hint_options(stem), str(unhinted), str(hinted)], check=True)
        return load(hinted)


def add_forms(source, target, names, stem):
    mapping = rules(source, SET)
    alternates = [name for name in source.getGlyphOrder() if name in set(mapping.values()) and name.endswith(SUFFIX)]
    add_glyphs(source, target, names, alternates)
    assert all(names(a) and names(b) for a, b in mapping.items()), [a for a, b in mapping.items() if not (names(a) and names(b))]
    add_feature(target, {names(a): names(b) for a, b in mapping.items()})
    bases = {names.new[name]: names(name[:-len(SUFFIX)]) for name in alternates}
    clone_kerning(target, bases)
    append_pairs(target, alternate_pairs(source, names, set(alternates)))
    clone_anchors(target, bases)
    return hint(target, stem), alternates


SHAPERS = {}


def shape(font, text, *features):
    if id(font) not in SHAPERS:
        SHAPERS[id(font)] = (font, hb.Font(hb.Face(save(font))))  # Keeps the font alive, so its id stays unique.
    shaper = SHAPERS[id(font)][1]
    order = font.getGlyphOrder()
    def run(text):
        buffer = hb.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        hb.shape(shaper, buffer, {tag: True for tag in features})
        return [(order[info.codepoint], position.x_advance, position.x_offset, position.y_offset)
                for info, position in zip(buffer.glyph_infos, buffer.glyph_positions)]
    return run(text) if isinstance(text, str) else [run(item) for item in text]


def corpus(font):
    letters = [chr(code) for code in sorted(font.getBestCmap()) if code < 0x250 and chr(code).isprintable()]
    lowercase = 'abcdefghijklmnopqrstuvwxyz'
    return ([''.join(chr(code) for code in sorted(font.getBestCmap()))]
            + [a+b for a in letters for b in lowercase+'IJT.,:;!?)]}-’”…']
            + [a+b for a in 'aelfIJTVWY.,(' for b in letters]
            + ['Illegal waffle fling: fl ffl ffi fi', 'á é ĺ ḷ Í'])


def check_spacing(original, result, source, names, pairs):
    """Only GPOS changes, and only the grafted pairs shape differently."""
    for tag in original.keys():
        if tag not in ('GPOS', 'GlyphOrder', 'head'):
            assert original.getTableData(tag) == result.getTableData(tag), tag
    texts = corpus(original)
    assert shape(original, texts) == shape(result, texts), 'default shaping'
    changed = 0
    for before, after in zip(shape(original, texts, 'ss05'), shape(result, texts, 'ss05')):
        expected = [(name, advance+pairs.get((name, before[i+1][0]), 0) if i+1 < len(before) else advance, x, y)
                    for i, (name, advance, x, y) in enumerate(before)]
        assert after == expected, (before, after)
        changed += after != before
    assert changed, 'no ss05 text changed'
    return {'ss05_pairs': len(pairs), 'corpus_texts': len(texts), 'ss05_texts_changed': changed}


def check_forms(spaced, result, source, names, alternates, stem):
    """Existing glyphs, hints and shaping are untouched; ss09 matches our build."""
    for tag in ('fpgm', 'prep', 'cvt ', 'gasp', 'cmap', 'name', 'OS/2'):
        assert spaced.getTableData(tag) == result.getTableData(tag), tag
    old = spaced.getGlyphOrder()
    assert result.getGlyphOrder()[:len(old)] == old
    for name in old:
        a, b = spaced['glyf'][name], result['glyf'][name]
        assert a == b, name
        assert spaced['hmtx'][name] == result['hmtx'][name], name
    for name in alternates:
        new = names.new[name]
        assert same_shape(source, name, result, new) and source['hmtx'][name] == result['hmtx'][new], name
        assert result['glyf'][new].isComposite() or result['glyf'][new].program.getBytecode(), name
    texts = corpus(spaced)
    for features in ((), ('ss05',)):
        assert shape(spaced, texts, *features) == shape(result, texts, *features), features
    assert shape(result, texts, SET) == shape(result, texts, 'ss05', SET), 'combined sets'
    # Glyph for glyph the same as our build, and each pair of alternates differs
    # from the pair of its bases by exactly as much.
    base = lambda name: name[:-len(SUFFIX)] if name.endswith(SUFFIX) else name
    ours, theirs = Kerning(source), Kerning(result)
    reverse = {names(name): name for name in source.getGlyphOrder() if names(name)}
    pairs = 0
    for text, mine, yours in zip(texts, shape(source, texts, SET), shape(result, texts, SET)):
        if len(mine) != len(yours) or any(item[0] not in reverse for item in yours):
            continue  # Text that the two builds encode or compose differently.
        assert [names(item[0]) for item in mine] == [item[0] for item in yours], (text, mine, yours)
        for (left, *_), (right, *_) in zip(yours, yours[1:]):
            a, b = reverse[left], reverse[right]
            if left.endswith(SUFFIX) or right.endswith(SUFFIX):
                assert theirs(left, right)-theirs(base(left), base(right)) == ours(a, b)-ours(base(a), base(b)), (left, right)
                pairs += 1
    assert pairs
    # Combining marks sit on an alternate where they sit on its base glyph.
    codes = {name: code for code, name in result.getBestCmap().items()}
    marks = [chr(code) for code in range(0x300, 0x370) if code in result.getBestCmap()]
    attached = 0
    for name in alternates:
        if names(name[:-len(SUFFIX)]) not in codes:
            continue
        texts = [chr(codes[names(name[:-len(SUFFIX)])])+mark for mark in marks]
        for plain, alternate in zip(shape(result, texts), shape(result, texts, SET)):
            if len(plain) == len(alternate) == 2 and alternate[0][0] == names.new[name]:
                moved = bool(plain[1][2] or plain[1][3])
                shift = alternate[0][1]-plain[0][1] if moved else 0
                assert (alternate[1][2]+shift, alternate[1][3]) == plain[1][2:], (name, plain, alternate)
                attached += moved
    assert attached
    return {'alternates': len(alternates), 'mark_sequences_checked': attached, 'composites_kept': sum(result['glyf'][names.new[name]].isComposite() for name in alternates),
            'alternate_pairs_checked': pairs, 'hint_options': hint_options(stem)}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('stage', choices=['spacing', 'forms'])
    parser.add_argument('--webapp-fonts', type=Path, required=True, help='Directory holding the webapp\'s current lato-*.woff2 files')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    report = {'stage': args.stage, 'alternate_set': SET, 'fonts': {}}
    for stem, (style, label) in FILES.items():
        source = load(ROOT/f'build/Lato3{style}2M/ds-ufo/masters/Lato26-{label}.ttf')
        original = load(args.webapp_fonts/f'{stem}.woff2')
        target = load(args.webapp_fonts/f'{stem}.woff2')
        names = Names(source, target)
        pairs = tail_spacing(source, target, names, style, label)
        append_pairs(target, pairs)
        spaced = load(io.BytesIO(save(target)))
        entry = {'spacing': check_spacing(original, spaced, source, names, pairs)}
        result = spaced
        if args.stage == 'forms':
            result, alternates = add_forms(source, target, names, stem)
            result = load(io.BytesIO(save(result)))
            entry['forms'] = check_forms(spaced, result, source, names, alternates, stem)
        result.flavor = 'woff2'
        result.save(args.output/f'{stem}.woff2')
        report['fonts'][stem] = entry
        print(stem, entry, flush=True)
    (args.output/'report.json').write_text(json.dumps(report, indent=2)+'\n')


def save(font):
    data = io.BytesIO()
    font.save(data)
    return data.getvalue()


if __name__ == '__main__':
    main()
