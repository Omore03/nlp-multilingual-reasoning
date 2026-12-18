"""Report and slide figures, generated only from committed outputs:
reports/final/numbers.json, reports/final/supplementary.json, reports/m7/annotations.jsonl.

    python scripts/make_figures.py   -> reports/figures/*.svg, *.pdf, *.png
"""
from collections import Counter
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'reports/figures'
BLUE, ORANGE, GREY, LIGHT, INK, INK2 = '#257de0', '#f47230', '#9c9c9c', '#d9d9d9', '#191919', '#666666'
CONDS = ('U-U-U', 'U-U-E', 'U-E-E', 'E-E-E')
LABEL = {'B1': 'Random s42', 'B2': 'Random s43', 'B3': 'Random s44', 'B4': 'Urdu similarity',
         'B5': 'Zero-shot', 'A1': 'Masked sim. (A1)', 'A2': 'Struct.+sim. (A2)', 'P': 'Proposed (P)'}
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 9, 'axes.edgecolor': GREY, 'axes.labelcolor': INK,
                     'xtick.color': INK2, 'ytick.color': INK2, 'svg.fonttype': 'none'})


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    for ext in ('svg', 'pdf', 'png'):
        fig.savefig(OUT / f'{name}.{ext}', dpi=200, bbox_inches='tight', metadata={'Date': None} if ext == 'svg' else None)
    plt.close(fig)


def clean(ax):
    for s in ('top', 'right'):
        ax.spines[s].set_visible(False)
    ax.grid(axis='x', color='#eeeeee', linewidth=0.6)
    ax.set_axisbelow(True)


def accuracy(n):
    acc = n['accuracy']
    arms = ['B1', 'B2', 'B3', 'B4', 'A1', 'A2', 'P', 'B5']
    fig, axes = plt.subplots(1, 4, figsize=(7.2, 2.8), sharey=True)
    for ax, c in zip(axes, CONDS):
        vals = [acc[a].get(c) for a in arms]
        ys = range(len(arms))
        for y, a, v in zip(ys, arms, vals):
            if v is None:
                ax.text(1, y, 'n/a (same as U-U-E)', va='center', fontsize=6.5, color=INK2)
                continue
            col = BLUE if a == 'P' else (ORANGE if a == 'B5' else GREY)
            ax.barh(y, v, height=0.62, color=col)
            ax.text(v + 1, y, str(v), va='center', fontsize=7, color=INK)
        ax.set_title(c, fontsize=9, color=INK)
        ax.set_xlim(0, 112)
        ax.set_xlabel('correct / 101')
        clean(ax)
    axes[0].set_yticks(range(len(arms)), [LABEL[a] for a in arms])
    axes[0].invert_yaxis()
    fig.suptitle('Gemma 3 1B on MultiMWP v2 dev (101 questions per condition; zero-shot has no examples)',
                 fontsize=8.5, color=INK2, y=1.02)
    save(fig, 'fig_accuracy_by_condition')


def forest(n, sup):
    arms = ['P', 'A2', 'A1', 'B4']
    fig, ax = plt.subplots(figsize=(4.6, 2.2))
    for y, a in enumerate(arms):
        p = n['primary'][a]
        lo, hi = p['ci95_points']
        col = BLUE if a == 'P' else INK2
        ax.plot([lo, hi], [y, y], color=col, linewidth=2)
        ax.plot(p['mean_diff_points'], y, 'o', color=col, markersize=7, markeredgecolor='white', markeredgewidth=1.5)
        pv = p['wilcoxon']['p']
        ax.text(17.5, y, f"{p['mean_diff_points']:+.1f}  [{lo:+.1f}, {hi:+.1f}]  p{'<0.001' if pv < 0.001 else f'={pv:.3f}'}",
                va='center', fontsize=7, color=INK)
    ax.axvline(0, color=GREY, linewidth=1)
    ax.set_yticks(range(len(arms)), [LABEL[a] for a in arms])
    ax.invert_yaxis()
    ax.set_xlim(-8, 17)
    ax.set_xlabel('accuracy points vs mean of random seeds (95% family-clustered CI)')
    clean(ax)
    save(fig, 'fig_primary_ci')


def ablation(n):
    steps = ['B4', 'A1', 'A2', 'P']
    tot = [n['accuracy'][a]['total'] / 404 * 100 for a in steps]
    rand = sum(n['accuracy'][a]['total'] for a in ('B1', 'B2', 'B3')) / 3 / 404 * 100
    fig, ax = plt.subplots(figsize=(4.2, 2.3))
    ax.bar(range(4), tot, width=0.55, color=[GREY, GREY, GREY, BLUE])
    for i, v in enumerate(tot):
        ax.text(i, v + 0.8, f'{v:.1f}%', ha='center', fontsize=7.5, color=INK)
    ax.axhline(rand, color=ORANGE, linewidth=1.2, linestyle='--')
    ax.text(-0.45, rand - 1.6, f'random mean {rand:.1f}%', ha='left', fontsize=7, color=INK2)
    ax.set_xticks(range(4), ['Urdu sim.\n(B4)', '+ masking,\nEnglish (A1)', '+ structure\n(A2)', '+ MMR\n(P)'])
    ax.set_ylim(40, 66)
    ax.set_ylabel('accuracy, 404 cells (%)')
    for s in ('top', 'right'):
        ax.spines[s].set_visible(False)
    save(fig, 'fig_ablation')


def errors():
    path = ROOT / 'reports/m7/annotations.jsonl'
    if not path.exists():
        return
    rows = [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
    cats = ['wrong_structure', 'wrong_operation', 'urdu_comprehension', 'arithmetic', 'demo_copy',
            'truncation_repetition', 'multiple', 'extraction_format', 'other']
    names = {'wrong_structure': 'Wrong reasoning structure', 'wrong_operation': 'Wrong operation',
             'urdu_comprehension': 'Urdu comprehension', 'arithmetic': 'Arithmetic', 'demo_copy': 'Copied from example',
             'truncation_repetition': 'Truncation / repetition', 'multiple': 'Multiple', 'extraction_format': 'Extraction / format',
             'other': 'Other / ambiguous'}
    cnt = {a: Counter(r['final_primary'] for r in rows if r['arm'] == a) for a in ('P', 'B4')}
    nP, nB = sum(cnt['P'].values()), sum(cnt['B4'].values())
    fig, ax = plt.subplots(figsize=(4.8, 2.9))
    h = 0.36
    for i, c in enumerate(cats):
        for off, a, col in ((-h / 2, 'P', BLUE), (h / 2, 'B4', ORANGE)):
            v = cnt[a][c]
            ax.barh(i + off, v, height=h - 0.04, color=col, label=('Proposed (P)' if a == 'P' else 'Urdu similarity (B4)') if i == 0 else None)
            if v:
                ax.text(v + 0.3, i + off, str(v), va='center', fontsize=6.5, color=INK)
    ax.set_yticks(range(len(cats)), [names[c] for c in cats])
    ax.invert_yaxis()
    ax.set_xlabel(f'sampled failures (P n={nP}, B4 n={nB}; 10 per condition per arm)')
    ax.legend(frameon=False, fontsize=7, loc='lower right')
    clean(ax)
    save(fig, 'fig_error_categories')


def box(ax, x, y, w, h, text, fc='#f4f4f4', ec=GREY, bold=False, fs=7):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.02,rounding_size=0.08', fc=fc, ec=ec, lw=1))
    ax.text(x + w / 2, y + h / 2, text, ha='center', va='center', fontsize=fs, color=INK, weight='bold' if bold else 'normal')


def arrow(ax, x1, y1, x2, y2, rad=0.0):
    ax.annotate('', xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle='->', color=INK2, lw=1, connectionstyle=f'arc3,rad={rad}'))


def method_diagram():
    fig, ax = plt.subplots(figsize=(7.2, 2.7))
    ax.set_xlim(0, 10.2)
    ax.set_ylim(-0.2, 3.6)
    ax.axis('off')
    box(ax, 0.1, 2.4, 1.5, 0.9, 'Dev question\n(EN + UR)')
    box(ax, 1.95, 2.4, 1.75, 0.9, 'Zero-shot E-E-E\ndraft (Gemma 3 1B)')
    box(ax, 4.05, 2.4, 1.75, 0.9, 'Parse steps:\noperation multiset,\nstep count')
    box(ax, 0.1, 0.5, 1.5, 0.9, 'Demo pool\n240 worked items')
    box(ax, 1.95, 0.5, 1.75, 0.9, 'Mask names, numbers\n(PERSON, N);\nMPNet embedding', fs=6.3)
    box(ax, 4.05, 0.5, 1.75, 0.9, 'Pool solutions:\noperations, steps')
    box(ax, 6.25, 1.35, 2.15, 1.2, 'score =\n1.0 struct + 0.5 sim\n\nstruct = 0.6 F1(ops)\n+ 0.4 step agreement', fc='#e8f1fc', ec=BLUE, fs=6.5)
    box(ax, 8.7, 1.35, 1.45, 1.2, 'MMR\n(penalty 0.5):\npick 2 demos\nfor all 4\nconditions', fc='#e8f1fc', ec=BLUE, fs=6.5)
    arrow(ax, 1.6, 2.85, 1.95, 2.85)
    arrow(ax, 3.7, 2.85, 4.05, 2.85)
    arrow(ax, 1.6, 0.95, 1.95, 0.95)
    arrow(ax, 0.85, 2.4, 2.3, 1.4)
    arrow(ax, 0.85, 0.5, 4.9, 0.5, rad=0.25)
    arrow(ax, 5.8, 2.85, 6.6, 2.55)
    arrow(ax, 5.8, 0.95, 6.6, 1.35)
    arrow(ax, 3.7, 1.2, 6.25, 1.75)
    arrow(ax, 8.4, 1.95, 8.7, 1.95)
    ax.text(5.1, -0.15, 'Gold answers and gold dev operations are never read by the selector.', ha='center', fontsize=6.5, color=INK2)
    save(fig, 'fig_method')


def pipeline():
    fig, ax = plt.subplots(figsize=(7.2, 1.3))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 1.4)
    ax.axis('off')
    steps = ['MultiMWP v2\n240 demos\n101 dev', 'Frozen\nselection plans\n(hashed)', 'Prompt builder\n4 language\nconditions',
             'Ollama\ngemma3:1b\nT=0, seed 42', 'Parser v2.1\n+ reconciliation', 'Wilcoxon,\nMcNemar,\nbootstrap']
    w = 1.45
    for i, s in enumerate(steps):
        box(ax, 0.05 + i * 1.66, 0.2, w, 1.0, s, fs=6.5)
        if i:
            arrow(ax, 0.05 + i * 1.66 - 0.21, 0.7, 0.05 + i * 1.66, 0.7)
    save(fig, 'fig_pipeline')


def main():
    n = json.loads((ROOT / 'reports/final/numbers.json').read_text())
    sup = json.loads((ROOT / 'reports/final/supplementary.json').read_text())
    accuracy(n)
    forest(n, sup)
    ablation(n)
    errors()
    method_diagram()
    pipeline()
    print(sorted(p.name for p in OUT.glob('*.png')))


if __name__ == '__main__':
    main()
