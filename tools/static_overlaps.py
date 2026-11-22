"""Merge overlapping contours in a static TrueType font and verify the result."""
import copy

import pyclipper
from fontTools.pens.basePen import BasePen
from fontTools.ttLib.removeOverlaps import removeOverlaps

SCALE = 64  # Clipper works on integers.
STEPS = 24  # Line segments per curve when flattening.
EROSION = 1.5  # Font units; thinner rounding slivers are not differences.
OVERLAP_SIMPLE, OVERLAP_COMPOUND = 0x40, 0x0400


class FlattenPen(BasePen):
    def __init__(self, glyph_set):
        super().__init__(glyph_set)
        self.paths = []

    def _moveTo(self, pt):
        self.paths.append([pt])

    def _lineTo(self, pt):
        self.paths[-1].append(pt)

    def _qCurveToOne(self, a, b):
        p = self._getCurrentPoint()
        for step in range(1, STEPS+1):
            t = step/STEPS
            u = 1-t
            self.paths[-1].append((u*u*p[0]+2*u*t*a[0]+t*t*b[0], u*u*p[1]+2*u*t*a[1]+t*t*b[1]))


def polygons(glyph_set, name):
    pen = FlattenPen(glyph_set)
    glyph_set[name].draw(pen)
    return [[(round(x*SCALE), round(y*SCALE)) for x, y in path] for path in pen.paths if len(path) > 2]


def difference(before, after):
    """Area in square font units where two filled shapes differ by more than rounding."""
    if not before or not after:
        return 0 if before == after else float('inf')
    clipper = pyclipper.Pyclipper()
    clipper.AddPaths(before, pyclipper.PT_SUBJECT, True)
    clipper.AddPaths(after, pyclipper.PT_CLIP, True)
    changed = clipper.Execute(pyclipper.CT_XOR, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
    if not changed:
        return 0
    offset = pyclipper.PyclipperOffset()
    offset.AddPaths(changed, pyclipper.JT_MITER, pyclipper.ET_CLOSEDPOLYGON)
    return sum(abs(pyclipper.Area(path)) for path in offset.Execute(-EROSION*SCALE))/SCALE**2


def remove_overlaps(font):
    """Merge overlapping contours in place; return the glyphs left overlapping.

    skia-pathops occasionally drops a small region near a tangent join. Every
    rewritten glyph is therefore compared with its original filled shape using
    Clipper. A glyph that differs keeps its original contours and is flagged
    as overlapping instead.
    """
    glyf, hmtx, names = font['glyf'], font['hmtx'], font.getGlyphOrder()
    glyph_set = font.getGlyphSet()
    original = {name: copy.deepcopy(glyf[name]) for name in names}
    metrics = dict(hmtx.metrics)
    shapes = {name: polygons(glyph_set, name) for name in names}
    removeOverlaps(font)
    glyph_set = font.getGlyphSet()
    kept = []
    for name in names:
        if glyf[name] == original[name] or not difference(shapes[name], polygons(glyph_set, name)):
            continue
        glyph = glyf[name] = original[name]
        hmtx[name] = metrics[name]
        if glyph.isComposite():
            glyph.components[0].flags |= OVERLAP_COMPOUND
        else:
            glyph.flags[0] |= OVERLAP_SIMPLE
        kept.append(name)
    return kept
