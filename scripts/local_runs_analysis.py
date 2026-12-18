"""Analysis of the local confirmatory runs, fixed in docs/LOCAL_RUNS_PLAN.md (18 Dec 2026) before they ran.

Part A, dev set (101 questions): P-ur against P, against Urdu similarity (B4) and against the mean of the three random
seeds. Part B, held-out split (60 questions): P, B1 random, B4 Urdu similarity and B5 zero-shot, all on Gemma 3 1B.
Arms that have not run, or are incomplete, are reported as such and never filled in. Same parser, exact Wilcoxon,
clustered bootstrap and Holm-corrected McNemar as scripts/final_analysis.py.

    python scripts/local_runs_analysis.py     -> reports/final/local_runs.json and .md
"""
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import final_analysis as FA  # noqa: E402

OUT = ROOT / 'reports/final'
CONDS, ZERO = FA.CONDS, FA.ZERO_CONDS
TEST = 'data/processed/multimwp_v2_heldout/test.jsonl'
DEV_ARMS = {'Pur': ('results/multimwp_v2_gemma3_1b_structure_ur', 'structure_ur', 2, 'P-ur: Urdu draft + Urdu similarity')}
HELDOUT_ARMS = {
    'H_B1': ('results/multimwp_v2_heldout_gemma3_1b', 'random', 2, 'Held-out: random, seed 42'),
    'H_B4': ('results/multimwp_v2_heldout_gemma3_1b', 'similarity', 2, 'Held-out: raw Urdu similarity'),
    'H_B5': ('results/multimwp_v2_heldout_gemma3_1b_zeroshot', 'none', 0, 'Held-out: zero-shot'),
    'H_P': ('results/multimwp_v2_heldout_gemma3_1b_structure', 'structure', 2, 'Held-out: structure-aware (P)'),
}


def mcnemar_block(a, b, qids, conds):
    tests = {c: FA.paired(a, b, c, qids) for c in conds}
    for c, adj in zip(conds, FA.holm([tests[c]['p'] for c in conds])):
        tests[c]['p_holm'] = adj
    return tests


def versus(a_key, M, ref_keys, qids, cluster, conds=CONDS):
    """Per-question conditions solved: arm minus mean of reference arms; exact Wilcoxon + clustered bootstrap."""
    diffs = [sum(M[a_key][q][c] for c in conds) - sum(sum(M[r][q][c] for c in conds) for r in ref_keys) / len(ref_keys)
             for q in qids]
    ci = FA.cluster_bootstrap(diffs, [cluster[q] for q in qids])
    return {'arm': a_key, 'reference': ref_keys, 'conditions': list(conds),
            'mean_points': 100 * float(np.mean(diffs)) / len(conds), 'ci95_points': [100 * x / len(conds) for x in ci],
            'wilcoxon': FA.wilcoxon_exact([round(len(ref_keys) * x) for x in diffs]), 'n_clusters': len(set(cluster.values()))}


def collect(arms, dev_path):
    """Score each arm against dev_path. Returns (matrices of complete arms, status of every arm)."""
    FA.ARMS.update(arms)
    saved, FA.DEV = FA.DEV, dev_path
    try:
        M, status = {}, {}
        for key, (_, _, shots, _) in FA.ARMS.items():
            if key not in arms and dev_path != saved:
                continue
            res = FA.score(key)
            if res is None or res['status'] != 'complete':
                status[key] = 'not run' if res is None else 'incomplete'
                continue
            M[key] = FA.matrix(res['rows'], ZERO if shots == 0 else CONDS)
            status[key] = 'complete'
        return M, status
    finally:
        FA.DEV = saved
        for key in arms:
            FA.ARMS.pop(key, None)


def accuracy(M, qids):
    out = {}
    for k, m in M.items():
        conds = ZERO if (DEV_ARMS | HELDOUT_ARMS | FA.ARMS).get(k, (0, 0, 2))[2] == 0 else CONDS
        out[k] = {c: sum(m[q][c] for q in qids) for c in conds}
        out[k]['total'] = sum(out[k].values())
        out[k]['of'] = len(qids) * len(conds)
    return out


def main():
    out = {'note': 'Local confirmatory runs; analysis fixed in docs/LOCAL_RUNS_PLAN.md before running.'}
    dev = FA.load(ROOT / FA.DEV)
    qids = [d['id'] for d in dev]
    family = {d['id']: d.get('family') or f'old:{d["id"]}' for d in dev}
    M, status = collect(DEV_ARMS, FA.DEV)
    out['dev'] = {'status': {k: status[k] for k in DEV_ARMS}}
    if 'Pur' in M:
        out['dev'].update({'accuracy': accuracy({k: M[k] for k in ('Pur', 'P', 'B4')}, qids),
                           'Pur_vs_random_mean': versus('Pur', M, ['B1', 'B2', 'B3'], qids, family),
                           'Pur_vs_B4': versus('Pur', M, ['B4'], qids, family),
                           'mcnemar_Pur_vs_P': mcnemar_block(M['Pur'], M['P'], qids, CONDS),
                           'mcnemar_Pur_vs_B4': mcnemar_block(M['Pur'], M['B4'], qids, CONDS)})

    test = FA.load(ROOT / TEST)
    tids = [t['id'] for t in test]
    group = {t['id']: t['group'] for t in test}
    H, hstatus = collect(HELDOUT_ARMS, TEST)
    out['heldout'] = {'status': hstatus, 'accuracy': accuracy(H, tids)}
    if {'H_P', 'H_B1'} <= set(H):
        out['heldout']['primary_P_vs_random'] = versus('H_P', H, ['H_B1'], tids, group)
    if {'H_P', 'H_B4'} <= set(H):
        out['heldout']['P_vs_B4'] = versus('H_P', H, ['H_B4'], tids, group)
        out['heldout']['mcnemar_P_vs_B4'] = mcnemar_block(H['H_P'], H['H_B4'], tids, CONDS)
    if {'H_B4', 'H_B1'} <= set(H):
        out['heldout']['B4_vs_random'] = versus('H_B4', H, ['H_B1'], tids, group)
    if {'H_P', 'H_B5'} <= set(H):
        out['heldout']['P_vs_B5'] = versus('H_P', H, ['H_B5'], tids, group, ZERO)
        out['heldout']['mcnemar_P_vs_B5'] = mcnemar_block(H['H_P'], H['H_B5'], tids, ZERO)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'local_runs.json').write_text(json.dumps(out, indent=1, sort_keys=True) + '\n')
    (OUT / 'local_runs.md').write_text(markdown(out))
    print(json.dumps({'dev': out['dev']['status'], 'heldout': hstatus}))


def markdown(out):
    fp = lambda p: '<0.001' if p < 0.001 else f'{p:.3f}'
    labels = {**{k: v[3] for k, v in DEV_ARMS.items()}, 'P': 'P (dev, existing)', 'B4': 'Urdu similarity (dev, existing)',
              **{k: v[3] for k, v in HELDOUT_ARMS.items()}}
    md = ['# Local confirmatory runs', '', 'Generated by `scripts/local_runs_analysis.py`. Plan fixed before running: '
          '`docs/LOCAL_RUNS_PLAN.md`.', '']
    for part, title in (('dev', 'A. Dev set (101 questions): P-ur'), ('heldout', 'B. Held-out split (60 questions)')):
        block = out[part]
        md += [f'## {title}', '', 'Status: ' + ', '.join(f'{labels.get(k, k)}: {v}' for k, v in block['status'].items()), '']
        if block.get('accuracy'):
            md += ['| Arm | U-U-U | U-U-E | U-E-E | E-E-E | Total |', '|---|---|---|---|---|---|']
            for k, a in block['accuracy'].items():
                md.append(f'| {labels.get(k, k)} | ' + ' | '.join(str(a.get(c, '—')) for c in CONDS)
                          + f" | {a['total']}/{a['of']} |")
            md.append('')
        for key, value in sorted(block.items()):
            if isinstance(value, dict) and 'mean_points' in value:
                md.append(f"- **{key}** ({', '.join(value['conditions'])}): {value['mean_points']:+.1f} points, "
                          f"95% CI [{value['ci95_points'][0]:+.1f}, {value['ci95_points'][1]:+.1f}] "
                          f"({value['n_clusters']} clusters), exact Wilcoxon p = {fp(value['wilcoxon']['p'])}")
            elif key.startswith('mcnemar'):
                md.append(f'- **{key}** (first only / second only, Holm p): '
                          + '; '.join(f"{c} {v['first_only']}/{v['second_only']} ({fp(v['p_holm'])})" for c, v in value.items()))
        md.append('')
    return '\n'.join(md)


if __name__ == '__main__':
    main()
