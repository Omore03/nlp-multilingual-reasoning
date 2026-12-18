"""LaTeX tables for the final report, generated only from committed outputs:
reports/final/numbers.json, reports/final/supplementary.json, reports/final/audit.json, reports/m7/table_errors.tex.

    python scripts/make_report_tables.py   -> report_final/generated/*.tex
"""
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'report_final/generated'
CONDS = ('U-U-U', 'U-U-E', 'U-E-E', 'E-E-E')
LABEL = {'B1': 'Random, seed 42', 'B2': 'Random, seed 43', 'B3': 'Random, seed 44', 'B4': 'Urdu similarity',
         'B5': 'Zero-shot', 'A1': 'Masked similarity', 'A2': 'Structure + masked sim.', 'P': 'Proposed (P)'}


def fp(p):
    return '$<$0.001' if p < 0.001 else f'{p:.3f}'


def table(name, caption, label, spec, header, rows, star=False):
    env = 'table*' if star else 'table'
    body = [rf'\begin{{{env}}}[t]', r'\centering', r'\small', rf'\caption{{{caption}}}', rf'\label{{{label}}}',
            rf'\begin{{tabular}}{{{spec}}}', r'\toprule', header + r' \\', r'\midrule', *[r + r' \\' for r in rows],
            r'\bottomrule', r'\end{tabular}', rf'\end{{{env}}}']
    (OUT / f'{name}.tex').write_text('\n'.join(body) + '\n')


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    n = json.loads((ROOT / 'reports/final/numbers.json').read_text())
    sup = json.loads((ROOT / 'reports/final/supplementary.json').read_text())
    aud = json.loads((ROOT / 'reports/final/audit.json').read_text())
    d = aud['dataset']

    table('tab_dataset', 'MultiMWP v2 data used in the final experiments.', 'tab:dataset', 'lr', 'Item & Count', [
        f"Demonstration pool (verified, bilingual) & {d['pool']}",
        f"\\quad single-step / multi-step & {d['pool_steps']['single']} / {d['pool_steps']['multi']}",
        f"Development questions & {d['dev']}",
        f"\\quad original MultiMWP / newly authored & {d['dev_groups']['old31']} / {d['dev_groups']['new70']}",
        f"\\quad authored template families (5 variants each) & {d['families']}",
        f"Approved text corrections (v1 $\\rightarrow$ v2) & {d['corrections_approved']}"])

    table('tab_arms', 'Experimental arms. All use Gemma 3 1B (Ollama, Q4\\_K\\_M), temperature 0, generation seed 42.',
          'tab:arms', 'llrr', 'Arm & Selection & Shots & Responses', [
              f"{k} & {LABEL[k]} & {2 if k != 'B5' else 0} & {aud['runs'][k]['records']}" for k in
              ('B1', 'B2', 'B3', 'B4', 'B5', 'A1', 'A2', 'P')] + [f"\\multicolumn{{3}}{{l}}{{Total}} & {aud['runs']['_total_records']}"])

    acc = n['accuracy']
    rows = []
    for k in ('B1', 'B2', 'B3', 'B4', 'A1', 'A2', 'P', 'B5'):
        cells = [str(acc[k].get(c, '--')) for c in CONDS]
        denom = 303 if k == 'B5' else 404
        rows.append(f"{LABEL[k]} & " + ' & '.join(cells) + f" & {acc[k]['total']}/{denom} ({100 * acc[k]['total'] / denom:.1f}\\%)")
    table('tab_accuracy', 'Correct answers out of 101 per condition (question--examples--instructions language). '
          'Zero-shot has no examples, so U-E-E does not apply and its total is out of 303.',
          'tab:accuracy', 'lrrrrl', 'Arm & U-U-U & U-U-E & U-E-E & E-E-E & Total', rows, star=True)

    rows = []
    for k in ('P', 'A2', 'A1', 'B4'):
        p = n['primary'][k]
        s2 = sup['S2_clustering'][k]['old31_by_equation_pattern']
        rows.append(f"{LABEL[k]} & {p['mean_diff_points']:+.1f} & [{p['ci95_points'][0]:+.1f}, {p['ci95_points'][1]:+.1f}] & "
                    f"{fp(p['wilcoxon']['p'])} & [{s2['ci95_points'][0]:+.1f}, {s2['ci95_points'][1]:+.1f}]")
    table('tab_primary', 'Primary test: accuracy points relative to the mean of the three random seeds (conditions solved '
          'per question). CI: family-clustered bootstrap (predetermined). Last column: supplementary post-hoc CI with the '
          'original 31 questions clustered by equation pattern.', 'tab:primary', 'lrrrr',
          'Arm & $\\Delta$ & 95\\% CI & Wilcoxon $p$ & CI (suppl.)', rows, star=True)

    rows = []
    for step, t in n['ablation'].items():
        a, b = step.split('_vs_')
        rows.append(f"{a} $\\rightarrow$ {b} & " + ' & '.join(f"{t[c]['first_only']}/{t[c]['second_only']} ({fp(t[c]['p'])})" for c in CONDS))
    table('tab_ablation', 'Ablation chain: questions solved only by the later arm / only by the earlier arm, with exact '
          'McNemar $p$ (uncorrected).', 'tab:ablation', 'lrrrr', 'Step & U-U-U & U-U-E & U-E-E & E-E-E', rows, star=True)

    rows = []
    for comp in ('P_vs_B4', 'P_vs_B1', 'P_vs_B2', 'P_vs_B3'):
        t = n['secondary'][comp]
        rows.append(comp.replace('_vs_', ' vs ') + ' & ' + ' & '.join(f"{t[c]['first_only']}/{t[c]['second_only']} ({fp(t[c]['p_holm'])})" for c in CONDS))
    s4 = sup['S4_P_vs_zero_shot']
    rows.append('P vs B5$^\\dagger$ & ' + ' & '.join(
        f"{s4[c]['P_only']}/{s4[c]['B5_only']} ({fp(s4[c]['p_holm'])})" if c in s4 else '--' for c in CONDS))
    table('tab_mcnemar', 'Per-condition paired comparisons: P only / other only, exact McNemar with Holm correction over '
          'conditions. $^\\dagger$Supplementary, post-hoc (three shared conditions).', 'tab:mcnemar', 'lrrrr',
          'Comparison & U-U-U & U-U-E & U-E-E & E-E-E', rows, star=True)

    shutil.copy(ROOT / 'reports/m7/table_errors.tex', OUT / 'tab_errors.tex')
    print(sorted(p.name for p in OUT.glob('*.tex')))


if __name__ == '__main__':
    main()
