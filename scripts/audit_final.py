"""Independent audit of the final MultiMWP v2 dataset and the eight Gemma 3 1B experiment arms.

Checks only; writes reports/final/audit.json and exits non-zero if any check fails. It does not rescore with
the runner's report module: correctness is recomputed here with src.evaluation.metrics.score_record on the
raw journals and compared with pilot_evaluated.jsonl and reports/final/numbers.json.

    python scripts/audit_final.py
"""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.evaluation.metrics import gold_answers, score_record  # noqa: E402
from src.prompting.templates import TEMPLATE_VERSION, build_prompt, build_zero_shot_prompt  # noqa: E402

V1, V2 = ROOT / 'data/processed/multimwp_v1', ROOT / 'data/processed/multimwp_v2'
DIGEST = '97558784bdc9175075a72655bf360b15da17df6b3b9e5182af9f8c0c8e58ba7c'
DECODING = {'max_tokens': 2048, 'num_ctx': 4096, 'seed': 42, 'temperature': 0, 'top_p': 1}
CONDS = ('U-U-U', 'U-U-E', 'U-E-E', 'E-E-E')
ZERO = ('U-U-U', 'U-U-E', 'E-E-E')
ARMS = {  # arm: (folder, strategy, selection seed, frozen plan file, shots)
    'B1': ('multimwp_v2_gemma3_1b', 'random', 42, 'multimwp_v2_plan.json', 2),
    'B4': ('multimwp_v2_gemma3_1b', 'similarity', 42, 'multimwp_v2_plan.json', 2),
    'B2': ('multimwp_v2_gemma3_1b_seed43', 'random', 43, 'multimwp_v2_plan.json', 2),
    'B3': ('multimwp_v2_gemma3_1b_seed44', 'random', 44, 'multimwp_v2_plan.json', 2),
    'B5': ('multimwp_v2_gemma3_1b_zeroshot', 'none', 42, None, 0),
    'P': ('multimwp_v2_gemma3_1b_structure', 'structure', 42, 'multimwp_v2_structure_plan.json', 2),
    'A1': ('multimwp_v2_gemma3_1b_maskedsim', 'masked_similarity', 42, 'multimwp_v2_structure_plan.json', 2),
    'A2': ('multimwp_v2_gemma3_1b_structure_nommr', 'structure_nommr', 42, 'multimwp_v2_structure_plan.json', 2),
}
_NUM = re.compile(r'\d+(?:\.\d+)?')
failures = []


def check(ok, msg):
    if not ok:
        failures.append(msg)
    return bool(ok)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def jsonl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding='utf-8').splitlines() if l.strip()]


def numset(text):
    return Counter(_NUM.findall(text.replace(',', '')))


def audit_dataset():
    pool, dev = jsonl(V2 / 'demo_pool.jsonl'), jsonl(V2 / 'dev.jsonl')
    man = json.loads((V2 / 'manifest.json').read_text())
    corr = json.loads((V2 / 'corrections.json').read_text())
    corr = corr['corrections'] if isinstance(corr, dict) else corr
    out = {'pool': len(pool), 'dev': len(dev)}
    check(len(pool) == 240 and len(dev) == 101, 'v2 sizes')
    ids = [r['id'] for r in pool + dev]
    check(len(ids) == len(set(ids)), 'duplicate IDs')
    check(not {r['id'] for r in pool} & {r['id'] for r in dev}, 'pool/dev overlap')
    check(all(r['verified'] is True for r in pool), 'unverified demonstration')
    steps = Counter('multi' if len(re.findall(r'=', r['reasoning_en'])) > 1 else 'single' for r in pool)
    out['pool_steps'] = dict(steps)
    out['dev_groups'] = dict(Counter('new70' if 'family' in r else 'old31' for r in dev))
    fam = Counter(r['family'] for r in dev if 'family' in r)
    out['families'] = len(fam)
    check(len(fam) == 14 and set(fam.values()) == {5}, 'expected 14 families x 5')
    check(out['dev_groups'] == {'old31': 31, 'new70': 70}, 'dev 31/70 split')
    check(all(r.get('review_status') == 'reviewed' and r.get('answer_review_status') == 'correct' for r in dev),
          'dev review metadata')
    # arithmetic: authored items from expression; pool from the last equation of reasoning
    for r in dev:
        if 'answer_expression' in r:
            p = r['parameters'] if isinstance(r['parameters'], dict) else json.loads(r['parameters'])
            val = eval(re.sub(r'[a-z]', lambda m: str(p[m.group(0)]), r['answer_expression']), {'__builtins__': {}})
            check(abs(val - float(r['answer'])) < 1e-9, f'arithmetic {r["id"]}')
    old_eq = json.loads((ROOT / 'data/review/m7_old31_equations.json').read_text())['equations']
    for qid, eq in old_eq.items():
        gold = next(r['answer'] for r in dev if r['id'] == qid)
        check(abs(eval(eq.split('=', 1)[1], {'__builtins__': {}}) - float(gold)) < 1e-9, f'source eq {qid}')
    for r in pool:
        last = re.findall(r'=\s*([\d.,]+)', r['reasoning_en'])
        check(last and float(last[-1].rstrip('.').replace(',', '')) == float(r['answer']), f'pool answer {r["id"]}')
    for r in pool + dev:
        check(numset(r['question_en']) == numset(r['question_ur']), f'EN/UR numbers {r["id"]}')
    # near-duplicate leakage: identical masked English text between pool and dev
    mask = lambda t: re.sub(r'\d+(?:\.\d+)?', 'N', t.lower())
    leak = {mask(r['question_en']) for r in pool} & {mask(r['question_en']) for r in dev}
    out['masked_text_pool_dev_collisions'] = len(leak)
    out['corrections'] = len(corr)
    out['corrections_approved'] = sum(1 for c in corr if c.get('approved'))
    check(out['corrections'] == 162 == out['corrections_approved'], '162 approved corrections')
    out['review'] = man.get('review')
    out['file_sha256'] = {f: sha(V2 / f) for f in ('demo_pool.jsonl', 'dev.jsonl', 'manifest.json', 'corrections.json')}
    # v1 frozen files unchanged since the commits that created them are checked by git; record hashes
    out['v1_sha256'] = {f: sha(V1 / f) for f in ('demo_pool.jsonl', 'dev.jsonl', 'dev_31_archive.jsonl')}
    return out, pool, dev


def audit_runs(pool, dev):
    accuracy = json.loads((ROOT / 'reports/final/numbers.json').read_text())['accuracy']
    return audit_arms(pool, dev, V2, 'dev.jsonl', ARMS, accuracy, 3131)


def audit_arms(pool, dev, dataset, questions_file, arms, accuracy, expected_records):
    gold = gold_answers(dev)
    qids = {r['id'] for r in dev}
    devsha, poolsha = sha(dataset / questions_file), sha(dataset / 'demo_pool.jsonl')
    plans = {}
    out = {}
    for arm, (folder, strat, seed, planfile, shots) in arms.items():
        d = ROOT / 'results' / folder
        raw, ev = jsonl(d / 'pilot_raw.jsonl'), jsonl(d / 'pilot_evaluated.jsonl')
        man = json.loads((d / 'pilot_raw.manifest.json').read_text())
        rec = json.loads((d / 'pilot_reconciliation.json').read_text())
        for suffix, field in [('raw.jsonl', 'raw_sha256'), ('evaluated.jsonl', 'evaluated_sha256'),
                              ('raw.manifest.json', 'manifest_sha256')]:
            if field in rec:
                check(sha(d / f'pilot_{suffix}') == rec[field], f'{arm} {field}')
        rows = [r for r in raw if r['strategy'] == strat]
        conds = ZERO if shots == 0 else CONDS
        a = {'records': len(rows)}
        keys = Counter((r['question_id'], r['condition']) for r in rows)
        check(set(keys) == {(q, c) for q in qids for c in conds}, f'{arm} coverage')
        check(all(v == 1 for v in keys.values()), f'{arm} duplicate configurations')
        check(all(r['status'] == 'success' for r in rows), f'{arm} non-success record')
        check(all(r['model_id'] == 'gemma3:1b' and r['inference_settings']['model_digest'] == DIGEST
                  and r['model_access_metadata']['digest'] == DIGEST for r in rows), f'{arm} model digest')
        check(all(r['inference_settings']['decoding'] == DECODING for r in rows), f'{arm} decoding')
        check(all(r['shot_count'] == shots and len(r['demo_ids']) == shots for r in rows), f'{arm} shots')
        check(all(r['data_fingerprints']['dev_path'] == devsha and r['data_fingerprints']['demo_path'] == poolsha
                  for r in rows), f'{arm} data fingerprints')
        check(all(r['seed'] == seed for r in rows), f'{arm} selection seed')
        check(all(r['question_id'] not in r['demo_ids'] for r in rows), f'{arm} self-demo')
        check(len({r['run_id'] for r in rows}) == 1, f'{arm} single run identity')
        check(all(r['template_version'] == (TEMPLATE_VERSION if shots else r['template_version']) for r in rows),
              f'{arm} template version')
        a['template_versions'] = sorted({r['template_version'] for r in rows})
        # every logged prompt is reproduced byte-for-byte by the current templates (runner 1.5.0 vs 1.6.0 check)
        pool_by_id, dev_by_id = {d['id']: d for d in pool}, {q['id']: q for q in dev}
        mism = sum(1 for r in rows if r['prompt'] != (
            build_zero_shot_prompt(dev_by_id[r['question_id']], r['condition']) if shots == 0 else
            build_prompt(dev_by_id[r['question_id']], [pool_by_id[i] for i in r['demo_ids']], r['condition'])))
        a['prompt_rebuild_mismatches'] = mism
        check(mism == 0, f'{arm} prompt rebuild mismatch')
        # same demonstrations for one question across all conditions
        per_q = defaultdict(set)
        for r in rows:
            per_q[r['question_id']].add(tuple(r['demo_ids']))
        check(all(len(v) == 1 for v in per_q.values()), f'{arm} demos differ across conditions')
        if planfile:
            if planfile not in plans:
                plans[planfile] = json.loads((ROOT / 'data/selection' / planfile).read_text())
            pairs = {(p['question_id'], p['strategy'], p['seed']): p['demo_ids'] for p in plans[planfile]['pairs']}
            check(all(r['demo_ids'] == pairs[(r['question_id'], strat, seed)] for r in rows), f'{arm} plan demos')
            check(man['identity']['selector']['frozen_plan_sha256'] == sha(ROOT / 'data/selection' / planfile), f'{arm} plan hash')
        # rescoring
        evk = {(r['question_id'], r['condition']): r for r in ev if r['strategy'] == strat}
        correct = Counter()
        for r in rows:
            s = score_record(r, gold[r['question_id']])
            e = evk[(r['question_id'], r['condition'])]
            check(e['raw_response'] == r['raw_response'] and e['correct'] == s['correct'], f'{arm} evaluated mismatch')
            correct[r['condition']] += s['correct']
        a['correct'] = {c: correct[c] for c in conds}
        a['total'] = sum(correct.values())
        exp = accuracy[arm]
        check(all(exp[c] == correct[c] for c in conds) and exp['total'] == a['total'], f'{arm} numbers.json')
        a['runner_version'] = man['identity']['runner_version']
        a['finish_reason'] = dict(Counter(r.get('finish_reason') for r in rows))
        a['parse_status'] = dict(Counter(r['parse_status'] for r in evk.values()))
        a['reconciliation_complete'] = rec.get('complete')
        check(rec.get('complete') is True, f'{arm} reconciliation incomplete')
        a['sha256'] = {f: sha(d / f) for f in ('pilot_raw.jsonl', 'pilot_evaluated.jsonl', 'pilot_raw.manifest.json',
                                               'pilot_reconciliation.json')}
        a['demo_use_top3'] = Counter(x for v in per_q.values() for t in v for x in t).most_common(3) if shots else []
        a['distinct_demos'] = len({x for v in per_q.values() for t in v for x in t}) if shots else 0
        out[arm] = a
    out['_total_records'] = sum(v['records'] for v in out.values())
    check(out['_total_records'] == expected_records, f'expected {expected_records} records')
    return out


def main():
    data, pool, dev = audit_dataset()
    runs = audit_runs(pool, dev)
    local = json.loads((ROOT / 'reports/final/local_runs.json').read_text())
    ur = {'Pur': ('multimwp_v2_gemma3_1b_structure_ur', 'structure_ur', 42, 'multimwp_v2_structure_ur_plan.json', 2)}
    held = ROOT / 'data/processed/multimwp_v2_heldout'
    base = 'multimwp_v2_heldout_gemma3_1b'
    plan = 'multimwp_v2_heldout_plan.json'
    arms = {'H_B1': (base, 'random', 42, plan, 2), 'H_B4': (base, 'similarity', 42, plan, 2),
            'H_B5': (base + '_zeroshot', 'none', 42, None, 0),
            'H_P': (base + '_structure', 'structure', 42, 'multimwp_v2_heldout_structure_plan.json', 2)}
    followup = {'dev': audit_arms(pool, dev, V2, 'dev.jsonl', ur, local['dev']['accuracy'], 404),
                'heldout': audit_arms(jsonl(held / 'demo_pool.jsonl'), jsonl(held / 'test.jsonl'), held, 'test.jsonl',
                                      arms, local['heldout']['accuracy'], 900)}
    result = {'local_runs': followup, 'dataset': data, 'runs': runs, 'failures': failures, 'passed': not failures}
    (ROOT / 'reports/final/audit.json').write_text(json.dumps(result, indent=1, ensure_ascii=False) + '\n')
    print(json.dumps({'passed': not failures, 'failures': failures[:20], 'records': runs['_total_records'] + sum(group['_total_records'] for group in followup.values())}))
    sys.exit(1 if failures else 0)


if __name__ == '__main__':
    main()
