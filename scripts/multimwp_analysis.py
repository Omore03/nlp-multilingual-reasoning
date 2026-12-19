"""Tables for the MultiMWP v1 report, built only from evaluated, manifest-checked runs.

Writes reports/multimwp_full/generated_tables.tex and reports/multimwp_full/numbers.json.
"""
import importlib.util
import json
from math import comb, sqrt
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'reports/multimwp_full'
CONDS = ('U-U-U', 'U-U-E', 'U-E-E', 'E-E-E')
_s = importlib.util.spec_from_file_location('eb', ROOT / 'scripts/error_breakdown.py')
eb = importlib.util.module_from_spec(_s)
_s.loader.exec_module(eb)

RUNS = {  # key: (folder, label)
    '4b_two': ('results/multimwp_gemma3_4b', 'Gemma 3 4B two-shot'),
    '4b_zero': ('results/multimwp_gemma3_4b_zeroshot', 'Gemma 3 4B zero-shot'),
    '4b_s43': ('results/multimwp_gemma3_4b_seed43', 'Gemma 3 4B random seed 43'),
    '4b_s44': ('results/multimwp_gemma3_4b_seed44', 'Gemma 3 4B random seed 44'),
    '1b_two': ('results/multimwp_gemma3_1b', 'Gemma 3 1B two-shot'),
    '1b_zero': ('results/multimwp_gemma3_1b_zeroshot', 'Gemma 3 1B zero-shot'),
    '1b_s43': ('results/multimwp_gemma3_1b_seed43', 'Gemma 3 1B random seed 43'),
    '1b_s44': ('results/multimwp_gemma3_1b_seed44', 'Gemma 3 1B random seed 44'),
    'g4b_two': ('results/gemma3_4b', 'GSM8K 4B two-shot'),
    'g4b_zero': ('results/gemma3_4b_zeroshot', 'GSM8K 4B zero-shot'),
    'g4b_s43': ('results/gemma3_4b_seed43', 'GSM8K 4B seed 43'),
    'g4b_s44': ('results/gemma3_4b_seed44', 'GSM8K 4B seed 44'),
    'g1b_two': ('results/gemma3_1b', 'GSM8K 1B two-shot'),
    'g1b_zero': ('results/gemma3_1b_zeroshot', 'GSM8K 1B zero-shot'),
}


def load(path):
    return [json.loads(l) for l in Path(path).read_text(encoding='utf-8').splitlines() if l.strip()]


def mcnemar(b, c):
    n = b + c
    return 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, k) for k in range(min(b, c) + 1)) / 2 ** n)


def wilson(k, n, z=1.96):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return round(100 * (c - h)), round(100 * (c + h))


def fp(p):
    return '$<$0.001' if p < 0.001 else f'{p:.3f}'


def run(key):
    folder = ROOT / RUNS[key][0]
    rec = json.loads((folder / 'pilot_reconciliation.json').read_text())
    if not (rec.get('complete') and rec.get('research_eligible')):
        raise ValueError(f'{folder} is not a complete, manifest-checked run')
    ev = load(folder / 'pilot_evaluated.jsonl')
    raw = {r['record_id']: r for r in load(folder / 'pilot_raw.jsonl')}
    for r in ev:
        r['_raw'] = raw[r['record_id']]
    return rec, ev


def cell(ev, strategy, cond):
    return {r['question_id']: r for r in ev if r['strategy'] == strategy and r['condition'] == cond}


def acc_table(keys, strategies):
    lines = []
    for key in keys:
        rec, ev = run(key)
        for s in strategies:
            rows = [r for r in ev if r['strategy'] == s]
            if not rows:
                continue
            vals = []
            for c in CONDS:
                x = cell(ev, s, c)
                vals.append(f"{sum(r['correct'] for r in x.values())}/{len(x)}" if x else '--')
            tot = f"{sum(r['correct'] for r in rows)}/{len(rows)}"
            lines.append(f"{RUNS[key][1]} & {s if s != 'none' else 'zero-shot'} & " + ' & '.join(vals) + f' & {tot} \\\\')
    return lines


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    nums, tex = {}, []
    # 1. main accuracy table with Wilson CIs
    tex += ['% Table: main MultiMWP accuracy', r'\begin{table}[h]\centering\small',
            r'\caption{MultiMWP v1 accuracy, correct out of 31 per cell (95\% Wilson interval). PF: parse failures; cut: reached the 2048-token limit.}',
            r'\label{tab:main}', r'\begin{tabular}{lllrrrr}', r'\toprule',
            r'Model & Method & Condition & Correct & 95\% CI & PF & Cut \\', r'\midrule']
    for m in ('4b', '1b'):
        for key, s in ((f'{m}_two', 'random'), (f'{m}_two', 'similarity'), (f'{m}_zero', 'none')):
            rec, ev = run(key)
            for c in CONDS:
                x = cell(ev, s, c)
                if not x:
                    continue
                k = sum(r['correct'] for r in x.values())
                pf = sum(r['parse_status'] != 'ok' for r in x.values())
                cut = sum(r['_raw'].get('finish_reason') == 'length' for r in x.values())
                lo, hi = wilson(k, len(x))
                nums[f'{key}_{s}_{c}'] = k
                tex.append(f"{'Gemma 3 ' + m.upper()} & {s if s != 'none' else 'zero-shot'} & {c} & {k}/{len(x)} & {lo}--{hi}\\% & {pf} & {cut} \\\\")
        tex.append(r'\midrule' if m == '4b' else r'\bottomrule')
    tex += [r'\end{tabular}', r'\end{table}', '']
    # 2. similarity vs random (paired), random seed spread
    tex += ['% Table: similarity vs random', r'\begin{table}[h]\centering\small',
            r'\caption{Similarity minus random (seed 42), paired by question. $b$: solved only with similarity; $c$: solved only with random; $p$: exact two-sided McNemar.}',
            r'\label{tab:simrand}', r'\begin{tabular}{llrrrr}', r'\toprule',
            r'Model & Condition & Difference (questions) & $b$ & $c$ & $p$ \\', r'\midrule']
    for m in ('4b', '1b'):
        rec, ev = run(f'{m}_two')
        tb = tc = 0
        for c in CONDS:
            sim, ran = cell(ev, 'similarity', c), cell(ev, 'random', c)
            b = sum(sim[q]['correct'] and not ran[q]['correct'] for q in sim)
            cc = sum(ran[q]['correct'] and not sim[q]['correct'] for q in sim)
            tb += b
            tc += cc
            nums[f'{m}_simrand_{c}'] = [b, cc, mcnemar(b, cc)]
            tex.append(f"Gemma 3 {m.upper()} & {c} & {b - cc:+d} & {b} & {cc} & {fp(mcnemar(b, cc))} \\\\")
        nums[f'{m}_simrand_all'] = [tb, tc, mcnemar(tb, tc)]
        tex.append(f"Gemma 3 {m.upper()} & all 124 & {tb - tc:+d} & {tb} & {tc} & {fp(mcnemar(tb, tc))} \\\\")
        tex.append(r'\midrule' if m == '4b' else r'\bottomrule')
    tex += [r'\end{tabular}', r'\end{table}', '']
    tex += ['% Table: seed spread', r'\begin{table}[h]\centering\small',
            r'\caption{Random selection across three selection seeds (generation seed fixed at 42) against similarity. Correct out of 31 (total out of 124).}',
            r'\label{tab:seeds}', r'\begin{tabular}{llrrrrr}', r'\toprule',
            r'Model & Condition & Random 42 & Random 43 & Random 44 & Random range & Similarity \\', r'\midrule']
    for m in ('4b', '1b'):
        _, two = run(f'{m}_two')
        seeds = [two, run(f'{m}_s43')[1], run(f'{m}_s44')[1]]
        for c in CONDS + ('ALL',):
            f = (lambda r: True) if c == 'ALL' else (lambda r, c=c: r['condition'] == c)
            vals = [sum(r['correct'] for r in ev if r['strategy'] == 'random' and f(r)) for ev in seeds]
            sim = sum(r['correct'] for r in two if r['strategy'] == 'similarity' and f(r))
            nums[f'{m}_seeds_{c}'] = vals + [sim]
            tex.append(f"Gemma 3 {m.upper()} & {c} & " + ' & '.join(map(str, vals)) + f" & {min(vals)}--{max(vals)} & {sim} \\\\")
        tex.append(r'\midrule' if m == '4b' else r'\bottomrule')
    tex += [r'\end{tabular}', r'\end{table}', '']
    # 3. two-shot vs zero-shot, language pairs
    tex += ['% Table: examples vs none', r'\begin{table}[h]\centering\small',
            r'\caption{Two examples against none, paired by question (zero-shot U-U-E stands for both U-U-E and U-E-E). Cells: zero-shot / random / similarity, correct out of 31; $p$ for random vs zero-shot.}',
            r'\label{tab:zero}', r'\begin{tabular}{llrrrr}', r'\toprule',
            r'Model & Condition & Zero-shot & Random & Similarity & $p$ (random vs zero) \\', r'\midrule']
    for m in ('4b', '1b'):
        _, two = run(f'{m}_two')
        _, zero = run(f'{m}_zero')
        for c in CONDS:
            z = cell(zero, 'none', 'U-U-E' if c == 'U-E-E' else c)
            ra, si = cell(two, 'random', c), cell(two, 'similarity', c)
            b = sum(ra[q]['correct'] and not z[q]['correct'] for q in ra)
            cc = sum(z[q]['correct'] and not ra[q]['correct'] for q in ra)
            nums[f'{m}_zero_vs_random_{c}'] = [b, cc, mcnemar(b, cc)]
            tex.append(f"Gemma 3 {m.upper()} & {c} & {sum(r['correct'] for r in z.values())} & "
                       f"{sum(r['correct'] for r in ra.values())} & {sum(r['correct'] for r in si.values())} & {fp(mcnemar(b, cc))} \\\\")
        tex.append(r'\midrule' if m == '4b' else r'\bottomrule')
    tex += [r'\end{tabular}', r'\end{table}', '']
    tex += ['% Table: language', r'\begin{table}[h]\centering\small',
            r'\caption{Language effect, paired by question: E-E-E against U-U-U. $b$: solved only in E-E-E; $c$: solved only in U-U-U.}',
            r'\label{tab:lang}', r'\begin{tabular}{llrrrr}', r'\toprule',
            r'Model & Method & U-U-U & E-E-E & $b$ / $c$ & $p$ \\', r'\midrule']
    for m in ('4b', '1b'):
        for key, s in ((f'{m}_two', 'random'), (f'{m}_two', 'similarity'), (f'{m}_zero', 'none')):
            _, ev = run(key)
            u, e = cell(ev, s, 'U-U-U'), cell(ev, s, 'E-E-E')
            b = sum(e[q]['correct'] and not u[q]['correct'] for q in u)
            cc = sum(u[q]['correct'] and not e[q]['correct'] for q in u)
            nums[f'{m}_lang_{s}'] = [b, cc, mcnemar(b, cc)]
            tex.append(f"Gemma 3 {m.upper()} & {s if s != 'none' else 'zero-shot'} & {sum(r['correct'] for r in u.values())} & "
                       f"{sum(r['correct'] for r in e.values())} & {b} / {cc} & {fp(mcnemar(b, cc))} \\\\")
        tex.append(r'\midrule' if m == '4b' else r'\bottomrule')
    tex += [r'\end{tabular}', r'\end{table}', '']
    # 4. error breakdown
    tex += ['% Table: errors', r'\begin{table}[h]\centering\small',
            r'\caption{Error breakdown, pooled over strategies within each run (counts). Wrong: parsed wrong number; cut: 2048-token limit; unparsed: no or ambiguous marker; answer only: under 40 output tokens; off-language: solution mainly in the other script.}',
            r'\label{tab:errors}', r'\begin{tabular}{lllrrrrrr}', r'\toprule',
            r'Run & Condition & $n$ & Correct & Wrong & Cut & Unparsed & Answer only & Off-language \\', r'\midrule']
    for key in ('4b_two', '4b_zero', '1b_two', '1b_zero'):
        rows = [t for t in eb.breakdown(ROOT / RUNS[key][0] / 'pilot_evaluated.jsonl') if t['strategy'] == 'ALL' and t['condition'] != 'ALL']
        for t in rows:
            nums[f'{key}_err_{t["condition"]}'] = t
            tex.append(f"{RUNS[key][1]} & {t['condition']} & {t['n']} & {t['correct']} & {t['wrong_answer']} & {t['cut_off']} & "
                       f"{t['no_marker'] + t['ambiguous']} & {t['answer_only']} & {t['off_language']} \\\\")
        tex.append(r'\midrule' if key != '1b_zero' else r'\bottomrule')
    tex += [r'\end{tabular}', r'\end{table}', '']
    # 5. GSM8K vs MultiMWP accuracy (percent)
    tex += ['% Table: datasets', r'\begin{table}[h]\centering\small',
            r'\caption{Accuracy (\%) on the GSM8K pilot (10 questions per cell, parser v2) and MultiMWP v1 (31 questions per cell). Random uses selection seed 42.}',
            r'\label{tab:datasets}', r'\begin{tabular}{lllrrrr}', r'\toprule',
            r'Model & Method & Dataset & U-U-U & U-U-E & U-E-E & E-E-E \\', r'\midrule']
    for m in ('4b', '1b'):
        for s, k2, kz in (('random', '_two', '_zero'), ('similarity', '_two', '_zero'), ('none', '_zero', '_zero')):
            for ds, key in (('GSM8K', f'g{m}{k2 if s != "none" else kz}'), ('MultiMWP', f'{m}{k2 if s != "none" else kz}')):
                _, ev = run(key)
                vals = []
                for c in CONDS:
                    x = cell(ev, s, c)
                    vals.append(f"{round(100 * sum(r['correct'] for r in x.values()) / len(x))}" if x else '--')
                    if x:
                        nums[f'pct_{ds}_{m}_{s}_{c}'] = round(100 * sum(r['correct'] for r in x.values()) / len(x))
                tex.append(f"Gemma 3 {m.upper()} & {s if s != 'none' else 'zero-shot'} & {ds} & " + ' & '.join(vals) + r' \\')
        tex.append(r'\midrule' if m == '4b' else r'\bottomrule')
    tex += [r'\end{tabular}', r'\end{table}', '']
    # run provenance
    prov = []
    for key in [k for k in RUNS if not k.startswith('g')]:
        rec, ev = run(key)
        toks = [r['_raw']['usage']['completion_tokens'] for r in ev]
        prov.append((RUNS[key][1], RUNS[key][0], rec['unique_successful_scored'], rec['expected_configurations'],
                     sum(r['correct'] for r in ev), rec['failed_calls'], rec['run_id'][:12], rec['raw_sha256'][:16],
                     statistics.median(toks)))
    nums['provenance'] = prov
    tex += ['% Table: provenance', r'\begin{table}[h]\centering\scriptsize',
            r'\caption{MultiMWP runs: all complete and manifest-checked; failed attempts 0 in every run.}',
            r'\label{tab:prov}', r'\begin{tabular}{llrrrll}', r'\toprule',
            r'Run & Folder & Scored & Correct & Median tokens & run\_id & Raw SHA-256 (16) \\', r'\midrule']
    for lab, fol, n, exp, k, fail, rid, sha, med in prov:
        assert n == exp and fail == 0
        tex.append(f"{lab} & \\texttt{{{fol.replace('_', chr(92) + '_')}}} & {n}/{exp} & {k} & {med:g} & \\texttt{{{rid}}} & \\texttt{{{sha}}} \\\\")
    tex += [r'\bottomrule', r'\end{tabular}', r'\end{table}']
    (OUT / 'generated_tables.tex').write_text('\n'.join(tex) + '\n')
    (OUT / 'numbers.json').write_text(json.dumps(nums, indent=1, default=str))
    print('wrote', OUT / 'generated_tables.tex')


if __name__ == '__main__':
    main()
