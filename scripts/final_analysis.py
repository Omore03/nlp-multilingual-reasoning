"""Final-project analysis for MultiMWP v2 on Gemma 3 1B (FINAL_PROJECT_README.md, section 6.3, fixed in advance).

1. Scores every arm journal with src.evaluation.report (parser v2.1, manifest-checked) into its results folder.
2. Writes reports/final/numbers.json, reports/final/tables.md and reports/final/per_question.csv.

Analysis (no settings are chosen after seeing results):
  Primary    P vs the mean of random seeds B1-B3. Per question: conditions solved (0-4). Exact Wilcoxon
             signed-rank test on the 101 per-question differences (zeros dropped; exact null by sign flips
             over midranks). Family-clustered bootstrap 95% CI of the mean difference (10,000 resamples,
             numpy seed 0; the 14 new templates are clusters, each of the old 31 questions is its own cluster).
  Secondary  Exact McNemar per condition for P vs B4 and P vs each random seed, Holm-corrected over the 4 conditions.
  Breakdowns exact operation match available in the pool (per the frozen plan) vs partial only; new 70 vs old 31;
             draft parsed vs fallback.
  Ablations  B4 -> A1 -> A2 -> P accuracy, and McNemar between neighbours.
  Language   E-E-E vs U-U-U per arm (exact McNemar).
Arms whose journal is missing or incomplete are reported as not run; no number is filled in.
"""
from collections import defaultdict
import csv
import hashlib
import json
from math import comb
from pathlib import Path
import subprocess
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'reports/final'
DEV = 'data/processed/multimwp_v2/dev.jsonl'
STRUCT_PLAN = ROOT / 'data/selection/multimwp_v2_structure_plan.json'
CONDS = ('U-U-U', 'U-U-E', 'U-E-E', 'E-E-E')
ZERO_CONDS = ('U-U-U', 'U-U-E', 'E-E-E')
ARMS = {  # key: (results folder, strategy, shots, label)
    'B1': ('results/multimwp_v2_gemma3_1b', 'random', 2, 'Random, seed 42'),
    'B2': ('results/multimwp_v2_gemma3_1b_seed43', 'random', 2, 'Random, seed 43'),
    'B3': ('results/multimwp_v2_gemma3_1b_seed44', 'random', 2, 'Random, seed 44'),
    'B4': ('results/multimwp_v2_gemma3_1b', 'similarity', 2, 'Raw Urdu similarity'),
    'B5': ('results/multimwp_v2_gemma3_1b_zeroshot', 'none', 0, 'Zero-shot'),
    'A1': ('results/multimwp_v2_gemma3_1b_maskedsim', 'masked_similarity', 2, 'Masked similarity (2)'),
    'A2': ('results/multimwp_v2_gemma3_1b_structure_nommr', 'structure_nommr', 2, 'Structure + masked sim (1+2)'),
    'P': ('results/multimwp_v2_gemma3_1b_structure', 'structure', 2, 'Structure-aware (1+2+4)'),
}
N_BOOT, BOOT_SEED = 10_000, 0


def load(path):
    return [json.loads(l) for l in Path(path).read_text(encoding='utf-8').splitlines() if l.strip()]


# ---------- statistics ----------
def mcnemar(b, c):
    """Exact two-sided McNemar on discordant counts b (first only) and c (second only)."""
    n = b + c
    return 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, k) for k in range(min(b, c) + 1)) / 2 ** n)


def holm(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    adj, running = [0.0] * len(ps), 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(ps) - rank) * ps[i]))
        adj[i] = running
    return adj


def wilcoxon_exact(diffs):
    """Exact two-sided Wilcoxon signed-rank p-value. Zeros dropped; ties get midranks; the null distribution
    of W+ is enumerated exactly over sign flips (dynamic programme on doubled midranks)."""
    d = [x for x in diffs if abs(x) > 1e-12]
    n = len(d)
    if n == 0:
        return {'n_nonzero': 0, 'w_plus': 0.0, 'w_minus': 0.0, 'p': 1.0}
    absd = sorted(range(n), key=lambda i: abs(d[i]))
    ranks2 = [0] * n  # doubled midranks are integers
    i = 0
    while i < n:
        j = i
        while j + 1 < n and abs(abs(d[absd[j + 1]]) - abs(d[absd[i]])) < 1e-12:
            j += 1
        for t in range(i, j + 1):
            ranks2[absd[t]] = i + j + 2  # 2 * mean(i+1 .. j+1)
        i = j + 1
    w2 = sum(r for r, x in zip(ranks2, d) if x > 0)
    total = sum(ranks2)
    dist = np.zeros(total + 1)
    dist[0] = 1.0
    for r in ranks2:  # r >= 2 always
        shifted = np.zeros_like(dist)
        shifted[r:] = dist[:-r]
        dist = dist + shifted
    dist /= 2 ** n
    lo, hi = min(w2, total - w2), max(w2, total - w2)
    p = min(1.0, float(dist[:lo + 1].sum() + dist[hi:].sum())) if lo != hi else 1.0
    return {'n_nonzero': n, 'w_plus': w2 / 2, 'w_minus': (total - w2) / 2, 'p': p}


def cluster_bootstrap(diffs, clusters, n_boot=N_BOOT, seed=BOOT_SEED):
    groups = defaultdict(list)
    for x, c in zip(diffs, clusters):
        groups[c].append(x)
    keys = sorted(groups)
    sums = np.array([sum(groups[k]) for k in keys])
    sizes = np.array([len(groups[k]) for k in keys])
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(keys), size=(n_boot, len(keys)))
    means = sums[idx].sum(1) / sizes[idx].sum(1)
    return [float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))]


# ---------- data ----------
def score(key):
    folder, strategy, shots, _ = ARMS[key]
    raw = ROOT / folder / 'pilot_raw.jsonl'
    if not raw.exists():
        return None
    conds = ZERO_CONDS if shots == 0 else CONDS
    cmd = [sys.executable, '-m', 'src.evaluation.report', '--raw', str(raw.relative_to(ROOT)), '--dev', DEV,
           '--manifest', str(raw.with_suffix('.manifest.json').relative_to(ROOT)), '--out-dir', folder,
           '--strategies', *sorted({ARMS[k][1] for k in ARMS if ARMS[k][0] == folder}),
           '--conditions', *conds, '--shots', str(shots)]
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if proc.returncode != 0:
        return {'status': 'incomplete', 'detail': (proc.stdout + proc.stderr)[-400:]}
    rows = [r for r in load(ROOT / folder / 'pilot_evaluated.jsonl') if r['strategy'] == strategy]
    return {'status': 'complete', 'rows': rows}


def matrix(rows, conds):
    """question_id -> {condition: 0/1}"""
    out = defaultdict(dict)
    for r in rows:
        out[r['question_id']][r['condition']] = int(bool(r['correct']))
    for q, cells in out.items():
        if set(cells) != set(conds):
            raise ValueError(f'Question {q} lacks conditions')
    return dict(out)


def paired(a, b, cond, qids):
    b_only = sum(1 for q in qids if a[q][cond] and not b[q][cond])
    c_only = sum(1 for q in qids if b[q][cond] and not a[q][cond])
    return {'first_only': b_only, 'second_only': c_only, 'p': mcnemar(b_only, c_only)}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    dev = load(ROOT / DEV)
    qids = [d['id'] for d in dev]
    family = {d['id']: d.get('family') or f'old:{d["id"]}' for d in dev}
    group_new = {d['id']: 'new70' if d.get('family') else 'old31' for d in dev}
    plan = json.loads(STRUCT_PLAN.read_text()) if STRUCT_PLAN.exists() else None
    plan_q = {q['question_id']: q for q in plan['questions']} if plan else {}

    status, M = {}, {}
    for key in ARMS:
        res = score(key)
        if res is None:
            status[key] = 'not run'
        elif res['status'] != 'complete':
            status[key] = 'incomplete'
        else:
            M[key] = matrix(res['rows'], ZERO_CONDS if ARMS[key][2] == 0 else CONDS)
            status[key] = 'complete'
            if set(M[key]) != set(qids):
                raise ValueError(f'{key} does not cover the 101 dev questions')
    numbers = {'status': status, 'n_questions': len(qids), 'accuracy': {}}
    for key, m in M.items():
        conds = ZERO_CONDS if ARMS[key][2] == 0 else CONDS
        numbers['accuracy'][key] = {c: sum(m[q][c] for q in qids) for c in conds}
        numbers['accuracy'][key]['total'] = sum(numbers['accuracy'][key][c] for c in conds)

    solved = {k: {q: sum(m[q].values()) for q in qids} for k, m in M.items() if ARMS[k][2] == 2}
    seeds = [k for k in ('B1', 'B2', 'B3') if k in solved]

    def primary(arm):
        if arm not in solved or len(seeds) < 3:
            return None
        diffs = [solved[arm][q] - sum(solved[s][q] for s in seeds) / 3 for q in qids]
        w = wilcoxon_exact([round(3 * x) for x in diffs])  # integer-scaled; same ranks
        mean = float(np.mean(diffs))
        ci = cluster_bootstrap(diffs, [family[q] for q in qids])
        return {'mean_diff_conditions_per_question': mean, 'mean_diff_points': 100 * mean / 4,
                'ci95_conditions': ci, 'ci95_points': [100 * x / 4 for x in ci], 'wilcoxon': w,
                'n_clusters': len(set(family.values()))}

    numbers['primary'] = {arm: primary(arm) for arm in ('P', 'A1', 'A2', 'B4')}

    secondary = {}
    if 'P' in M:
        for other in ('B4', 'B1', 'B2', 'B3'):
            if other in M:
                tests = {c: paired(M['P'], M[other], c, qids) for c in CONDS}
                adj = holm([tests[c]['p'] for c in CONDS])
                for c, a in zip(CONDS, adj):
                    tests[c]['p_holm'] = a
                secondary[f'P_vs_{other}'] = tests
    numbers['secondary'] = secondary

    chain = [k for k in ('B4', 'A1', 'A2', 'P') if k in M]
    numbers['ablation'] = {f'{a}_vs_{b}': {c: paired(M[b], M[a], c, qids) for c in CONDS}
                           for a, b in zip(chain, chain[1:])}
    numbers['language'] = {k: {'eee_only': sum(1 for q in qids if m[q]['E-E-E'] and not m[q]['U-U-U']),
                               'uuu_only': sum(1 for q in qids if m[q]['U-U-U'] and not m[q]['E-E-E'])}
                           for k, m in M.items()}
    for v in numbers['language'].values():
        v['p'] = mcnemar(v['eee_only'], v['uuu_only'])

    def subgroup(fn):
        out = {}
        for k, m in M.items():
            if ARMS[k][2] != 2:
                continue
            g = defaultdict(lambda: [0, 0])
            for q in qids:
                key = fn(q)
                if key is None:
                    continue
                g[key][0] += sum(m[q].values())
                g[key][1] += 4
            out[k] = {name: {'correct': c, 'cells': n} for name, (c, n) in sorted(g.items())}
        return out

    numbers['breakdown'] = {'new_vs_old': subgroup(lambda q: group_new[q])}
    if plan:
        numbers['breakdown']['pool_exact_match'] = subgroup(
            lambda q: 'exact_2plus' if plan_q[q]['pool_exact_op_matches'] >= 2 else
            ('draft_fallback' if not plan_q[q]['draft_parsed'] else 'partial_only'))
        numbers['breakdown']['draft_parsed'] = subgroup(
            lambda q: 'parsed' if plan_q[q]['draft_parsed'] else 'fallback')
        numbers['structure_plan'] = {'sha256': hashlib.sha256(STRUCT_PLAN.read_bytes()).hexdigest(), 'coverage': plan['coverage']}

    (OUT / 'numbers.json').write_text(json.dumps(numbers, indent=1) + '\n')
    with (OUT / 'per_question.csv').open('w', newline='') as f:
        w = csv.writer(f)
        cols = [(k, c) for k in M for c in (ZERO_CONDS if ARMS[k][2] == 0 else CONDS)]
        w.writerow(['question_id', 'group', 'family', 'draft_parsed'] + [f'{k}:{c}' for k, c in cols])
        for q in qids:
            w.writerow([q, group_new[q], family[q], plan_q.get(q, {}).get('draft_parsed', '')] +
                       [M[k][q][c] for k, c in cols])
    write_tables(numbers)
    write_figure(numbers)
    print(json.dumps({'status': status, 'out': str(OUT)}))


def fp(p):
    return '<0.001' if p < 0.001 else f'{p:.3f}'


def write_tables(n):
    L = ['# MultiMWP v2, Gemma 3 1B: generated tables', '',
         'Generated by `scripts/final_analysis.py` from the committed journals. Do not edit by hand.', '',
         '## Arm status', '', '| Arm | Label | Status |', '|---|---|---|']
    L += [f'| {k} | {ARMS[k][3]} | {n["status"][k]} |' for k in ARMS]
    L += ['', f'## Accuracy (correct out of {n["n_questions"]} per condition)', '',
          '| Arm | U-U-U | U-U-E | U-E-E | E-E-E | Total |', '|---|---|---|---|---|---|']
    for k in ARMS:
        a = n['accuracy'].get(k)
        if a:
            cells = [str(a.get(c, '—')) for c in CONDS]
            total = a['total']
            L.append(f'| {k} {ARMS[k][3]} | ' + ' | '.join(cells) + f' | {total}/{n["n_questions"] * (3 if k == "B5" else 4)} |')
    L += ['', 'B5 has no U-E-E cell: without examples it is identical to U-U-E.', '',
          '## Primary: arm vs mean of random seeds B1-B3 (conditions solved per question, 0-4)', '',
          '| Arm | Mean diff (cond./question) | Points | 95% CI (points, family-clustered) | Wilcoxon W+ / W- | Non-zero | p |',
          '|---|---|---|---|---|---|---|']
    for arm, r in n['primary'].items():
        if r:
            w = r['wilcoxon']
            L.append(f'| {arm} | {r["mean_diff_conditions_per_question"]:+.3f} | {r["mean_diff_points"]:+.1f} | '
                     f'[{r["ci95_points"][0]:+.1f}, {r["ci95_points"][1]:+.1f}] | {w["w_plus"]:g} / {w["w_minus"]:g} | '
                     f'{w["n_nonzero"]} | {fp(w["p"])} |')
        else:
            L.append(f'| {arm} | not available | | | | | |')
    if n['secondary']:
        L += ['', '## Secondary: exact McNemar per condition (P only / other only, Holm over 4 conditions)', '',
              '| Comparison | ' + ' | '.join(CONDS) + ' |', '|---|---|---|---|---|']
        for name, t in n['secondary'].items():
            L.append(f'| {name} | ' + ' | '.join(
                f'{t[c]["first_only"]}/{t[c]["second_only"]}, p={fp(t[c]["p"])}, Holm {fp(t[c]["p_holm"])}'
                for c in CONDS) + ' |')
    if n['ablation']:
        L += ['', '## Ablation chain (later arm only / earlier arm only, exact McNemar)', '',
              '| Step | ' + ' | '.join(CONDS) + ' |', '|---|---|---|---|---|']
        for name, t in n['ablation'].items():
            L.append(f'| {name} | ' + ' | '.join(
                f'{t[c]["second_only"]}/{t[c]["first_only"]}, p={fp(t[c]["p"])}' for c in CONDS) + ' |')
    L += ['', '## Language: E-E-E vs U-U-U (E-E-E only / U-U-U only)', '', '| Arm | E only | U only | p |', '|---|---|---|---|']
    L += [f'| {k} | {v["eee_only"]} | {v["uuu_only"]} | {fp(v["p"])} |' for k, v in n['language'].items()]
    for name, table in n['breakdown'].items():
        L += ['', f'## Breakdown: {name} (correct / cells, all 4 conditions)', '']
        groups = sorted({g for v in table.values() for g in v})
        L += ['| Arm | ' + ' | '.join(groups) + ' |', '|' + '---|' * (len(groups) + 1)]
        for k, v in table.items():
            L.append(f'| {k} | ' + ' | '.join(
                f'{v[g]["correct"]}/{v[g]["cells"]} ({100 * v[g]["correct"] / v[g]["cells"]:.0f}%)' if g in v else '—'
                for g in groups) + ' |')
    (OUT / 'tables.md').write_text('\n'.join(L) + '\n')


SERIES = [  # (label, arms averaged, colour: default categorical slots 1-5, validated light palette)
    ('Random (mean of seeds 42/43/44)', ('B1', 'B2', 'B3'), '#257de0'),
    ('Raw Urdu similarity (B4)', ('B4',), '#f47230'),
    ('Masked similarity (A1)', ('A1',), '#00b894'),
    ('Structure + masked, no MMR (A2)', ('A2',), '#f2a600'),
    ('Structure-aware (P)', ('P',), '#ee7fac'),
]


def write_figure(n):
    """Static SVG: accuracy (% of 101) by condition, one bar per available arm group."""
    acc = n['accuracy']
    series = [(lab, arms, col) for lab, arms, col in SERIES if all(a in acc for a in arms)]
    if not series:
        return
    W, H, left, top, bottom = 760, 380, 56, 24, 300
    plot_w = W - left - 20
    group_w = plot_w / len(CONDS)
    bar_w = min(22, (group_w - 24) / len(series) - 2)
    y = lambda v: bottom - (bottom - top) * v / 100
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="Helvetica, Arial, sans-serif" font-size="12">',
           f'<rect width="{W}" height="{H}" fill="#ffffff"/>']
    for t in range(0, 101, 20):
        out.append(f'<line x1="{left}" x2="{W - 20}" y1="{y(t):.1f}" y2="{y(t):.1f}" stroke="#e6e6e6" stroke-width="1"/>')
        out.append(f'<text x="{left - 8}" y="{y(t) + 4:.1f}" text-anchor="end" fill="#6b6b6b">{t}%</text>')
    for gi, c in enumerate(CONDS):
        gx = left + gi * group_w + (group_w - len(series) * (bar_w + 2)) / 2
        for si, (lab, arms, col) in enumerate(series):
            v = 100 * sum(acc[a][c] for a in arms) / len(arms) / n['n_questions']
            x, top_y = gx + si * (bar_w + 2), y(v)
            h = bottom - top_y
            r = min(4, h)
            out.append(f'<path d="M{x:.1f},{bottom} V{top_y + r:.1f} Q{x:.1f},{top_y:.1f} {x + r:.1f},{top_y:.1f} '
                       f'H{x + bar_w - r:.1f} Q{x + bar_w:.1f},{top_y:.1f} {x + bar_w:.1f},{top_y + r:.1f} V{bottom} Z" '
                       f'fill="{col}"><title>{lab}, {c}: {v:.1f}%</title></path>')
        out.append(f'<text x="{left + gi * group_w + group_w / 2:.1f}" y="{bottom + 18}" text-anchor="middle" fill="#1a1a1a">{c}</text>')
    out.append(f'<line x1="{left}" x2="{W - 20}" y1="{bottom}" y2="{bottom}" stroke="#9c9c9c" stroke-width="1"/>')
    lx, ly = left, bottom + 44
    for lab, _, col in series:
        out.append(f'<rect x="{lx}" y="{ly - 10}" width="12" height="12" rx="2" fill="{col}"/>')
        out.append(f'<text x="{lx + 18}" y="{ly}" fill="#1a1a1a">{lab}</text>')
        lx += 18 + 7 * len(lab) + 22
        if lx > W - 200:
            lx, ly = left, ly + 20
    out.append(f'<text x="{left}" y="14" fill="#6b6b6b">Gemma 3 1B, MultiMWP v2, {n["n_questions"]} dev questions: accuracy by condition (question / examples / instructions)</text>')
    out.append('</svg>')
    (OUT / 'accuracy_by_condition.svg').write_text('\n'.join(out) + '\n')


if __name__ == '__main__':
    main()
