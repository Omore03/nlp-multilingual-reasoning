"""Supplementary (post-hoc) statistics for the final MultiMWP v2 analysis. NOT part of the predetermined plan.

The predetermined analysis is scripts/final_analysis.py (reports/final/numbers.json). Everything here was
added on 18 Dec 2026, after the results were known, to check robustness. Report it as supplementary.

  S1  Cross-checks of the predetermined tests with SciPy: Monte Carlo sign-flip Wilcoxon (200,000 draws) and
      exact binomial McNemar.
  S2  Clustering sensitivity for the primary comparison. The predetermined bootstrap treats each of the old
      31 questions as its own cluster. Here the old 31 are also clustered by the operator pattern of their
      source equation (e.g. 'a-b+c'), and the 70 new questions by family, as a coarser dependence model.
      A cluster-level sign-flip test on cluster mean differences is added.
  S3  Subgroups: primary effect within new70 and within old31 separately.
  S4  P vs zero-shot B5 on the three conditions both arms share (U-U-U, U-U-E, E-E-E).
  S5  Random-seed spread vs the P margin.
  S6  Leave-one-out pool check: each pool item is used as a query against the other 239 with its own gold
      operations (pool data, not dev), to see how often the structure selector retrieves an item with the
      same operation multiset, compared with masked similarity alone and with random picks.

    python scripts/supplementary_stats.py   -> reports/final/supplementary.json, reports/final/supplementary.md
"""
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.selection import structure as S  # noqa: E402
from src.selection.similarity import EmbeddingCache, text_key  # noqa: E402
sys.path.insert(0, str(ROOT / 'scripts'))
import final_analysis as FA  # noqa: E402

OUT = ROOT / 'reports/final'
CONDS, ZERO = FA.CONDS, FA.ZERO_CONDS
RNG_SEED = 20261218


def load_matrix():
    per = list(__import__('csv').DictReader((OUT / 'per_question.csv').open()))
    M = defaultdict(dict)
    for row in per:
        for col, v in row.items():
            if ':' in col:
                arm, cond = col.split(':')
                M[arm].setdefault(row['question_id'], {})[cond] = int(v)
    return per, M


def signflip_p(diffs, n=200_000, seed=RNG_SEED):
    """Two-sided Monte Carlo sign-flip test on the Wilcoxon W+ statistic (midranks, zeros dropped)."""
    from scipy.stats import rankdata
    d = np.array([x for x in diffs if abs(x) > 1e-12])
    r = rankdata(np.abs(d))
    w_obs = r[d > 0].sum()
    centre = r.sum() / 2
    rng = np.random.default_rng(seed)
    signs = rng.integers(0, 2, size=(n, len(d)))
    w = (signs * r).sum(1)
    return float(((np.abs(w - centre) >= abs(w_obs - centre) - 1e-9).sum() + 1) / (n + 1))


def cluster_signflip(diffs, clusters, n=200_000, seed=RNG_SEED):
    """Two-sided sign-flip test on the mean of cluster-mean differences (clusters as units)."""
    g = defaultdict(list)
    for x, c in zip(diffs, clusters):
        g[c].append(x)
    m = np.array([np.mean(v) for v in g.values()])
    rng = np.random.default_rng(seed)
    flips = rng.choice([-1, 1], size=(n, len(m)))
    stat = np.abs((flips * m).mean(1))
    return float(((stat >= abs(m.mean()) - 1e-12).sum() + 1) / (n + 1)), len(m)


def main():
    from scipy.stats import binomtest
    per, M = load_matrix()
    qids = [r['question_id'] for r in per]
    dev = {r['id']: r for r in map(json.loads, (ROOT / FA.DEV).read_text().splitlines())}
    old_eq = json.loads((ROOT / 'data/review/m7_old31_equations.json').read_text())['equations']
    numbers = json.loads((OUT / 'numbers.json').read_text())
    res = {'note': 'Supplementary, post-hoc (18 Dec 2026). Not part of the predetermined analysis.'}

    solved = {a: {q: sum(M[a][q].values()) for q in qids} for a in ('B1', 'B2', 'B3', 'B4', 'A1', 'A2', 'P')}
    rand = {q: sum(solved[s][q] for s in ('B1', 'B2', 'B3')) / 3 for q in qids}

    # S1
    s1 = {}
    for arm in ('P', 'A2', 'A1', 'B4'):
        diffs = [solved[arm][q] - rand[q] for q in qids]
        s1[arm] = {'predetermined_exact_p': numbers['primary'][arm]['wilcoxon']['p'],
                   'montecarlo_signflip_p': signflip_p([round(3 * x) for x in diffs])}
    mc = {}
    for comp, tests in numbers['secondary'].items():
        mc[comp] = {c: {'predetermined': t['p'], 'scipy_binomtest': binomtest(t['first_only'], t['first_only'] + t['second_only']).pvalue
                        if t['first_only'] + t['second_only'] else 1.0} for c, t in tests.items()}
    s1['mcnemar'] = mc
    res['S1_crosschecks'] = s1

    # S2
    def pattern(q):
        if 'family' in dev[q]:
            return 'new:' + dev[q]['family']
        rhs = old_eq[q].split('=', 1)[1]
        return 'old:' + re.sub(r'\d+(?:\.\d+)?', 'n', rhs.replace(' ', ''))
    fam_pre = {q: dev[q].get('family') or f'old:{q}' for q in qids}
    fam_pat = {q: pattern(q) for q in qids}
    s2 = {'old31_patterns': dict(Counter(fam_pat[q] for q in qids if q.startswith('multimwp-')))}
    for arm in ('P', 'A2', 'A1', 'B4'):
        diffs = [solved[arm][q] - rand[q] for q in qids]
        out = {}
        for name, fam in (('predetermined', fam_pre), ('old31_by_equation_pattern', fam_pat)):
            ci = FA.cluster_bootstrap(diffs, [fam[q] for q in qids])
            p, k = cluster_signflip(diffs, [fam[q] for q in qids])
            out[name] = {'clusters': k, 'ci95_points': [25 * x for x in ci], 'cluster_signflip_p': p}
        out['mean_points'] = 25 * float(np.mean(diffs))
        s2[arm] = out
    res['S2_clustering'] = s2

    # S3
    s3 = {}
    for arm in ('P', 'A2', 'B4'):
        s3[arm] = {}
        for grp in ('new70', 'old31'):
            qs = [q for q in qids if ('family' in dev[q]) == (grp == 'new70')]
            diffs = [solved[arm][q] - rand[q] for q in qs]
            fams = [fam_pre[q] for q in qs]
            ci = FA.cluster_bootstrap(diffs, fams)
            w = FA.wilcoxon_exact([round(3 * x) for x in diffs])
            s3[arm][grp] = {'n': len(qs), 'mean_points': 25 * float(np.mean(diffs)), 'ci95_points': [25 * x for x in ci],
                            'wilcoxon_p': w['p']}
    res['S3_subgroups'] = s3

    # S4
    s4 = {}
    for c in ZERO:
        b = sum(1 for q in qids if M['P'][q][c] and not M['B5'][q][c])
        cc = sum(1 for q in qids if M['B5'][q][c] and not M['P'][q][c])
        s4[c] = {'P': sum(M['P'][q][c] for q in qids), 'B5': sum(M['B5'][q][c] for q in qids),
                 'P_only': b, 'B5_only': cc, 'p': FA.mcnemar(b, cc)}
    adj = FA.holm([s4[c]['p'] for c in ZERO])
    for c, a in zip(ZERO, adj):
        s4[c]['p_holm'] = a
    diffs = [sum(M['P'][q][c] for c in ZERO) - sum(M['B5'][q][c] for c in ZERO) for q in qids]
    s4['shared_three_conditions'] = {'P_total': sum(s4[c]['P'] for c in ZERO), 'B5_total': sum(s4[c]['B5'] for c in ZERO),
                                     'cells': 303, 'wilcoxon': FA.wilcoxon_exact(diffs)}
    res['S4_P_vs_zero_shot'] = s4

    # S5
    tot = {a: numbers['accuracy'][a]['total'] for a in numbers['accuracy']}
    res['S5_seed_spread'] = {'random_totals': [tot['B1'], tot['B2'], tot['B3']],
                             'random_range_points': 100 * (max(tot['B1'], tot['B2'], tot['B3']) - min(tot['B1'], tot['B2'], tot['B3'])) / 404,
                             'P_minus_best_seed_points': 100 * (tot['P'] - max(tot['B1'], tot['B2'], tot['B3'])) / 404,
                             'P_minus_mean_points': 100 * (tot['P'] - (tot['B1'] + tot['B2'] + tot['B3']) / 3) / 404}

    # S6 leave-one-out pool check
    pool = [json.loads(l) for l in (ROOT / 'data/processed/multimwp_v2/demo_pool.jsonl').read_text().splitlines()]
    names = S.name_set([r['question_en'] for r in pool + list(dev.values())])
    cache = EmbeddingCache(ROOT / 'data/selection/vectors_multimwp_v2_masked_en',
                           'sentence-transformers_paraphrase-multilingual-mpnet-base-v2_4328cf26390c98c5e3c738b4460a05b95f4911f5')
    ids = sorted(p['id'] for p in pool)
    byid = {p['id']: p for p in pool}
    V = np.stack([cache._store[text_key(S.mask(byid[i]['question_en'], names))] for i in ids])
    sim = S.cosine_matrix(V, V)
    feats = {i: dict(zip(('ops', 'n'), S.operations(byid[i]['reasoning_en']))) for i in ids}
    rng = np.random.default_rng(RNG_SEED)
    hits = Counter()
    eligible = 0
    for k, qid in enumerate(ids):
        others = [i for i in ids if i != qid]
        if not any(feats[o]['ops'] == feats[qid]['ops'] for o in others):
            continue
        eligible += 1
        idx = [ids.index(o) for o in others]
        sub = sim[np.ix_(idx, idx)]
        q = {'ops': feats[qid]['ops'], 'n': feats[qid]['n']}
        for name, flags in (('structure_P', dict(use_struct=True, use_sim=True, use_mmr=True)),
                            ('masked_similarity_A1', dict(use_struct=False, use_sim=True, use_mmr=False))):
            chosen, _ = S.select(q, feats, sim[k, idx], others, pool_sim=sub, **flags)
            hits[name] += sum(feats[c]['ops'] == q['ops'] for c in chosen)
        hits['random'] += sum(feats[c]['ops'] == q['ops'] for c in rng.choice(others, 2, replace=False))
    res['S6_leave_one_out'] = {'eligible_queries': eligible,
                               'share_of_picks_with_same_ops': {k: v / (2 * eligible) for k, v in hits.items()}}

    (OUT / 'supplementary.json').write_text(json.dumps(res, indent=1) + '\n')
    md = ['# Supplementary statistics (post-hoc, 18 Dec 2026)', '',
          'Generated by `scripts/supplementary_stats.py`. Not part of the predetermined analysis.', '',
          '## S1 Cross-checks', '', '| Arm | Exact Wilcoxon p (predetermined) | Monte Carlo sign-flip p |', '|---|---|---|']
    md += [f"| {a} | {s1[a]['predetermined_exact_p']:.4g} | {s1[a]['montecarlo_signflip_p']:.4g} |" for a in ('P', 'A2', 'A1', 'B4')]
    worst = max(abs(v['predetermined'] - v['scipy_binomtest']) for comp in mc.values() for v in comp.values())
    md += ['', f'McNemar: largest absolute difference from SciPy binomtest = {worst:.2e}.', '',
           '## S2 Clustering sensitivity (points, arm minus mean of random seeds)', '',
           '| Arm | Mean | CI, predetermined clusters | CI, old 31 by equation pattern | Cluster sign-flip p (pattern) |', '|---|---|---|---|---|']
    for a in ('P', 'A2', 'A1', 'B4'):
        x = s2[a]
        f = lambda c: f"[{c[0]:+.1f}, {c[1]:+.1f}]"
        md.append(f"| {a} | {x['mean_points']:+.1f} | {f(x['predetermined']['ci95_points'])} ({x['predetermined']['clusters']} clusters) | "
                  f"{f(x['old31_by_equation_pattern']['ci95_points'])} ({x['old31_by_equation_pattern']['clusters']} clusters) | "
                  f"{x['old31_by_equation_pattern']['cluster_signflip_p']:.4f} |")
    md += ['', '## S3 Subgroups (points vs random mean)', '', '| Arm | new70 | old31 |', '|---|---|---|']
    for a in ('P', 'A2', 'B4'):
        g = s3[a]
        md.append(' | '.join([f'| {a}'] + [f"{g[k]['mean_points']:+.1f} [{g[k]['ci95_points'][0]:+.1f}, {g[k]['ci95_points'][1]:+.1f}], p={g[k]['wilcoxon_p']:.3g}" for k in ('new70', 'old31')]) + ' |')
    md += ['', '## S4 P vs zero-shot (shared conditions, 101 each)', '', '| Condition | P | B5 | P only | B5 only | p | Holm |', '|---|---|---|---|---|---|---|']
    md += [f"| {c} | {s4[c]['P']} | {s4[c]['B5']} | {s4[c]['P_only']} | {s4[c]['B5_only']} | {s4[c]['p']:.3g} | {s4[c]['p_holm']:.3g} |" for c in ZERO]
    t = s4['shared_three_conditions']
    md += [f"| all three | {t['P_total']}/303 | {t['B5_total']}/303 | | | Wilcoxon {t['wilcoxon']['p']:.3g} | |", '',
           '## S5 Random-seed spread', '', f"Random totals {res['S5_seed_spread']['random_totals']} (range {res['S5_seed_spread']['random_range_points']:.1f} points); "
           f"P is {res['S5_seed_spread']['P_minus_best_seed_points']:+.1f} points above the best seed and {res['S5_seed_spread']['P_minus_mean_points']:+.1f} above the mean.", '',
           '## S6 Leave-one-out pool check', '', f"{eligible} pool items have at least one other item with the same operation multiset. Share of the two picks with the same multiset:", '']
    md += [f"- {k}: {v:.3f}" for k, v in res['S6_leave_one_out']['share_of_picks_with_same_ops'].items()]
    (OUT / 'supplementary.md').write_text('\n'.join(md) + '\n')
    print(json.dumps({'written': ['reports/final/supplementary.json', 'reports/final/supplementary.md']}))


if __name__ == '__main__':
    main()
