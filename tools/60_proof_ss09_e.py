"""Build an 18px Chrome comparison from the shipping upright static TTFs."""
from base64 import b64encode
from io import BytesIO
from pathlib import Path
from subprocess import check_output

from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/ss09-e'
WEIGHTS = ('Regular', 'Medium', 'Semibold', 'Bold', 'Heavy', 'Black')
PERCENTAGES = (0, 5, 10, 20, 30)
BASELINE = 'c21ad05d084581a3e308313b9096f0539abdb7f3'
BLACK_BAR = 201
WORD = 'eerie'
TEXT = 'e  ·  eerie  ·  level'


def raise_underside(glyph, loss):
    points = glyph.coordinates
    # The long leftward horizontal segment forms the underside of the bar.
    end, = [i for i in range(1, glyph.endPtsOfContours[0] + 1)
            if points[i - 1][1] == points[i][1] and points[i - 1][0] - points[i][0] > 500]
    bottom = points[end][1]
    # Preserve the outer corner, tapering the lift into its vertical tangent.
    start = end - 1
    while points[start][0] < max(x for x, _ in points):
        start -= 1
    top = points[start - 1][1]
    for i in range(start, end + 1):
        x, y = points[i]
        points[i] = x, y + round(loss * (top - y) / (top - bottom))
    # Carry the tangent of the bowl through the raised left join.
    x, y = points[end]
    cx, cy = points[end + 1]
    points[end] = round(x - loss * (cx - x) / (bottom - cy)), y


def font_face(name, weight, loss):
    path = f'build/Lato26-Desktop/Lato26/TTF/Lato26-{name}.ttf'
    if loss == 'selected':
        font = TTFont(ROOT / path)
    else:
        font = TTFont(BytesIO(check_output(['git', 'show', f'{BASELINE}:{path}'], cwd=ROOT)))
    opts = subset.Options()
    opts.drop_tables.append("TTFA")
    opts.layout_features = ['ss09']
    sub = subset.Subsetter(options=opts)
    sub.populate(text=TEXT)
    sub.subset(font)
    if loss and loss != 'selected':
        raise_underside(font['glyf']['e.ss09'], loss)
    font.flavor = 'woff2'
    buf = BytesIO()
    font.save(buf)
    data = b64encode(buf.getvalue()).decode()
    return f"@font-face{{font-family:f{weight}_{loss};src:url(data:font/woff2;base64,{data}) format('woff2')}}"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    faces, rows, heroes = [], [], []
    labels = ['Default e', 'Before ss09'] + [f'−{p}%' for p in PERCENTAGES[1:]]
    labels.insert(3, 'Selected · −6.5%')
    for step, name in enumerate(WEIGHTS):
        weight = 400 + 100 * step
        losses = [round(BLACK_BAR * pct / 100 * step / 5) for pct in PERCENTAGES]
        for loss in sorted(set(losses)):
            faces.append(font_face(name, weight, loss))
        faces.append(font_face(name, weight, 'selected'))
        losses.insert(2, 'selected')
        cells = []
        for col, loss in enumerate([0] + losses):
            style = f"font-family:f{weight}_{loss};font-feature-settings:'ss09' {int(col > 0)}"
            cells.append(f'<td><span class="sample" style="{style}">{TEXT}</span></td>')
            if step == 5:
                thickness = 188 if col == 0 or loss == 'selected' else BLACK_BAR - loss
                heroes.append(f'<article><b>{labels[col]}</b><p>{thickness} units</p>'
                              f'<span class="sample hero" style="{style}">{WORD}</span>'
                              f'<div class="zoom" id="z{col}"><img alt="Chrome pixel enlargement"></div></article>')
        rows.append(f'<tr><th>{name}<small>{weight}</small></th>{"".join(cells)}</tr>')
    headers = ''.join(f'<th>{label}</th>' for label in labels)
    html = """<!doctype html><html lang="en"><meta charset="utf-8"><title>Lato26 · ss09 e</title>
<style>
*{box-sizing:border-box} body{margin:32px;color:#171717;background:white;font:14px -apple-system,BlinkMacSystemFont,sans-serif}
main{width:1320px}label{display:flex;align-items:center;gap:12px}input{width:180px}output{font-variant-numeric:tabular-nums}h1{font-size:28px;letter-spacing:-1px;margin:0 0 8px}h2{font-size:19px;margin:28px 0 12px}
p{margin:5px 0 12px;color:#555}.cards{display:grid;grid-template-columns:repeat(7,1fr);gap:10px}
article{border:1px solid #ccc;padding:12px}.sample{color:black;font-size:var(--size,18px);line-height:28px;-webkit-font-smoothing:antialiased;font-synthesis:none;white-space:pre}
.hero{display:block;width:90px;height:28px}.zoom{height:76px;margin-top:8px}.zoom img{image-rendering:pixelated;width:144px;height:72px}
table{width:100%;border-collapse:collapse;table-layout:fixed}td,th{text-align:left;border-bottom:1px solid #ddd;padding:8px 0}
th:first-child{width:120px}small{display:block;color:#666;font-weight:400}footer{margin-top:14px;color:#555}
""" + ''.join(faces) + '</style><main><h1>Lato26 · lowercase e</h1><p>Chrome on macOS · 2× Retina scale · grayscale antialiasing</p>' + (
        '<label>Font size <input id="size" type="range" min="15" max="20" step="1" value="18">'
        '<output for="size" id="value">18 px</output></label>'
        '<h2>Black crossbar</h2><p>Each card shows the word at text size and the same word enlarged from the Chrome raster.</p>'
        '<div class="cards">' + ''.join(heroes) + '</div><h2>Regular through Black</h2>'
        '<table><thead><tr><th>Weight</th>' + headers + '</tr></thead><tbody>' + ''.join(rows) +
        '</tbody></table><footer>The selected build lifts the underside by 13 units at Black and 8 at Bold, tapering to zero at Regular. One em is 2,000 units.</footer></main>')
    html += """<script id="rasters" type="application/json">{}</script><script>
const rasters = JSON.parse(document.querySelector('#rasters').textContent);
const slider = document.querySelector('#size');
function updateSize() {
  const size = slider.value;
  document.documentElement.style.setProperty('--size', size + 'px');
  document.querySelector('#value').value = size + ' px';
  if (rasters[size]) document.querySelectorAll('.zoom img').forEach((img,i) => {
    img.src = 'data:image/png;base64,' + rasters[size][i];
  });
}
slider.addEventListener('input', updateSize);
updateSize();
</script></html>"""
    (OUT / 'index.html').write_text(html)


if __name__ == '__main__':
    main()
