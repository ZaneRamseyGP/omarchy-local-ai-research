"""Print a self-contained SVG from the paired seed in results.csv."""
import csv
import math
from pathlib import Path

with (Path(__file__).resolve().parents[1] / 'data/results.csv').open() as fp:
    rows = [r for r in csv.DictReader(fp) if r['seed'] == '2718']

ink, muted = '#f3f6fa', '#b4c1d2'
print('<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="556" viewBox="0 0 1100 556" role="img">')
print('<title>Time to retrieve three marked fields on the M1 Max</title>')
print('<desc>Full prompt time rises with length. Pi search and eight-line ranking stay below 30 seconds. Each dot represents a single run.</desc>')
print('<rect width="1100" height="556" rx="16" fill="#101a2b"/>')
print('<g font-family="DejaVu Sans, sans-serif">')

def label(x, y, text, size=17, color=muted, anchor='start', weight=400):
    print(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}" font-weight="{weight}">{text}</text>')

def height(t):
    return round(450 - math.log10(t) * 75, 1)

label(40, 44, 'How long did three lookups take?', 29, ink, weight=700)
label(40, 78, 'M1 Max   /   Qwen3-VL 2B   /   CPU only   /   One run per point, seed 2718', 18)
for tick, text in [(1, '1 s'), (10, '10 s'), (60, '1 min'), (600, '10 min'), (3600, '1 h'), (36000, '10 h')]:
    y = height(tick)
    print(f'<path d="M124 {y}H820" stroke="#33425b"/>')
    label(106, y+6, text, anchor='end')
sizes = sorted(set(int(r['source_tokens']) for r in rows))
for i, size in enumerate(sizes):
    label(144 + i*163, 483, f'{size:,}', anchor='middle')
label(40, 528, 'Source prompt length in tokens   •   Time uses a log scale   •   Equal spacing between test sizes', 17)
for method, title, color, shift, dash in [
        ('full', 'Full prompt', '#ffad75', 2, 'none'),
        ('pi', 'Pi + grep', '#79bbff', -8, '9 5'),
        ('shortlist', 'Eight lines', '#55ddba', 8, '3 5')]:
    series = sorted((r for r in rows if r['method'] == method), key=lambda r: int(r['source_tokens']))
    points = [(144 + i*163, height(float(r['seconds']))) for i, r in enumerate(series)]
    xy = ' '.join(f'{x},{y}' for x, y in points)
    print(f'<polyline points="{xy}" stroke="{color}" stroke-width="3.5" fill="none" stroke-dasharray="{dash}"/>')
    for (x, y), r in zip(points, series):
        print(f'<circle cx="{x}" cy="{y}" r="6" fill="{color}" stroke="#101a2b" stroke-width="2"/>')
        if method == 'full':
            label(x, y-14, r['correct_positions'] + '/3', 16, color, 'middle', 700)
    last = series[-1]
    t = float(last['seconds'])
    duration = f'{int(t//3600)} h {int(t%3600//60)} min' if t > 3600 else f'{t:.2f} s'
    label(839, y+shift-3, title, 19, color, weight=700)
    label(839, y+shift+21, duration + '  ·  ' + last['correct_positions'] + '/3', 17, ink)
print('</g></svg>')
