"""Redraw the current manuscript's eight panels from the revised analysis.

Preserves the compact panel sizes, fonts, and colors of the November 8 figures.
The standalone user-profile heatmap retains its full-width canvas.
"""
from pathlib import Path
import hashlib
import json
import argparse
from collections import Counter
from matplotlib import font_manager
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.text import Text

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--data', type=Path, default=Path('data'))
parser.add_argument('--out', type=Path, default=Path('figures_compact'))
args = parser.parse_args()
HERE, FIG = args.data, args.out
FIG.mkdir(parents=True, exist_ok=True)
def rows(name):
    return [json.loads(x) for x in (HERE / name).read_text(encoding='utf8').splitlines() if x.strip()]
u = rows('user_metrics.jsonl')
e = rows('episode_metrics.jsonl')
bt = [f'B{i}' for i in range(1, 7)]
rt = ['R1', 'R2', 'R4', 'R5', 'R6']
ids = [v['user_id'] for v in u]
index = {uid: i for i, uid in enumerate(ids)}
totals = Counter(row['user_id'] for row in e)
if len(index) != len(u) or set(totals) - set(ids) or any(totals[v['user_id']] != v['episodes'] for v in u):
    raise ValueError('Check user IDs and episode counts across both input files.')
for row in e:
    if not any(row[k] for k in bt) or row.get('B0'):
        raise ValueError('Expected only B1-B6 episodes.')
    if any(type(row[k]) is not bool for k in bt + rt + ['has_repair']):
        raise ValueError('Use JSON booleans for labels.')
    if not row['has_repair'] and any(row[k] for k in rt):
        raise ValueError('Repair label without repair attempt.')
if max(totals.values(), default=0) < 10:
    raise ValueError('Profile heatmap requires a user with at least 10 episodes.')

# Same user-cluster percentile bootstrap as the manuscript. Bound memory for larger samples.
def estimate(rows, value):
    sums = np.zeros(len(u))
    sizes = np.zeros(len(u))
    for row in rows:
        i = index[row['user_id']]
        sums[i] += value(row)
        sizes[i] += 1
    if not sizes.sum():
        raise ValueError('Each type needs paired sentiment scores and the trajectory needs complete cases.')
    rng = np.random.default_rng(20261019)
    prob = np.full(len(u), 1 / len(u))
    samples = []
    for _ in range(20):
        weights = rng.multinomial(len(u), prob, size=100).astype(float)
        den = weights @ sizes
        valid = den > 0
        samples.extend((weights @ sums)[valid] / den[valid])
    lo, hi = np.quantile(samples, [.025, .975])
    return dict(estimate=sums.sum()/sizes.sum(), ci_low=lo, ci_high=hi, n=int(sizes.sum()))

types = {}
for k in bt:
    subset = [v for v in e if v[k]]
    paired = [v for v in subset if v['pre'] is not None and v['onset'] is not None]
    types[k] = dict(episodes=len(subset), users=len({v['user_id'] for v in subset}),
                    share=estimate(e, lambda v: v[k]),
                    onset_change=estimate(paired, lambda v: v['onset'] - v['pre']))
stages = ['pre', 'onset', 'post_repair']
matched = [v for v in e if all(v[k] is not None for k in stages)]
repaired = [v for v in e if v['has_repair']]
if not repaired:
    raise ValueError('At least one repaired episode required.')
d = dict(breakdown_types=types,
         repair_types={k: dict(share_of_repaired=dict(estimate=sum(v[k] for v in repaired)/len(repaired))) for k in rt},
         sentiment=dict(complete_trajectory={k: estimate(matched, lambda v: v[k]) for k in stages}))
keys = sorted(bt, key=lambda k: types[k]['episodes'], reverse=True)
BLUE, PINK, TEAL, GRAY = '#537FA6', '#B96F91', '#508E88', '#85858E'
plt.rcParams.update({'font.family': 'serif', 'font.serif': ['cmr10'], 'font.size': 11,
    'axes.labelsize': 11, 'xtick.labelsize': 10.5, 'ytick.labelsize': 10.5,
    'mathtext.fontset': 'cm', 'axes.unicode_minus': False, 'axes.formatter.use_mathtext': True,
    'axes.spines.top': False, 'axes.spines.right': False, 'axes.linewidth': .7,
    'text.color': '#25252B', 'axes.labelcolor': '#25252B', 'svg.fonttype': 'path',
    'savefig.facecolor': 'white', 'xtick.major.size': 3, 'ytick.major.size': 3})
manifest = []

def canvas(h=2.5):
    f, ax = plt.subplots(figsize=(2.58, h), layout='constrained')
    f.set_constrained_layout_pads(w_pad=.04, h_pad=.04, wspace=0, hspace=0)
    return f, ax

def finish(name, f, minimum=10.5, insertion=.485):
    f.canvas.draw()
    renderer = f.canvas.get_renderer()
    undrawn = set()
    for ax in f.axes:
        for axis in [ax.xaxis, ax.yaxis]:
            lo, hi = sorted(axis.get_view_interval())
            for tick in axis.get_major_ticks() + axis.get_minor_ticks():
                if not lo <= tick.get_loc() <= hi:
                    undrawn.update([id(tick.label1), id(tick.label2)])
    texts = [v for v in f.findobj(Text) if id(v) not in undrawn and v.get_visible() and v.get_text().strip()]
    clipped = []
    for v in texts:
        bb = v.get_window_extent(renderer)
        if bb.x0 < -1 or bb.y0 < -1 or bb.x1 > f.bbox.width + 1 or bb.y1 > f.bbox.height + 1:
            clipped.append(v.get_text())
    assert not clipped, (name, clipped)
    fonts = [v.get_fontsize() for v in texts]
    assert min(fonts) >= minimum, (name, min(fonts))
    f.savefig(FIG / (name + '.png'), dpi=600)
    f.savefig(FIG / (name + '.svg'))
    manifest.append({'name': name, 'width_in': float(f.get_figwidth()),
        'height_in': float(f.get_figheight()), 'min_font_pt': min(fonts), 'max_font_pt': max(fonts),
        'inserted_panel_width_fraction': insertion, 'png_dpi': 600, 'clipped': clipped,
        'text': [v.get_text() for v in texts]})
    plt.close(f)

f, ax = canvas()
for j, k in enumerate(keys):
    z = d['breakdown_types'][k]['share']
    y = len(keys) - 1 - j
    ax.errorbar(z['estimate'] * 100, y,
        xerr=[[100 * (z['estimate'] - z['ci_low'])], [100 * (z['ci_high'] - z['estimate'])]],
        fmt='o', markersize=4, capsize=3, color=BLUE)
    ax.text(z['ci_high'] * 100 + 2, y, f"{100*z['estimate']:.1f}", va='center', fontsize=10.5)
ax.set(yticks=range(len(keys)), yticklabels=keys[::-1], xlabel='Episodes (%)',
    xlim=(0, max(72, max(v['share']['ci_high'] for v in types.values())*125 + 4)), ylim=(-.6, len(keys) - .4), xticks=[0, 20, 40, 60])
finish('01_breakdown_episode_share', f)

f, ax = canvas()
for j, k in enumerate(keys):
    n = d['breakdown_types'][k]['users']
    y = len(keys) - 1 - j
    ax.barh(y, n / len(u) * 100, height=.56, color=PINK, alpha=.85)
    ax.text(n / len(u) * 100 + 1, y, str(n), va='center', fontsize=10.5)
ax.set(yticks=range(len(keys)), yticklabels=keys[::-1], xlabel='Users (%)',
    xlim=(0, max(52, max(v['users'] for v in types.values())/len(u)*125 + 3)), ylim=(-.6, len(keys) - .4), xticks=[0, 20, 40])
finish('02_breakdown_user_reach', f)

f, ax = canvas(2.45)
counts, _ = np.histogram([v['episodes'] for v in u], bins=[-.5, .5, 1.5, 4.5, 9.5, 19.5, 49.5, np.inf])
assert counts.sum() == len(u)
ax.bar(range(7), counts, color=BLUE, width=.72)
for j, n in enumerate(counts):
    ax.text(j, n + counts.max()*.015, str(n), ha='center', fontsize=10.5)
ax.set(xticks=range(7), xticklabels=['0', '1', '2-4', '5-9', '10-19', '20-49', '50+'],
    xlabel='Episodes per user', ylabel='Users', ylim=(0, counts.max()*1.19))
ax.tick_params(axis='x', labelrotation=45)
for v in ax.get_xticklabels():
    v.set_ha('right')
finish('03_episode_counts_per_user', f, insertion=.55)

users = {}
for row in e:
    v = users.setdefault(row['user_id'], {'n': 0, **{k: 0 for k in keys}})
    v['n'] += 1
    for k in keys:
        v[k] += int(row[k])
profiles = []
for uid, v in users.items():
    if v['n'] >= 10:
        profiles.append((keys.index(max(bt, key=lambda k: v[k])), -v['n'], uid, [v[k] / v['n'] for k in keys]))
profiles.sort(key=lambda v: v[:3])

with plt.rc_context({'font.size': 11.5, 'axes.labelsize': 11.5, 'xtick.labelsize': 11.5,
                     'ytick.labelsize': 11.5, 'axes.spines.top': True, 'axes.spines.right': True}):
    f, ax = plt.subplots(figsize=(5.4, 2.9), layout='constrained')
    f.set_constrained_layout_pads(w_pad=.05, h_pad=.05)
    im = ax.imshow(np.array([v[3] for v in profiles]).T, aspect='auto', cmap='PuBu',
        vmin=0, vmax=1, interpolation='nearest')
    ax.set(yticks=range(len(keys)), yticklabels=keys, xticks=[],
        xlabel=f'{len(profiles)} users with at least 10 episodes')
    bar = f.colorbar(im, ax=ax, pad=.025, fraction=.055)
    bar.set_ticks([0, .5, 1])
    bar.set_label('Within-user episode share')
    finish('06_user_breakdown_profiles', f, minimum=11.5, insertion=1)

f, ax = canvas()
for j, k in enumerate(rt):
    z = d['repair_types'][k]['share_of_repaired']
    y = len(rt) - 1 - j
    ax.barh(y, z['estimate'] * 100, color=TEAL, alpha=.85, height=.55)
    ax.text(z['estimate'] * 100 + 2, y, f"{100*z['estimate']:.1f}", va='center', fontsize=10.5)
ax.set(yticks=range(len(rt)), yticklabels=rt[::-1], xlabel='Repaired episodes\n(%)',
    xlim=(0, 123), ylim=(-.6, len(rt) - .4), xticks=[0, 50, 100])
finish('09_repair_strategy_share', f)

heat = []
for k in keys:
    subset = [v for v in e if v[k]]
    heat.append([np.mean([v[r] for v in subset]) for r in rt] + [1 - np.mean([v['has_repair'] for v in subset])])
heat = np.array(heat)
f, ax = canvas()
ax.imshow(heat, cmap='BuGn', vmin=0, vmax=1, aspect='auto')
for y in range(len(keys)):
    for x in range(len(rt) + 1):
        label = r'$<1$' if 0 < heat[y, x] < .005 else f'{100*heat[y,x]:.0f}'
        ax.text(x, y, label, ha='center', va='center', fontsize=10.5,
            color='white' if heat[y, x] > .55 else '#25252B')
ax.set(yticks=range(len(keys)), yticklabels=keys, xticks=range(len(rt) + 1),
    xticklabels=rt + ['None'], xlabel='Repair label')
ax.tick_params(axis='x', labelrotation=45)
for v in ax.get_xticklabels():
    v.set_ha('right')
finish('10_repair_by_breakdown_type', f)

f, ax = canvas()
z = d['sentiment']['complete_trajectory']
pts = [z[k] for k in ['pre', 'onset', 'post_repair']]
ax.errorbar(range(3), [v['estimate'] for v in pts],
    yerr=[[v['estimate'] - v['ci_low'] for v in pts], [v['ci_high'] - v['estimate'] for v in pts]],
    fmt='o-', color=BLUE, capsize=3, markersize=4)
ax.axhline(0, color=GRAY, linestyle=':', linewidth=.8)
ax.set(xticks=range(3), xticklabels=['Pre', 'Onset', 'Post'], ylabel='Sentiment score', xlim=(-.3, 2.3))
finish('11_sentiment_trajectory', f)

f, ax = canvas()
for j, k in enumerate(keys):
    z = d['breakdown_types'][k]['onset_change']
    ax.errorbar(z['estimate'], len(keys) - 1 - j,
        xerr=[[z['estimate'] - z['ci_low']], [z['ci_high'] - z['estimate']]],
        fmt='o', color=PINK, capsize=3, markersize=4)
ax.axvline(0, color=GRAY, linestyle=':', linewidth=.8)
ax.set(yticks=range(len(keys)), yticklabels=keys[::-1], xlabel='Onset - pre score',
    ylim=(-.6, len(keys) - .4), xticks=[-.8, -.4, 0])
finish('12_sentiment_change_by_type', f)

report = {'statistics': d, 'statistical_panels': manifest, 'breakdown_codes': keys, 'episode_count': len(e),
    'user_count': len(u), 'profile_users': len(profiles), 'histogram_counts': counts.tolist(),
    'repair_matrix': {'rows': keys, 'columns': rt + ['None'], 'values': heat.tolist()},
    'source_sha256': {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest()
        for name in ['episode_metrics.jsonl', 'user_metrics.jsonl']}}
(FIG / 'figure_manifest.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
(FIG / 'README.md').write_text('''# Statistical figures for the revised manuscript

Eight separate figures are supplied as 600 dpi PNG and vector SVG.
Compact panels retain their 2.58-inch canvas and 10.5-11 pt type; the user-profile
heatmap retains a 5.4 x 2.9 inch canvas with 11.5 pt type. The manuscript groups
related panels and inserts the user-profile heatmap at full text width.
Figure numbering and asset names match the current manuscript.
''', encoding='utf8')
# Review sheet only; the manuscript continues to use the separate full-resolution assets.
from PIL import Image, ImageDraw, ImageFont
tile_width, tile_height, margin = 720, 750, 24
sheet = Image.new('RGB', (2 * tile_width + 3 * margin, 4 * tile_height + 5 * margin), 'white')
draw = ImageDraw.Draw(sheet)
font = ImageFont.truetype(font_manager.findfont('DejaVu Sans'), 20)
for i, panel in enumerate(manifest):
    with Image.open(FIG / (panel['name'] + '.png')) as image:
        image = image.convert('RGB')
        image.thumbnail((tile_width, tile_height - 40))
        x = margin + (i % 2) * (tile_width + margin)
        y = margin + (i // 2) * (tile_height + margin)
        draw.text((x, y), panel['name'], font=font, fill='#25252B')
        sheet.paste(image, (x + (tile_width - image.width) // 2, y + 40))
sheet.save(FIG / 'qa_contact_sheet.png')
print(json.dumps({'figures': len(manifest), 'episodes': len(e), 'profile_users': len(profiles),
    'clipped_text_count': sum(len(v['clipped']) for v in manifest)}, indent=2))
