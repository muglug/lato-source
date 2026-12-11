# Lato26: upstream Lato 3 with custom ss09

The active build is based on `latofonts/lato-source` commit `83bd714f5`
(Lato 3.100), the latest upstream commit fetched on November 17, 2026.
Default outlines, substitutions, and kerning come from upstream.

Enable stylistic set **ss09** to use our revised lowercase **l, a, and e**,
including accented and related forms. The set stands alone: it also carries
upstream’s other ss05 alternates and gives the same result whether or not
ss05 is enabled with it. Its barred capital **I** (`I.ss09`, with accented
forms and `IJ`) is upstream’s, with shorter bars. At Regular its bounding
box is 2.5 times as tall as it is wide, about IBM Plex Sans Regular’s
proportion (upstream’s is 2.29). Other weights follow Plex’s curve of bar
overhang per cap height across weights, scaled by the same factor. The stem,
sidebearings, kerning, and accents are unchanged; the advance width narrows by
the trimmed length (52 font units at Regular). Upstream’s italic
already uses ss08. Capital **J** retains its original uncapped outline. With
ss09 enabled, the `lJ` pair gains **60 font units** (0.03 em) and barred `lI`
gains **40 font units** (0.02 em) of spacing, across upright and italic
weights. In the upright, `l` followed by `a` (every ss09 form of each) gains
**30 font units** from Hairline to Regular, 15 at Bold and none at Black.
Other glyph advances remain unchanged. `fl` shapes as `f` +
`l.ss09` and `ffl` as `ff` + `l.ss09`; default ligatures and `ffi` remain
unchanged.

The upright ss09 `e` crossbar measures 188 units at Black, matching the
default `e`. Its lower edge rises 13 units at Black (6.5% of the previous
201-unit bar) and 8 at Bold. The lift tapers to zero at Regular.

Stylistic set **ss05** keeps upstream’s glyphs, including its longer-tailed
`l`. Only the spacing after that `l` changes: the same weight-dependent
allowance before punctuation as our own `l`, 60 font units before `J`, and
40 before the barred `I`.

Custom spacing applies only to pairs involving the custom alternates or
upstream’s tailed `l`.
The family retains the name **Lato26** to distinguish the modified release.

Carlito26 Light and Light Italic retain their original lowercase designs from
commit `70ca4aaee`; the later l/a/e revisions are removed, including related
forms. Their existing advance widths and layout tables are preserved.

## Lato26 Mono

A monospaced companion, generated from the Lato26 variable fonts: six weights,
Thin to Bold, upright and italic, in `build/Lato26-Mono/` and
`build/Lato26-Mono.zip`. Every spacing glyph is 1200 units wide (0.6 em).

```sh
.venv/bin/python tools/56_build_lato_mono.py --calibrate   # only after the model or the fitting changes
.venv/bin/python tools/56_build_lato_mono.py
.venv/bin/python tools/58_check_lato_mono.py
.venv/bin/python tools/57_proof_lato_mono.py   # sheets in output/lato-mono/
```

The recipe is measured, not guessed. `tools/55_measure_mono_references.py`
compares Roboto with Roboto Mono and IBM Plex Sans with IBM Plex Mono and
writes what their designers did to `sources/data/mono-references.json`; the
build reads only that file. Both families agree on the essentials:

- The cell is 0.6 em. The build keeps the heights of the selected Lato source outlines, with the descender adjustment described below.
- A glyph's mono width follows from how wide it is beside its family's other
  capitals, lowercase or figures. `M`, `W`, `m` and `w` lose about 30% of
  their width, `f` and `t` gain 50%.
- Stroke weights stay. The squeezed letters keep about 91% of their stems,
  and horizontal strokes do not change at all.
- `I`, `i`, `j` and `l` are redrawn with serif bars to fill the cell, `0` is
  marked to tell it from `O`, and full stops and colons are about 20% larger.

**Widening the form, not the strokes.** Scaling `M` to two thirds of its
width would thin its stems to two thirds; scaling `f` up by half would fatten
its stem by half and leave the crossbar as it was. Instead each glyph takes
its x coordinates from a heavier or lighter point on Lato's weight axis than
its y coordinates, and is then scaled to the target width. The build finds
that point per glyph by measuring the stroke thickness of the fitted outline
itself, until it matches the glyph at the weight asked for. Horizontal
strokes live in the y coordinates and are never touched. A Regular `M` takes
its x from about weight 710, a Regular `f` from about 320.

- Widened letters keep both strokes exactly. The stem of `f` and `t` is 53,
  96, 184, 232, 251 and 270 units from Thin to Bold in Lato26 at the weights
  the mono is fitted from (see Weight, below) and within a unit of that in
  the mono; their crossbars keep Lato26's y coordinates. So the proportion
  of crossbar to stem is Lato's at every weight.
- Squeezed letters give up a little stem, at the rate the references did: in
  Regular `H` keeps 94% and `M` 89%.
- A glyph made only of diagonals (`W`, `V`, `v`, `w`, `x`, `y`) takes both
  coordinates from the same heavier weight. It has no horizontal stroke to
  protect, and mixing two weights would pull the two edges of each diagonal
  out of parallel. Its heights are then levelled back to the weight asked for.
- Italics are fitted with the slant removed, about half the x-height, and
  put back. Accented letters reuse the fit of their base, so `é` contains
  exactly `e`.

**Three letters put right by hand.** Fitting alone left `f` and `s` feeling
unlike Lato's, and `a` had a weakness of its own at text sizes:

- `f`. Widening it by half, as the references do, drew its hook out flat.
  The hook is now the foot of the fitted `t` turned over, the curve Lato
  gives both letters, on the stem and crossbar that the fit had already
  given `f`. A mark over `f`, as in `ḟ`, goes up with the hook.
- `s`. Widening lays its spine flatter and the taller x-height deepens it,
  so across the stroke the spine came out about 6% heavier while the arcs,
  being level, kept Lato's weight exactly. The band the spine runs through
  is drawn in about its middle, and the counters either side take up the
  room, until spine and arcs stand in the proportion they have in Lato at
  that weight. The arcs do not move. `S` is hardly resized and needs none
  of this.
- `a`. In Lato26's ss09 `a` the stroke under the bowl is a fifth thinner
  than under the bowls of `g`, `o` and `d` (111 units at its thinnest in
  Regular, against 135 for `g`), and hinting thinned it further at text
  sizes. The bottom of its counter is raised 60% of the way to where the
  counter of `g` sits, to 127 units, tapering to nothing by the middle of
  the counter so the rest of the bowl is unchanged. The italic `a` already
  stands on a floor as thick as `g`'s and is left alone.

**Letters from Lato's own alternates.** The mono makes its choices from the
forms Lato already has, and re-encodes the characters to them:

- ss05's barred capital `I` and tailed `l`. The bars of `I` are widened and
  the foot of `l` copies the fitted `t` curve at each weight. The letters `l`, `i` and `j`
  gain a left-pointing bar. Those added bars are as heavy as the crossbars
  of Lato's own `f` and `t` at each weight, on stems that are not changed.
  Each begins as the crossbar of the fitted `t` does, with a rounded lower
  corner and a top edge that rises to the stem, and so does the cap bar of `J`.
  `i` also gets a foot, as in both references, and the hook of `j` is drawn
  out. Greek `Ι`, Cyrillic `І` and `Ї`, and `ŀ` take the same forms; a few
  phonetic letters built on a bare `l` stem, such as `ɬ`, keep it.
- The upturned hook of ss04's single-storey `g` supplies the longer tail of
  capital `J`, aligned to the baseline. The top bar extends only to the left and takes its thickness from capital `I`.
  The single-storey `g` itself is kept, in the mono's stylistic set.
- ss09's revised `a` and `e`, with everything built on them (`æ`, `œ`, `ə`,
  the accented and Cyrillic forms). The italic `a` has no ss09 form.
- The zero's dot is Lato's full stop, drawn tall; Lato has no zero alternate.

Lato's stylistic sets (ss01-ss09, `salt`, `aalt`) are not carried over, and
the glyphs only they reached are removed along with the plain forms the
defaults replaced and the ligatures: about 2,680 glyphs remain of 3,172, with
every character still encoded. Features that started from a plain form
(superiors, ordinals, capital forms of marks) start from the new default. The
mono has one stylistic set of its own: **ss01** gives Lato's single-storey
`g` and its plain `r`.

**Three forms after Google Sans Code.** Google Sans has a single-storey `g`
and a bare `r`; Google Sans Code gives both the forms of a typewriter face,
which tell letters apart at small sizes and fill the cell. Lato26 Mono
follows it in these, and turns its `9` over:

- `g` is Lato's own double-storey form, not the single-storey one that both
  Roboto Mono and Google Sans default to in their sans. Its loop is the
  first thing to close up at text sizes, so the gap between the storeys is
  drawn in to 85% of itself, which lifts the stroke over the loop. The
  other descenders are drawn down to Roboto Mono's depth, which would
  deepen the loop by a sixth; it reaches 88% as deep, 0.188 em, about where
  Lato has it (0.183 em) and half a pixel at 12 px above the deepest of the
  others. The loop is fitted to that room in the way a letter is fitted to
  a width: its heights are taken from another weight of Lato and scaled,
  until the strokes over and under it are as heavy as they were. So it
  keeps the round of Lato's loop, where stretching only its counter squared
  it off; its counter is 352 units deep in Regular, against 429 for the
  bowl's. The
  letter is then fitted 10% wider (0.51 em in Regular), which widens loop
  and bowl alike, and it is set in the middle of the
  cell. Its ear is Lato's own, in shape and in weight, turned up by 15
  degrees about its hidden end and set with its top level with the top of
  the bowl, so that it leaves the bowl a little lower on the shoulder and
  rises to where it ended before; lying level, it met the top of the bowl
  in a notch that filled in at text sizes. The
  italic `g`, which Lato builds another way, is left exactly as it is; `ǥ`
  takes the turned ear and keeps Lato's loop.
- `r` keeps the fitted outline described below and gains the bars of `i`: a
  bar at its head with the lead-in of the `t` crossbar, and a square foot.
  To the left they reach 55% as far as those of `i`, since the stem of `r`
  stands left of the middle; to the right the foot reaches as far. It is
  0.46 em wide in Regular, against 0.36 for the plain `r`, and the accented
  forms follow. Lato's plain `r` stays in ss01.
- `9` is the `6` turned over, as it is in Roboto Mono and Google Sans Code.
  Lato draws its `9` with a smaller bowl than its `6`: turned over, the two
  disagreed over 12-21% of their ink, and now stand within 0.003 em of one
  another. The old-style and fraction figures are turned the same way; the
  old-style `9` comes out 34 units deeper than Lato's.

**Matched to Roboto Mono outright.** Several things take Roboto Mono's own
measurements, weight by weight, instead of the general curves:

- Line metrics. Roboto Mono states an ascent of 1.048 em and a descent of
  0.271 em with no line gap, the same in `hhea`, OS/2 typo and OS/2 win and
  at every weight; Lato's are 0.987 and 0.213. Lato26 Mono states Roboto
  Mono's, so that it can stand in for Roboto Mono without lines moving: a
  line is as tall (1.319 em, against 1.2) and the baseline sits at the same
  place in it. Nothing is drawn differently for this. Underline and
  strikeout keep Lato's positions and weights.

- Weight. From Regular up, Lato is lighter than Roboto Mono at the same
  weight number: fitted from Lato 700, the Bold carried 93% of Roboto Mono
  Bold's ink on stems of 0.124 em against 0.136, and Medium and Semibold
  86-88%. So each of those weights is fitted from a heavier weight of Lato:
  Regular from 430, Medium from 656, Semibold from 714 and Bold from 780.
  `tools/56_build_lato_mono.py --calibrate` finds them, so that an average
  letter or figure carries exactly the ink of Roboto Mono's at the weight
  the font is sold as, and keeps them in `sources/data/mono-weights.json`.
  The italics are fitted from the same weights. The fonts still declare
  400, 500, 600 and 700, and "Lato26" below means Lato26 at the weight
  fitted from. Thin and Light are Lato's own 200 and 300, which carry 60%
  and 80% of Roboto Mono's ink at those numbers.
- How letters change width with weight. A glyph's width is settled in
  Regular, from Lato's own proportions, and from there it widens or narrows
  as the same letter of Roboto Mono does: about 6% wider in Bold on average,
  12% for `r`, `k`, `A` and `B`, and 5% narrower in Thin. Glyphs with no
  ASCII counterpart take the average for capitals, lowercase or figures.
  Without this every weight had Regular's widths, and a Bold `y` was 82% as
  wide as Roboto Mono's against 89% in Regular; it is now 89% in both.
- `H`, `M`, `N` and `U`, the capitals that stand on two stems and reach the
  edges of the box. Roboto Mono draws all four to one width (0.46 em in
  Regular) and the mono uses exactly that. Greek `Η`, `Μ`, `Ν` and Cyrillic
  `Н`, `М`, which are the same outlines, follow.
- `r`. Both references widen it, IBM Plex Mono far more than Roboto Mono;
  taking Roboto Mono's width (0.36 em in Regular, against 0.42 for the
  median of the two) leaves it nearer Lato's own. This is the plain `r` of
  ss01, and the body of the default `r` before its bars are added.
- `n`, `h` and `u`. Fitted from Lato's own proportions, `n` and `h` came
  out 4% wider than Roboto Mono's and `u` 6% wider; they take Roboto Mono's
  widths instead (0.435, 0.436 and 0.427 em in Regular).
- Descender depth. Lato's descenders reach 0.18 em below the baseline and
  look tight in a mono; Roboto Mono's reach 0.213 em, and Lato26 Mono's are
  drawn down to that. Everything below the baseline is stretched except the
  lowest band, one stroke thick, which only moves, so the foot of `g`, `j`
  and `y` keeps its weight. The loop of the default `g` stops short of
  that depth (see above); the single-storey `g` of ss01 reaches it.
- x-height. Roboto Mono's x-height is 0.743 of its cap height at every
  weight; Lato's is 0.707. Lato26 Mono's lowercase is raised to Roboto
  Mono's share of Lato's own cap height (1012 to 1063 units in Regular),
  while cap height and ascenders stay Lato's. A stroke's depth at the
  baseline stays put and a band at the x-height moves up whole, so feet,
  bars, arches and bowl tops keep their weight, and the body between is
  stretched. Dots and accents above the letter move up by half the rise.
- The height of `f`. Roboto Mono's `f` rises above its ascenders, to
  0.771 em in Regular, and Lato26 Mono's is raised to the same height.
  With the descenders, the x-height and the old-style `9`, these are the
  only heights that depart from Lato26.
- Horizontal balance. Every printable ASCII character is shifted so that
  the centre of mass of its ink falls where Roboto Mono's does, as far as
  the cell allows; accented letters move with their base. Only `&`, `K` and
  `R` in the heavier weights are stopped by the edge of the cell. The
  upright `g` and the `r` are the exceptions: Roboto Mono's have one storey
  and no bars, so it is the forms in ss01 that balance where they do.
- Left sides. `C`, `n`, `h` and `u` are not balanced but set with their
  left side where Roboto Mono's is. Lato's `C` is more open than Roboto
  Mono's, so balanced it stood 0.016 em to its right in Regular. The three
  whose widths are also Roboto Mono's now fill exactly the space its
  letters do. Lowercase `c` stays where its ink balances.
- The 32 ASCII punctuation marks and symbols. Each sits as high as Roboto
  Mono's, balanced left to right as above, and takes Roboto Mono's size
  wherever size is form: the span of a bracket, the reach of an asterisk, the length of a
  hyphen, the gap of an equals sign. Where a dimension is only the
  thickness of a stroke (the width of `|`, the height of `-` and `_`, a dot
  either way) it stays Lato's, and a resized shape keeps Lato's stroke
  weight, by the same choice of weights as above, now in both directions.
  Figures are left alone: apart from `1`, which keeps Lato's foot, they are
  already within about 4% of Roboto Mono's widths.

`tools/59_compare_roboto_mono.py` lays the result over Roboto Mono for every
printable ASCII character, unscaled, and reports how much of the ink the two
do not share. For Regular that is 0.20 on average and for Bold 0.18, against
0.35 and 0.30 before these steps; what remains is the shape of the letters,
not their placement or their weight. `g` and `r` now differ most, by design.

The italic keeps Lato's 7 degrees, and its `|` stays upright as in Lato
Italic. Roboto's sans and mono italics both lean
9.85 degrees on their stems (the files declare 12 and 10), so there is no
reduction there to copy; IBM Plex does stand its mono italic up, from 11.4
to 9.5 degrees. Both are recorded in the model.

Kerning and the `liga`/`dlig` ligatures are removed, mark attachment points
move with their bases, and the statics are hinted with the Lato26 recipe.
One thing is added to it. The gap between the two storeys of `g` is 0.07 em,
under a pixel below 15 px, and the autohinter can set the stroke under the
bowl and the stroke over the loop on neighbouring rows of pixels, leaving
one thick bar between the counters. The build looks for that in each hinted
upright from 12 to 20 px and, where it finds it, hints the font again with
an instruction that moves one of the two strokes a pixel away from the
other, into whichever counter has more rows. As `g` is drawn now no weight
needs it; the check tool fails if the storeys join at any of those sizes.
The top of `g` and its foot stay where the hinter puts those of every
letter: at these sizes it draws every descender down to one row of pixels,
so hinted, `g` ends level with `p`, `q` and `y` though its outline stops a
little short.

**Limits.** A squeezed letter needs strokes from a weight heavier than its
own, and from Semibold up that is heavier than Black. There x is taken from
Lato drawn on past its heaviest master, by up to half the distance between
its last two masters, for as long as the counters stay open; `@`, `%` and
`&` close too soon and stop at Black. Lato's `W` is a full em wide and loses
half of it: its strokes keep about 84% of their thickness in Regular and 80%
in Bold, and the stems of `M` 89% and 79%. That is why the family stops at
Bold. There is no variable mono font, and no slashed zero. Lato26's own
ss09 `l`, with its shorter tail, is not available in the mono.

`tools/58_check_lato_mono.py` verifies all of the above on the built fonts:
fixed pitch, ink inside the cell, unchanged heights, the stems and crossbars
quoted here, the widths and symbol positions taken from Roboto Mono, the
default forms and ss01, the loop of `g`, the bars of `r`, the `9` against
the `6`, shaping without kerning or ligatures, and mark placement.

To measure the references again, put `roboto-v20-latin-regular.ttf`,
`roboto-v20-latin-700.ttf`, `roboto-v20-latin-italic.ttf`,
`RobotoMono-wght.ttf`, `RobotoMono-Italic-wght.ttf` and the Light, Regular,
Bold and Italic OTFs of IBM Plex Sans and IBM Plex Mono in
`.cache/mono-references/`. Google Sans and Google Sans Code were compared by
eye and by the same measurements, but nothing in the model is taken from them.

## Build and check

```sh
.venv/bin/python tools/47_build_upstream_ss05.py
.venv/bin/python tools/48_check_upstream_ss05.py
python3 .github/scripts/refresh_specimen_fonts.py
```

To update only static TrueType hints and the desktop archive, preserving the
compiled outlines, run `.venv/bin/python tools/47_build_upstream_ss05.py --rehint-only`.
This also synchronizes the editable Glyphs export settings; variable fonts and
CFF OTFs are unchanged.
To rebuild the static TTFs and OTFs and the desktop archive from the existing
variable fonts, run `.venv/bin/python tools/47_build_upstream_ss05.py --statics-only`.

To carry the ss05 spacing and the ss09 alternates into the webapp's own Lato v3
WOFF2 files, run
`.venv/bin/python tools/54_build_webapp_fonts.py spacing|forms --webapp-fonts DIR --output DIR`.
`spacing` adds only the kerning after upstream's tailed `l`; `forms` also adds
the ss09 glyphs, substitutions, kerning, and mark anchors, then hints the file
again with the options that reproduce its existing hints. Everything else in
the webapp files is kept, and both stages check that.

Compare the original and current `lJ`/`lI` spacing (+60/+40 units) using
`.venv/bin/python tools/49_proof_ss05_j.py`.
The PNG and SVG previews in `output/ss05-j/` include text sizes and every
upright/italic weight. The spacing change is applied to the built fonts;
the previously previewed J cap is removed.

Compare the current static fonts with `../webapp/fonts/lato-3-hinted/` using
`.venv/bin/python tools/51_compare_webapp_cleartype.py`.
The viewer in `output/webapp-cleartype/index.html` includes ss05 screen samples
at 12–24 px and 100–200% display scales, plus hint-on/off pixel enlargements.
It reuses the repository's FreeType RGB renderer, not Windows DirectWrite;
cross-font differences include outlines and spacing as well as hinting.
This proof additionally requires Pillow, SciPy, and ReportLab.

For a second-renderer check, prepare a checkout of
[Smeartype](https://github.com/muglug/smeartype) with `npm ci && npm test`,
then run `.venv/bin/python tools/52_compare_smeartype.py --smeartype-dir PATH`.
It uses Smeartype's unchanged WASM rasterizer with a HarfBuzz ss05 layout
adapter, matching this proof's gamma 1.8 rather than Smeartype's default 2.2.
The 100% scale sheets, hint-on/off enlargements, and cross-renderer checks
are in `output/webapp-cleartype/smeartype/`.

For two-column shipping-build comparisons with both renderers, run
`.venv/bin/python tools/53_test_default_hinting.py`.
The driver compares only webapp v3 and our current build recipe
(ttfautohint 1.8.4.16, qsq stem fitting with Latin fallback).
It uses the existing built fonts without rehinting, verifies their hashes
are unchanged, and checks agreement between renderers.
View `output/hint-defaults/smeartype/index.html` or
`output/hint-defaults/native/index.html`; `output/hint-defaults/report.json`
records provenance, hashes, settings, validations, and coverage measurements.
The same prepared Smeartype checkout is required; use `--smeartype-dir PATH`
to override `.cache/smeartype`.

One default metric departs from upstream: the upright `b`, its accented forms,
`f_b`/`f_f_b`, and `p`'s accented forms take `p`'s advance at every master
(+1 unit at Black, +0.78 Bold, +0.54 Regular, 0 Hairline; outlines and kerning
unchanged). Renderers that snap each glyph to a whole pixel, such as TextEdit
and iOS, otherwise drop the l in "blog" a pixel closer to the b than in "plog"
at some sizes, for example 20 pt on Retina, where Black's b is 22.98 px wide.

A second departure is at the Black master only. iOS labels draw every glyph on
a whole pixel from 36 px per em up, each origin moved down from its ideal place.
At 15 pt on a 3x screen (45 px per em, 44.44 units to the pixel) a 1150-unit `b`
is 25.88 px wide, so the letter after a line-initial `b` or `p` sat 0.88 px to
the left and "bl" closed up beside "lo". The letters whose advance fell just
short of a pixel take the first advance that clears it:

| Letter | Upstream | Lato26 Black | Width at 45 px per em |
|---|---|---|---|
| `b`, `p` | 1150 | 1156 | 26.01 px |
| `d`, `q` | 1149 | 1156 | 26.01 px |
| `c` | 973 | 978 | 22.01 px |
| `z` | 932 | 934 | 21.02 px |
| `h`, `n`, `u` | 1140 | 1156 | 26.01 px |

`h`, `n` and `u` were not on the edge (25.65 px), and 16 units is a spacing
change, not a nudge: all of it goes to the right side bearing, which grows from
95 to 111 units on `h` and `n` and from 105 to 121 on `u`, while `m` keeps 95.
It is there for the rhythm. With `b`, `d`, `p` and `q` they now share one
advance, so a run such as "noun" steps 26, 26, 26 px, as it does in Lato 1
(whose common advance of 1160 units is 26.10 px), where it stepped 25, 26, 26.

Their accented forms that share the advance gain the same (`ccedilla`,
`zcaron`, `ddotbelow`, `ntilde`, `udieresis`, `hbar` and so on, and the glyphs
listed above for `b` and `p`); forms with an advance of their own, ligatures,
digraphs, other letters of the same width such as `eng`, and the Greek and
Cyrillic lookalikes do not. Outlines, left side bearings and kerning are
unchanged. The gain fades with the weight: about half of it at Heavy and none
from Bold down. Italic is unchanged.
`tools/ios-glass-title/snap_model.py` models that placement for any font, size
and line, and lists the line-initial letters nearest a pixel edge.

The build reads the pinned upstream and Lato26 design commits from Git history,
so use a full clone. Dependencies: fontTools, glyphsLib, fontmake, ufoLib2,
NumPy, openstep-plist, typing_extensions, Brotli, uharfbuzz, and
`ttfautohint-py==0.6.1` (native ttfautohint 1.8.4.16).

- `sources/Lato26-Upright.glyphs` and `Lato26-Italic.glyphs`: editable sources,
  with upstream defaults and the custom ss09 alternates at four masters.
- `sources/Lato3*2M.vfj`: pristine upstream FontLab sources.
- `build/Lato26-Desktop.zip`: nine weights, upright and italic, TTF and OTF.
- `build/Lato26-Variable.zip`: upright and italic variables, weight 100–900.
- `build/proofs/upstream-ss05-validation.json`: default-outline, shaping,
  alternate-outline, and kerning checks.

Static TTFs are freshly hinted for their compiled outlines; variable fonts are
unhinted. Static TTFs and OTFs merge the overlapping contours that the variable
fonts keep for interpolation, because ttfautohint reads overlaps as extra
stems: the waist of `8` clots, and gaps open where the arches of `h`, `m`, and
`u` meet their stems. `tools/static_overlaps.py` checks every merged glyph
against its original shape and keeps the original contours where skia-pathops
gets it wrong, currently a few tone-letter ligatures in Thin, Semibold, and
Bold. The static recipe uses default `qsq` stem fitting plus
`--fallback-script=latn`, without the former Windows compatibility zones.
Latin fallback gives unencoded alternates Latin reference stem widths;
without it, the Bold `e.ss09` crossbar becomes too thin at 18px.
The editable Glyphs export settings use the same recipe.
The published specimen ships these hinted static TTFs at all nine weights,
upright and italic, rather than the unhinted variable builds. Its refresh script
copies the compiled fonts unchanged and updates the font and CSS cache keys.
Intermediate CSS weights resolve to available static faces rather than interpolate.
Historical Bold-a point-index controls are not applied to the new
upstream default a. Legacy entry points 07, 08, 11, 32, and 33 route to this
active pipeline. The Lato 2.015 rebase files and the notes below are historical.

The sample site enables the custom forms explicitly:

```css
font-feature-settings: "ss09" 1;
```

The proof tools 49–53 and their saved output still enable ss05, which now shows
upstream’s forms rather than ours.

## Historical 3.100 project notes

The modified family is named **Lato26** in font menus, PostScript names, source
metadata, and exported filenames. The metric-compatible Light derivative is
separate as **Carlito26**. Original designer, copyright, and license notices are
retained below and inside the fonts.

- Version 3.100.dev2; Latin+Cyrillic+Greek+IPA opensource
- Created by: tyPoland Lukasz Dziedzic
- Designed by: Łukasz Dziedzic with Adam Twardoch and Botio Nikoltchev
- Creation year: 2020
- Copyright (c) 2010-2020 by tyPoland Lukasz Dziedzic with Reserved Font Name “Lato”. Licensed under the Licensed under the [SIL Open Font License, Version 1.1](./LICENSE.txt).
- Lato is a trademark of tyPoland Lukasz Dziedzic.
- Website URL: http://www.latofonts.com/

Lato is a sanserif typeface family designed in the Summer 2010 and extended in the Summer 2013 by Warsaw-based designer Lukasz Dziedzic ("Lato" means "Summer" in Polish). It tries to carefully balance some potentially conflicting priorities: it should seem quite "transparent" when used in body text but would display some original traits when used in larger sizes. The classical proportions, particularly visible in the uppercase, give the letterforms familiar harmony and elegance. At the same time, its sleek sanserif look makes evident the fact that Lato was designed in the 2010s, even though it does not follow any current trend. The semi-rounded details of the letters give Lato a feeling of warmth, while the strong structure provides stability and seriousness. In 2013-2014, the family was greatly extended (with the help of Adam Twardoch and Botio Nikoltchev) to cover 3000+ glyphs over nine weights with italics. It now supports 100+ Latin-based languages, 50+ Cyrillic-based languages as well as Greek and IPA phonetics. The Lato fonts are available free of charge under the SIL Open Font License from https://www.latofonts.com/

## Contact

To contact the Lato team, create a Github account and open a [Github issue](https://github.com/latofonts/lato-source/issues) on this repository.

## Building

1. Download or clone this repo
2. Download and install most recent [FontLab 7](https://download.fontlab.com/)
3. Install Python 3
4. Run:

```
python3 -m pip install --user --upgrade git+https://github.com/fonttools/fonttools/@feaLib-STAT#egg=fonttools[interpolatable,lxml,plot,symfont,type1,ufo,unicode,woff] git+https://github.com/googlefonts/fontmake afdko psautohint
```

5. Go to the [`tools`](tools) folder
6. Run FontLab 7
7. In FontLab 7, open the [`01_export_fontlab_lato.vfpy`](tools/01_export_fontlab_lato.vfpy) script. Wait until it exports the fonts as DesignSpace + UFO and quits
8. In Terminal, go to the [`tools`](tools) folder and run:

```
python3 03_build_lato_fontmake.py
```

## Technical details

### Ligature repair and variable fonts

The upright TTF exports contained empty GSUB tables, and all CFF OTF exports
lacked GSUB. The `fi` outlines existed, but ordinary `fi` text never selected
them. `31_restore_substitutions.py --snapshot PATH` restores the source's
substitution features (including `fi`, `ffi`, localized forms and stylistic
sets). Existing working italic TTF features are retained. The repair copies
every other binary table unchanged, preserving outlines, metrics, kerning and
the corrected native hints. The static Regular Glyphs source also has the
restored features. Normal outline rebuilds now retain this repair.

The later connected-ligature restoration replaces the dotted 3.100 `fi` and
`ffi` with the actual Lato 2.015 designs in all 18 Lato26 styles, TTF and OTF.
It also restores their ogonek, dot-below, tilde-below and stroked-i forms.
Advances and kerning remain unchanged. Static TTFs retain the exact reference
quadratic outlines; only these ten glyph programs per style are regenerated
against the existing hint tables. All unrelated outlines and hints are retained.

`sources/data/connected-ligatures.json` stores the reference outlines and hashes,
plus compatible cubic paths at all nine weights. The active VFJ endpoints and
Glyphs sources carry these designs; sparse intermediate Glyphs layers retain
the other five named weights. `35_restore_connected_ligatures.py --sources
--fonts` repeats the restoration without requiring the installed reference
fonts. Import a fresh reference only with `--reference-dir PATH`.
`36_check_connected_ligatures.py --snapshot PATH` verifies the exact static
outlines, unchanged spacing and unrelated glyphs, and native rendering at
8-50, 64 and 72 px. The snapshot must contain the prior repo-relative paths.

`32_build_variable_fonts.py` exports `build/Lato26-Variable/Lato26-Variable.ttf`
and `Lato26-VariableItalic.ttf`, also packaged as `build/Lato26-Variable.zip`.
They use the **Lato26 Variable** family name to coexist with the static fonts.
Each has a continuous `wght` axis from 100 to 900, default 400, and nine named
weights. The current four-master Glyphs sources and sparse ligature layers supply the outlines, including
the revised `a`, narrower `l`, and upright-only `e` refinements. Four legacy
zigzag accents use the existing compatible master outlines during export.

The exporter compensates for conversion/sidebearing differences in the revised
`l` pairs. At the four masters, their outline-edge gaps match the static TTFs
within half a font unit; common pairs at intervening named weights stay within
3 units of the 2,000-unit em. The variable files are **unhinted**. The static
TTFs retain the Lato 2.015-based native hinting and Bold `a` join correction;
those point-specific programs cannot simply be copied to the variable outlines.

Line metrics are explicitly pinned to published Lato 2.015 in the editable
Glyphs sources and variable export checks: `hhea` 1974/-426/0, Windows
1974/426, and typographic 1610/-390/400 with `USE_TYPO_METRICS` disabled.
The first variable export used an inferred 2010/-390 split, moving the
baseline down by 36 units (0.288 px at 16 px) despite the same 2400-unit line
height. `37_fix_vertical_metrics.py --snapshot PATH` corrects those metadata
tables without changing outlines, spacing, variation data, or hinting.

Variable export additionally requires `fontmake`, `ufo2ft`, `ufoLib2`, and
`typing_extensions`. Run `33_check_variable_and_ligatures.py` to check shaping,
spacing and native rendering throughout the weight range. Run
`34_render_variable_ligature_proof.py --snapshot PATH` with the repair snapshot
to regenerate `output/pdf/Lato26-Variable-Ligatures.pdf`.
Its eight pages compare old/new ligatures, intermediate variable weights,
all related forms against 2.015, and native hinted screen sizes.

### October 2026 lowercase revision

The active upright and italic VFJ sources and all shipped Lato26/Carlito26 exports
include a right-facing `j` tail on `l`, its `ss05` alternate, accents, modifiers,
and `fl`/`ffl` ligatures. The italic bowl uses the narrowing and shear measured
from upright/italic `t`. Lato26 spacing accommodates the tail; Carlito26 retains
every existing advance width and its layout tables.

The enlarged double-storey `a` bowl and lowered `e` bar in
`build/Lato3Upr2M/ds-ufo/masters/Lato26-Regular.glyphs` are propagated through
applicable accents, Cyrillic counterparts, `ae`/`oe`, turned/reversed forms,
and smaller letterforms. Full-size italic `a` retains its distinct single-storey
design. Descending phonetic hooks and the connected `ls`/`lz` terminals retain
their characteristic forms. The dated `sources/240102` snapshots are archival.

Rebuild the existing exports from the revised sources with:

```sh
python tools/07_build_revised_lato.py
python tools/08_refresh_carlito_outlines.py
python tools/09_check_lowercase_revision.py
```

These tools require `fonttools`, `glyphsLib`, `numpy`, `openstep-plist`,
`skia-pathops`, `matplotlib`, and `Pillow` with RAQM shaping support. The Carlito refresh uses the existing Carlito
fonts and per-glyph reports as its metric reference, so it does not require the
original Calibri installation. The original interpolation weight is recovered
from the unchanged master advances and recorded in
`sources/data/lowercase-revision.json`.

`06_update_lato_outlines.py` records the one-time source transformation; it
requires the pre-revision VFJs and Regular TTF and refuses to apply twice.
The rebuild preserves the saved Regular `a` quadratics. The later four-master
`e` revision supersedes the earlier quadratic `e` override. Cubic source
edits use compatible subdivisions; stale hints referencing changed point
indexes are removed before the final desktop TrueType hinting pass.
Existing unrelated outlines and layout tables are kept.
Vector PDF proofs are in `output/pdf/`; validation reports are in `build/proofs/`. The checker accepts
`--baseline-dir PATH` to additionally verify unrelated outlines, layout,
metrics, and the authored Glyphs paths against a saved pre-revision build.

The follow-up revision aligns both edges of the `a` bowl in `ae` with the
lowered `e` crossbar, including accented and turned forms. The first spacing
pass offset most of the added `l` advance before round and diagonal left sides.
For `le` and accented forms it restored a quarter of the removed space through
Regular, and half from Bold onward. The later bowl-allowance pass below reduces
that compensation further so the wider `l` retains room for its bowl.
The `lo` and `lc` gaps now match `le`, including `fl`/`ffl` ligatures and accented
forms, with a small correction for the different left edges of `e`, `o`, and `c`.
The later optical-spacing review adds 20 units before `a`, 8 before `w`, and
14 before `y` after the revised `l` forms. These are constant across weights
and styles (1.0%, 0.4%, and 0.7% of the 2,000-unit em), with related accented
forms receiving the same additions.
This weight-dependent kerning curve is recorded in the spacing JSON and applied
by the rebuild tools. Tighter bowls, hooks, and
accents receive individual clearance exceptions. Doubled `ll` pairs tighten by
about 30 upright / 33 italic font units, with clearance exceptions for marks
and hooks. Other vertical-left pairs retain the spacing needed by the new tail.
The same treatment covers accented `l`,
`ss05`, and `fl`/`ffl` forms; Carlito26 already retains its original advances.

`10_refine_ae_and_l_spacing.py` records this one-time follow-up. The resulting
`sources/data/lowercase-spacing.json` is used automatically by the normal
rebuild. Native VFJ and Glyphs kerning is updated as well. Exported fonts add
one kerning lookup while retaining all original positioning lookups.
`13_match_lo_spacing.py` records the one-time `lo` alignment; the spacing
configuration and normal rebuild preserve it thereafter.
`14_refine_optical_spacing.py` records the later `lc` match and restrained
`la`/`lw`/`ly` additions. Rebuild and export Glyphs normally afterward.

The Fira Sans lowercase-l/capital-I review led to a bowl-allowance pass,
followed by a per-shape rhythm refinement. The first pass was too generous
for upright `lo` and `ly`. The current pass compares both multiscale ink
interaction (`lX / IX`) and the gap halfway up the x-height, using Fira as a
reference for shape relationships while retaining Lato's widths and incoming
spacing (`ol`, for example). It does not force every pair to a Fira target.

Changes from the first allowance pass, in native 2,000 UPM units:

| Style / pair | Hairline | Regular | Bold | Black |
| --- | ---: | ---: | ---: | ---: |
| Upright la | -30 | -55 | -10 | -5 |
| Upright lc/le/lo | -45 | -55 | -25 | -10 |
| Upright ld/lq | -5 | -20 | +30 | +45 |
| Upright ls | -10 | -50 | 0 | 0 |
| Upright lv | -50 | -60 | -25 | -5 |
| Upright lw | -35 | -40 | -5 | 0 |
| Upright lx | 0 | -20 | 0 | 0 |
| Upright ly | -60 | -75 | -35 | -15 |
| Italic la | 0 | 0 | +20 | +30 |
| Italic lc/le/lo | -20 | -25 | -5 | 0 |
| Italic ld/lq | 0 | 0 | +35 | +50 |
| Italic ls | 0 | -15 | 0 | 0 |
| Italic lv | -25 | -25 | +15 | +25 |
| Italic lw | -10 | -15 | +20 | +30 |
| Italic lx | -25 | -35 | -12 | 0 |
| Italic ly | 0 | 0 | +20 | +30 |

Intervening weights interpolate between these four Glyphs master positions.
Before the smaller-bowl edit below, Regular upright `la/lc/le/lo/lw/ly`
kerned at -46/-75/-74/-75/-61/-90.
`lc` and `lo` retain the `le` outline-edge gap. The earlier +20/+8/+14
`a/w/y` preferences remain inside these totals. Related accents, ligatures
such as `ae`, and alternates follow their base, preserving clearance
exceptions. Distinct turned/reversed shapes and `lg` are left alone where
the evidence does not support the same adjustment.

That spacing-only refinement kept the allowance at or above zero. It left
vertical-left pairs, `lh/lk/ll`, capital-I pairs, `fl/ffl`, and Carlito26
unchanged, preserving all outlines, advances, and corrected hint bytes.

`26_refine_l_rhythm.py` records this one-time refinement of the VFJ sources and
spacing JSON. The current per-glyph tables are in `bowl_allowance.additions`;
`initial_budgets` documents the superseded blanket pass, and
`rhythm_refinement` records the signed changes and method.

`23_restore_l_bowl_spacing.py` records the one-time VFJ migration. Its
`--refresh-only` mode updates built TTF/OTF positioning without rebuilding
outlines or hints, refreshes the static Regular Glyphs kerning, and packages
the desktop archive. Run `11_export_editable_glyphs.py` afterward for the two
four-master editable sources. Normal outline rebuilds also use this policy.
`24_check_l_bowl_spacing.py --snapshot PATH` compares every revision pair and
all other font tables against a saved before-build, checks shaping and source
preservation, and verifies the packaged fonts. Its report records the current
font hashes separately from the earlier hint-validation reports.

The subsequent authored Regular `l` edit reduces its advance from 591.3 to
537 units and narrows and lowers the bowl. `27_propagate_smaller_l.py`
transfers those exact control-point changes across upright weights. Shared
inner/outer movement stays constant; differential movement scales with stem
thickness, preserving thin strokes. Italics use the existing `t`-derived
narrowing/shear. The change covers 35 related forms per style, including
accents, alternates, small forms and ligatures. Carlito26 keeps all advances.

The special outgoing pairs retain their preceding horizontal outline-edge
gaps, including `lc/le/lo`, `la`, `lw`, `ly`, and `ll`. Kerning compensates for
the reduced advance and bowl extent, including actual TTF/OTF conversion
rounding. Ordinary vertical-left pairs such as `lh`, `li`, and `lj` keep
their kerning and use the narrower advance. The correction and old metrics
are recorded in `lowercase-spacing.json`; the authored edit and propagation
method are in `smaller-l.json`.

After the one-time migration, `27_propagate_smaller_l.py --snapshot PATH
--build` rebuilds only these forms. `--glyphs` merges their geometry and
kerning into the editable files while preserving the authored Regular layer
and all unrelated glyph data. Use this merge mode for the current sources;
a full `11_export_editable_glyphs.py` export replaces unrelated editor data.
`08_refresh_carlito_outlines.py --only-smaller-l` updates the matching Carlito
forms. `28_check_smaller_l.py --snapshot PATH` verifies the exact authored
layer, unchanged unrelated outlines/hints/layout, special-pair gaps within
half a unit, native hint execution, and packaged fonts. Only revised `l`
instructions are regenerated; the corrected Bold `a` instructions are intact.

The later `Lato26-Upright-modified-e.glyphs` edit refines the inner curve in
all four upright `e` masters and raises the crossbar in Bold and Black.
`29_import_e_shape.py` imports those exact masters and propagates them to 54
upright forms, including accents, small/turned forms, Cyrillic `е`, `ae`, and
`oe`. The `ae` bowl joins follow the bar. Italic fonts and sources are unchanged;
advances and kerning retain their preceding values.

`sources/data/e-shape-revision.json` retains the authored layers and the
Regular/Bold intermediate layers. Hairline and Black are also updated in VFJ.
The source reader and Glyphs exporter interpolate this four-master progression
for the affected forms. Regular `a` still uses its exact quadratic override;
Regular `e` now uses the authored cubic master and the normal TTF conversion.
Use `29_import_e_shape.py --build`, `08_refresh_carlito_outlines.py --only-e-shape`,
and `29_import_e_shape.py --glyphs --snapshot PATH` for repeatable exports.
`30_check_e_shape.py --snapshot PATH` checks the authored masters, related
joins, unchanged italic bytes, unrelated hints, advances, kerning, native
hint execution, and packaged fonts. The main PDF includes two focused upright
`e` pages after the spacing review.

`15_audit_optical_spacing.py --before-build PATH --reference-dir /Library/Fonts` measures every `la`-`lz`
pair at all 18 weights/styles against the saved build before that adjustment.
It uses unhinted masks at approximately 256 pixels per x-height. The audit uses
Gaussian blur at 6%, 12%, and 24% of x-height, measures the
overlap of the two ink fields between baseline and x-height, and normalizes
each scale to current `le` in the same font. The reported index is the
geometric mean of those three ratios. This approach is related to
[HalfKern's blurred-envelope audit](https://github.com/behdad/halfkern).
The implementation additionally requires `scipy`.

The index measures ink interaction, not an objectively optimal spacing or
reading performance. The report also measures original Lato 2.015 relative
to its own `le`, and samples horizontal contour clearance across the lower
third of the bowl. Both before/after Lato26 columns use current `le` as their
reference. It preserves all three scale ratios and checks selected Regular
pairs at double raster resolution. The 18 alphabet pages compare the previous
Lato26 build with the current one, covering all 468 pairs without fl ligatures.
Results are in `build/proofs/optical-spacing.json` and `.csv`; generated blur
images in `build/proofs/optical-blur/` are inputs to the PDF renderer.

`21_compare_fira_spacing.py` compares `la`-`lz` against the official
[Fira Sans 4.301 normal-width TTFs](https://github.com/bBoxType/FiraSans/tree/f54eeb3124c63fe9b5bcd36d09d1cd46788cd15e/Fira_Sans_4_3/Fonts/Fira_Sans_TTF_4301/Normal).
Place the reference fonts in `.cache/fira-sans-4.301/`, or supply
`--reference-dir PATH`. Weights match by nominal class: Lato26 Hairline/Thin
use Fira Thin/UltraLight, and Heavy/Black use Fira ExtraBold/Heavy.
The audit checks shaping, measures normalized kerning and horizontal edge
gaps, and applies the same three-scale blur heuristic to explicitly unhinted
coverage at equal x-height. It writes 936 measurements and resolution checks
to `build/proofs/fira-spacing-comparison.json` and `.csv`, plus the 20-page
vector comparison `output/pdf/Lato26-FiraSans-Spacing.pdf`. This is an audit;
it does not change the fonts. Use `--reuse-report` to redraw the PDF from
verified, unchanged font files without repeating the raster audit.

`22_compare_capital_i_spacing.py` extends that comparison to `Ia`-`Iz`, reusing
the lowercase measurements only when all font hashes still match. It writes
`fira-capital-i-comparison.json` and `.csv` alongside the earlier report, plus
`output/pdf/Lato26-FiraSans-Capital-I-Spacing.pdf`, with both left letters shown
side by side. Capital-I blur ratios use `Ie` as their own reference and also
record a common `le` reference. Direct overlap summation avoids FFT cancellation
when light capital-I pairs have very little interaction at the narrowest blur
scale. A zero overlap is allowed when the truncated blur fields do not meet.

`25_compare_rhythm.py --before-snapshot PATH` adds the `ly/Iy` and
`IoloIolo` comparison, including mid-height gaps and common-reference ink
interaction. With a snapshot containing the preceding report and fonts, its
three-page PDF also shows the direct before/after change and the current
`lj/Ij`, `li/Ii`, and `lh/Ih` relationships. It verifies the saved
font hashes and checks pair gaps against the shaped whole string.

### Editable Glyphs sources and proofs

`sources/Lato26-Upright.glyphs` and `sources/Lato26-Italic.glyphs` contain the
active collection in Glyphs 3 format: 3,055 upright / 3,053 italic glyphs and
nine instances per file.
Hairline and Black masters retain the source outlines; Regular and Bold
masters encode the kerning curve and the separate `e` edits. Components, anchors, kerning groups,
and OpenType feature definitions remain editable. A few legacy glyphs with
incompatible source topology use their compatible exported TTF contours;
their names are recorded in each file's user data. The separate static Regular
Glyphs file retains the authored `a` quadratics and current `e` cubics.

Merge this authored revision into the editable sources with the `--glyphs`
mode described above. Use `python tools/11_export_editable_glyphs.py` only
when a full replacement export is intended. Generate the vector
proof packet with `python tools/12_render_proofs.py --baseline-dir PATH
--previous-build PATH`; the two paths refer to saved original and previous
build directories. The output is `output/pdf/Lato26-Proofs.pdf`. Glyphs are
shaped with HarfBuzz and drawn as vector outlines, preserving kerning,
ligatures, and mark placement at any zoom level. PDF generation additionally
requires `reportlab` and a HarfBuzz shared library (including the one bundled
with Pillow). Use `--format png` for optional PNG proofs at twice their
original width and height.
The PDF includes the three overview/detail pages followed by one comparison
page for each of the 18 weight/style combinations. These pages show `la`
through `lz` in original Lato and current Lato26, with PDF bookmarks by style.
When an optical audit is present, each pair also shows its current blur
index, followed by a method/results page and two before/after blur pages.
For those pages, pass the same `--previous-build` path used for the audit.

### ClearType-style screen mockup

`tools/16_render_cleartype_mockup.py` creates a labelled RGB subpixel
approximation from the current TTF files: native-pixel PNGs and a local viewer
in `output/cleartype/`, plus `output/pdf/Lato26-ClearType-Mockup.pdf`.
It covers all nine upright/italic weights and display scales of 100%, 125%,
150%, and 200%, with enlarged RGB/grayscale comparisons.

This uses HarfBuzz positioning, FreeType rasterization with embedded native
hint instructions, a five-tap RGB filter, and blending gamma 1.8. It is not
a Windows 11 or Microsoft DirectWrite capture. The rasterizer does not apply
its own auto-hinter; it executes the desktop fonts' embedded hint bytecode.
Inspect native-pixel PNGs for screen judgments; PDF scaling resamples pixels.
Renderer settings, font hashes and validation are saved beside the images.
Pass `--before-hint-build PATH` with the previous Lato26 build to append a
before/after hinting comparison. `--bowl-before-build PATH` optionally supplies
the earlier build exhibiting the thick Bold `a`. Add `--reference-dir PATH
--original-hint-build PATH` for a three-way comparison with released Lato
2.015 and the repository's original 3.100 hint set.
`--join-before-build PATH` adds a focused 12-24 px join comparison and all
34 affected Bold forms at 14 and 16 px.

### Desktop TrueType hinting

Lato26 and Carlito26 use **ttfautohint 1.3**, the engine used by released Lato
2.015. The repository's 3.100 hinting is replaced throughout the desktop TTFs.
The chosen recipe reproduces every original glyph program and the `fpgm`,
`prep`, and `cvt ` tables byte-for-byte in all 18 user-supplied 2.015 fonts.
Current Lato26 instructions are regenerated for its own point topology,
including our revised glyphs; outline differences can still affect pixels.

Install the pinned macOS executable (Intel, runs under Rosetta on Apple
Silicon) into the ignored local cache with:

```sh
python tools/install_ttfautohint_13.py
python tools/17_hint_desktop_fonts.py
```

The installer verifies SHA-256 hashes of the official FreeType/SourceForge
[1.3 release archive](https://sourceforge.net/projects/freetype/files/ttfautohint/1.3/)
and executable. Use `--archive PATH` for an existing download. On other
platforms, build the same release and set `TTFAUTOHINT_13` to the executable;
the build refuses other engine versions. The executable is not bundled in
the desktop font ZIP. See the upstream release for the engine's licensing.

The recipe uses strong stem widths in grayscale, GDI ClearType and DirectWrite
modes (`-w gGD`), x-height increase limit 14 (`-x 14`), Windows clipping zones
(`-W`), and Latin fallback (`-f latn`). Hints are optimized for 8-50 ppem and
enabled through 200 ppem. The engine preserves naming (`-n`) and records its
settings in a `TTFA` table (`-t`). Outline coordinates, components, advance
widths, kerning, shaping and names are preserved by the hinting pass.

Bold upright `a` excludes overlapping contour cut edges and the short bowl
closure from stem detection. This prevents its bowl top from becoming about
2.23 pixels thick at 16 ppem in the earlier autohint build. With the 2.015
recipe and this control, the separation is 1.30 pixels, close to the outline's
1.21 pixels. Matching accented and Cyrillic forms share the correction.
No outline points are moved by these controls. The italic single-storey `a`
outline remains unchanged; its hints now use the released 2.015 recipe too.

After autohinting, a short TrueType instruction sequence links the upper end
of the Bold `a` stem to the upper arch, retaining at least their original
16-unit overlap. It moves only the two stem-end points in the rasterized
outline when needed; the source outline, bowl thickness, curve and accent
positions stay unchanged. This closes the seam exposed by the bowl control
at small sizes: the 14 px gap of 0.95 px becomes a 0.11 px overlap, while the
bowl-top thickness remains 1.30 px. All 34 matching forms receive the link.

`tools/20_check_bold_a_joins.py --before-build PATH` compares against the
preceding disconnected-join build. It checks all 34 forms at every integer
size from 6-201 ppem, quarter-pixel sizes from 8-50 ppem, and 256 ppem in
grayscale, monochrome and LCD modes. All 32,946 cases require connected
joins and exactly unchanged hinted bowl/curve/accent coordinates. The report
is `build/proofs/bold-a-join-validation.json`; it also checks idempotence.

`tools/19_check_lato_2015_hinting.py --reference-dir /Library/Fonts` verifies
the reference recipe exactly, records 16 px vertical bounds, and checks the
Bold bowl-top separation. Its report is
`build/proofs/lato-2015-hint-validation.json`.
`tools/18_check_truetype_hints.py --before-build PATH` verifies unchanged
geometry and layout, native grayscale/LCD bytecode execution, and idempotence.
Coverage and engine settings are recorded in `build/proofs/truetype-hinting.json`.

Hinting is applied after interpolation, not to the compatible source masters.
OTF/CFF exports are unaffected by this TrueType-only pass. Glyphs instances
use `--stem-width-mode=sss` (`-a sss`), the current spelling of strong widths
in all three render modes, to avoid the newer engine's `-w gGD` warning.
Their exports use Glyphs' own engine
and do not apply our Bold bowl control or final join instructions. Use the repository build for the
pinned 2.015 recipe and shipped results. Editable source outlines are unchanged.

### Selective building

With `python3 03_build_lato_fontmake.py -h` you can check additional build options. For example, `python3 03_build_lato_fontmake.py ttf` will only build static TTFs.

### Mark attachment

In this version, dynamic mark attachment (`mark` and `mkmk` is limited to combining marks, and to Latin and Cyrillic base glyphs that don’t have precomposed marks). In FontLab, in Glyph panel, OT Glyph Definition Class for those base glyphs is set to Simple, which translates to the `otsimp` virtual tag. The marks are set as Mark, which translates to the `otmark` virtual tag. The FEA code has a portion between `#> vtags` and `#< vtags` which includes the virtual tags as FEA classes. Then the portion:

```
table GDEF {
    GlyphClassDef @otsimp, @otliga, @otmark, [];
} GDEF;
```

ensures that `fontmake` only builds anchor-based mark attachment (`mark` and `mkmk` for the `@otsimp` base glyphs and `@otmark` marks).

## Changelog

### Version 3.100.dev2 (2020-08-16)

- The [`sources`](sources) are now [FontLab 7](https://www.fontlab.com/7) VFJ, with 2 masters (Hairline, Black) in 2 fonts (Upright, Italic)
- Added a few more `.ss05` glyphs
- Redesigned the `_i` ligatures to have a dot, and moved them to `liga`
- Added the `ss06` feature for Serbian localized glyphs
- Renamed glyphs in source to use `.glyphs`-compatible names
- Added scripted build system (see Building)
- Improved anchors for `mark` & `mkmk`, limiting them to non-accented Latin and Cyrillic base letters, and to combining marks.
- Added `table STAT` definition in FEA — note: for this reason, the features don’t compile in FontLab.
- **TODO** Automate `STAT` building either via statmake or FEA. Right now it’s done via FEA but it’s stupid since the statics get the STAT for the VF. Perhaps just remove STAT from the statics in a postprocessing step

### Version 3.002.dev1 (2019-10-14)

- Added the sources in FontLab VI VFC & VFJ format (`20-VFC-2M-designsource` folder has 2 masters, `30-VFC-3M-production` has 3 masters, needed for VF export)
- Renamed glyphs for more consistent experience
- Updated OpenType feature definitions
- Moved ligatures that involve `i` and `j` to `dlig` feature (by popular demand)
- Added accented “legible” `.ss05` forms

### Version 3.001.dev0 (2018-09-28)

- **Note: This is work in progress**
- Published the sources in FontLab Studio 5 VFB format
- Updated the design of the `Bsmall` glyph in Italic
- Updated the design of the `fourfifths` glyph
- Updated the design of the `aturned` glyph in Upright
- Updated the design of the `Ismall` glyph
- Added the glyphs `I.ss05` and `l.ss05` and the associated `ss05` “legible forms” feature

### Version 2.015 (2015-08-06)

- Initial implementation of mark positioning (should work for most glyphs)
- Autohinted using ttfautohint 1.3.

### Version 2.015 (2015-08-06)

- Initial implementation of mark positioning (should work for most glyphs)
- Autohinted using ttfautohint 1.3.

### Version 2.010 (2014-09-01)

- Improved some contour bugs and diacritics positioning.
- Improved outline quality.
- Revised OTL features so that they work in browsers (ot-sanitise).
- Autohinted using ttfautohint 1.1.
- Interpolated the Medium weight differently so it provides more visual - difference from Regular.

### Version 2.007 (2014-02-27)

- Greatly expanded character set, revised metrics, four additional weights.

### Version 1.104 (2011-11-08)

- Merged the distribution again
- Autohinted with updated ttfautohint 0.4 (which no longer causes Adobe and iOS problems) except the Hai and Lig weights which are hinted in FLS 5.1.

### Version 1.102 (2011-10-28)

- Added OpenType Layout features
- Split between desktop and web versions
- Desktop version: all weights autohinted with FontLab Studio
- Web version autohinted with ttfautohint 0.4 except the Hai and Lig weights

### Version 1.101 (2011-09-30)

- Fixed OS/2 table Unicode and codepage entries

### Version 1.100 (2011-09-12)

- Added Polish diacritics to the character set
- Weights Hai and Lig autohinted with FontLab Studio
- Other weights autohinted with ttfautohint 0.3

### Version 1.011 (2010-12-29)

- Added the soft hyphen glyph

### Version 1.010 (2010-12-13)

- Initial version released under SIL Open Font License
- Western character set
