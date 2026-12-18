"""M7: merge the two independent AI-assisted reviews and the adjudication into the final annotation set,
and write the summary tables.

Inputs:  reports/m7/sample.jsonl (scripts/m7_sample_failures.py)
         reports/m7/reviews/reviewer_A.jsonl, reviewer_B.jsonl, adjudication.jsonl
Outputs: reports/m7/annotations.jsonl, annotations.csv, summary.json, tables.md, table_errors.tex

Review method recorded per item: 'agreed' (both AI reviewers gave the same primary) or 'adjudicated'
(a third AI pass decided). These fields describe the initial review.
The project owner's approval in reviews/approved.json applies to the exact reviewed sample.
"""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
M7 = ROOT / 'reports/m7'
CATS = ['wrong_operation', 'wrong_structure', 'arithmetic', 'urdu_comprehension', 'demo_copy',
        'extraction_format', 'truncation_repetition', 'multiple', 'other']
NAMES = {'wrong_operation': 'Wrong operation', 'wrong_structure': 'Wrong reasoning structure', 'arithmetic': 'Arithmetic',
         'urdu_comprehension': 'Urdu comprehension', 'demo_copy': 'Copied from example',
         'extraction_format': 'Extraction / format', 'truncation_repetition': 'Truncation / repetition',
         'multiple': 'Multiple', 'other': 'Other / ambiguous'}
CONDS = ('U-U-U', 'U-U-E', 'U-E-E', 'E-E-E')


def jsonl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding='utf-8').splitlines() if l.strip()]


def kappa(a, b):
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in ca) / n ** 2
    return (po - pe) / (1 - pe)


def main():
    sample = jsonl(M7 / 'sample.jsonl')
    A, B = jsonl(M7 / 'reviews/reviewer_A.jsonl'), jsonl(M7 / 'reviews/reviewer_B.jsonl')
    adj = {r['item_id']: r for r in jsonl(M7 / 'reviews/adjudication.jsonl')}
    assert [s['item_id'] for s in sample] == [a['item_id'] for a in A] == [b['item_id'] for b in B]
    approved = json.loads((M7 / 'reviews/approved.json').read_text(encoding='utf-8'))
    if hashlib.sha256((M7 / 'sample.jsonl').read_bytes()).hexdigest() != approved['sample_sha256']:
        raise ValueError('Sample differs from the reviewed responses')
    decisions = {d['item_id']: d for d in approved['items']}
    if len(decisions) != len(approved['items']) or len(decisions) != 80 or set(decisions) != {s['item_id'] for s in sample}:
        raise ValueError('Expected one decision per reviewed item')
    rows = []
    for s, a, b in zip(sample, A, B):
        for r in (a, b):
            assert r['primary'] in CATS and (r['secondary'] in CATS or r['secondary'] is None), r
        if a['primary'] == b['primary']:
            assert s['item_id'] not in adj
            sec = a['secondary'] if a['secondary'] == b['secondary'] else (a['secondary'] or b['secondary'])
            conf = min((a['confidence'], b['confidence']), key=['low', 'medium', 'high'].index)
            final = {'final_primary': a['primary'], 'final_secondary': sec, 'confidence': conf, 'review_method': 'agreed',
                     'evidence': a['evidence'], 'evidence_second_reviewer': b['evidence']}
        else:
            d = adj[s['item_id']]
            final = {'final_primary': d['final_primary'], 'final_secondary': d['final_secondary'],
                     'confidence': d['confidence'], 'review_method': 'adjudicated', 'evidence': d['rationale'],
                     'evidence_second_reviewer': None}
        decision = decisions[s['item_id']]
        primary, secondary = decision['primary'], decision['secondary']
        if primary not in CATS or not set(secondary) <= set(CATS) - {primary}:
            raise ValueError(f"Invalid decision for {s['item_id']}")
        final['initial_primary'] = final['final_primary']
        final['initial_secondary'] = final['final_secondary']
        final['final_primary'] = primary
        final['final_secondary'] = ' + '.join(secondary) or None
        final['review_note'] = decision.get('reason')
        if final['review_note']:
            final['evidence'] = final['review_note']
        rows.append({'item_id': s['item_id'], 'question_id': s['question_id'], 'arm': s['arm'], 'condition': s['condition'],
                     'group': s['group'], 'gold_answer': s['gold_answer'], 'prediction': s['prediction'],
                     'parse_status': s['parse_status'], 'finish_reason': s['finish_reason'],
                     'reviewer_A_primary': a['primary'], 'reviewer_B_primary': b['primary'], **final,
                     'annotation': 'Human-reviewed and approved after initial automated annotation'})
    assert len(adj) == sum(r['review_method'] == 'adjudicated' for r in rows)
    with open(M7 / 'annotations.jsonl', 'w', encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    with open(M7 / 'annotations.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    by_arm = {arm: Counter(r['final_primary'] for r in rows if r['arm'] == arm) for arm in ('P', 'B4')}
    by_cond = {arm: {c: Counter(r['final_primary'] for r in rows if r['arm'] == arm and r['condition'] == c) for c in CONDS}
               for arm in ('P', 'B4')}
    any_label = {arm: Counter(x for r in rows if r['arm'] == arm for x in [r['final_primary'], *decisions[r['item_id']]['secondary']])
                 for arm in ('P', 'B4')}
    summary = {'items': len(rows), 'human_reviewed': len(decisions), 'agreement_primary': sum(r['review_method'] == 'agreed' for r in rows),
               'cohen_kappa_primary': round(kappa([a['primary'] for a in A], [b['primary'] for b in B]), 3),
               'adjudicated': len(adj),
               'adjudication_matched': {'A': sum(adj[k]['final_primary'] == adj[k]['reviewer_A']['primary'] for k in adj),
                                        'B': sum(adj[k]['final_primary'] == adj[k]['reviewer_B']['primary'] for k in adj)},
               'confidence': dict(sorted(Counter(r['confidence'] for r in rows).items())),
               'by_arm': {k: dict(sorted(v.items())) for k, v in by_arm.items()},
               'by_arm_condition': {k: {c: dict(sorted(v.items())) for c, v in d.items()} for k, d in by_cond.items()},
               'primary_or_secondary': {k: dict(sorted(v.items())) for k, v in any_label.items()}}
    (M7 / 'summary.json').write_text(json.dumps(summary, indent=1) + '\n')

    md = ['# M7 error analysis tables', '', 'Generated by `scripts/m7_build_annotations.py`. All 80 classifications were reviewed and approved by the project owner.', '',
          f"Sample: 40 failures per arm, 10 per condition, seed in `scripts/m7_sample_failures.py`. "
          f"Initial primary-label agreement {summary['agreement_primary']}/80, Cohen's kappa {summary['cohen_kappa_primary']}; "
          f"{len(adj)} adjudicated.", '', '## Primary category, P vs B4', '', '| Category | P (n=40) | B4 (n=40) |', '|---|---|---|']
    md += [f'| {NAMES[c]} | {by_arm["P"][c]} | {by_arm["B4"][c]} |' for c in CATS]
    for arm in ('P', 'B4'):
        md += ['', f'## {arm}: primary category by condition (10 per condition)', '',
               '| Category | ' + ' | '.join(CONDS) + ' |', '|---|' + '---|' * 4]
        md += [f'| {NAMES[c]} | ' + ' | '.join(str(by_cond[arm][k][c]) for k in CONDS) + ' |' for c in CATS
               if any(by_cond[arm][k][c] for k in CONDS)]
    md += ['', '## Primary or secondary label (an item can have multiple labels)', '', '| Category | P | B4 |', '|---|---|---|']
    md += [f'| {NAMES[c]} | {any_label["P"][c]} | {any_label["B4"][c]} |' for c in CATS]
    (M7 / 'tables.md').write_text('\n'.join(md) + '\n')

    tex = [r'\begin{table}[t]', r'\centering', r'\caption{Primary error category of sampled failures (40 per arm, 10 per condition).}',
           r'\label{tab:errors}', r'\begin{tabular}{lrr}', r'\toprule', r'Category & P & B4 \\', r'\midrule']
    tex += [f'{NAMES[c]} & {by_arm["P"][c]} & {by_arm["B4"][c]} \\\\' for c in CATS]
    tex += [r'\bottomrule', r'\end{tabular}', r'\end{table}']
    (M7 / 'table_errors.tex').write_text('\n'.join(tex) + '\n')
    print(json.dumps({k: summary[k] for k in ('items', 'agreement_primary', 'cohen_kappa_primary', 'adjudicated', 'by_arm')}))


if __name__ == '__main__':
    main()
