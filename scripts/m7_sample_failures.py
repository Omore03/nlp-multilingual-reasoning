"""M7: reproducible sample of failed predictions from P (structure) and B4 (raw Urdu similarity),
with deterministic evidence flags for each item.

Sampling: for each arm and each of the four conditions, sort the incorrect records by question ID and draw
10 with random.Random(SEED) (all of them if fewer than 10). 2 arms x 4 conditions x 10 = 80 items.

Deterministic flags (no model, no judgement):
  truncated        finish_reason == 'length' or completion_tokens >= max_tokens
  repetition       some line of >= 12 characters occurs 3+ times
  parse_status     ok / missing / ambiguous from the scorer
  gold_in_response the gold number occurs somewhere in the response (format/extraction candidate)
  arithmetic_errors equations 'a op b [op c] = r' in the response whose left side does not evaluate to r
  gold_ops / response_ops   operation multisets of the intended calculation and of the response
  demo_numbers_copied numbers in the response that occur in a shown demonstration but not in the question
  response_script  mostly Urdu / English / mixed

The intended calculation for the 70 authored questions is `answer_expression` + `parameters` from the dev
file. For the 31 MultiMWP questions it is the source line of Simple-Equations.txt (blob
add269868075f8e31828280369cea09f4373226b, same as the v1 expansion manifest), copied to
data/review/m7_old31_equations.json. This is analysis-only use of gold data, after all runs finished;
it never reaches a selector or a prompt.

Usage:  python scripts/m7_sample_failures.py            -> reports/m7/sample.jsonl, reports/m7/sample_flags.csv
"""
from collections import Counter
import csv
import json
from pathlib import Path
import random
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.selection import structure as S  # noqa: E402

SEED = 20261219
PER_CELL = 10
CONDITIONS = ('U-U-U', 'U-U-E', 'U-E-E', 'E-E-E')
ARMS = {'P': ('results/multimwp_v2_gemma3_1b_structure/pilot_evaluated.jsonl', 'structure'),
        'B4': ('results/multimwp_v2_gemma3_1b/pilot_evaluated.jsonl', 'similarity')}
DATA = ROOT / 'data/processed/multimwp_v2'
OLD_EQ = ROOT / 'data/review/m7_old31_equations.json'
OUT = ROOT / 'reports/m7'
MAX_TOKENS = 2048
_NUM = re.compile(r'(?<![\w.])\d[\d,]*(?:\.\d+)?')


def jsonl(path):
    return [json.loads(l) for l in Path(path).read_text(encoding='utf-8').splitlines() if l.strip()]


def numbers(text):
    return {n.replace(',', '').rstrip('0').rstrip('.') if '.' in n else n.replace(',', '') for n in _NUM.findall(text or '')}


def intended(q, old_eq):
    if 'answer_expression' in q:
        expr = q['answer_expression']
        params = q['parameters'] if isinstance(q['parameters'], dict) else json.loads(q['parameters'])
        filled = re.sub(r'[a-z]', lambda m: str(params[m.group(0)]), expr)
        return f'{expr} with {params} -> {filled}', filled
    eq = old_eq[q['id']]
    return f'source equation: {eq}', eq.split('=', 1)[1].strip()


def ops_of_expression(expr):
    return dict(Counter(S._OPS[o] for o in re.findall(r'[-+*/×÷]', expr)))


def arithmetic_errors(text):
    bad = []
    cleaned = S._clean(text or '')
    for m in S._CHAIN.finditer(cleaned):
        lhs, rhs = m.group(1), m.group(2)
        before = cleaned[:m.start()].rstrip()
        if before.endswith(('-', '−', '–')):  # unary minus: '-5 + 18 = 13' is correct (fixed 18 Dec after adjudication)
            lhs = '-' + lhs
        expr = lhs.replace(',', '').replace('×', '*').replace('x', '*').replace('X', '*').replace('÷', '/') \
                  .replace('−', '-').replace('–', '-').replace('·', '*')
        try:
            value = eval(expr, {'__builtins__': {}}, {})  # digits and + - * / only (regex-guaranteed)
        except ZeroDivisionError:
            continue
        if abs(value - float(rhs.replace(',', ''))) > 1e-6:
            bad.append(f'{lhs}={rhs} (true {value:g})')
    return bad


def script(text):
    ur = len(re.findall(r'[\u0600-\u06FF]', text or ''))
    en = len(re.findall(r'[A-Za-z]', text or ''))
    if ur + en == 0:
        return 'none'
    share = ur / (ur + en)
    return 'urdu' if share > 0.8 else 'english' if share < 0.2 else 'mixed'


def repetition(text):
    lines = [l.strip() for l in (text or '').splitlines() if len(l.strip()) >= 12]
    top = Counter(lines).most_common(1)
    return bool(top and top[0][1] >= 3)


def build():
    dev = {q['id']: q for q in jsonl(DATA / 'dev.jsonl')}
    pool = {d['id']: d for d in jsonl(DATA / 'demo_pool.jsonl')}
    old_eq = json.loads(OLD_EQ.read_text())['equations']
    rng = random.Random(SEED)
    items = []
    for arm, (path, strategy) in ARMS.items():
        rows = [r for r in jsonl(ROOT / path) if r['strategy'] == strategy and r['status'] == 'success']
        for cond in CONDITIONS:
            failed = sorted((r for r in rows if r['condition'] == cond and not r['correct']),
                            key=lambda r: r['question_id'])
            picked = failed if len(failed) <= PER_CELL else rng.sample(failed, PER_CELL)
            for r in sorted(picked, key=lambda r: r['question_id']):
                q = dev[r['question_id']]
                calc_text, calc_expr = intended(q, old_eq)
                resp = r['raw_response'] or ''
                demo_nums = set().union(*(numbers(pool[d]['question_en']) for d in r['demo_ids']))
                ops_r, n_r = S.operations(resp)
                comp = (r.get('usage') or {}).get('completion_tokens')
                items.append({
                    'item_id': f'{arm}|{cond}|{q["id"]}', 'arm': arm, 'strategy': strategy, 'condition': cond,
                    'question_id': q['id'], 'group': 'new70' if 'family' in q else 'old31',
                    'family': q.get('family', 'old:' + q['id']),
                    'question_en': q['question_en'], 'question_ur': q['question_ur'],
                    'gold_answer': r['gold_answer'], 'intended_calculation': calc_text,
                    'prediction': r['prediction'], 'parse_status': r['parse_status'], 'parse_detail': r['parse_detail'],
                    'finish_reason': r.get('finish_reason'), 'completion_tokens': comp,
                    'demo_ids': r['demo_ids'],
                    'demos': [{'id': d, 'question_en': pool[d]['question_en'], 'reasoning_en': pool[d]['reasoning_en'],
                               'answer': pool[d]['answer']} for d in r['demo_ids']],
                    'raw_response': resp,
                    'flags': {
                        'truncated': r.get('finish_reason') == 'length' or (comp or 0) >= MAX_TOKENS,
                        'repetition': repetition(resp),
                        'gold_in_response': r['gold_answer'] in numbers(resp),
                        'arithmetic_errors': arithmetic_errors(resp),
                        'gold_ops': ops_of_expression(calc_expr),
                        'response_ops': dict(ops_r) if ops_r else None, 'response_steps': n_r,
                        'demo_numbers_copied': sorted(numbers(resp) & demo_nums - numbers(q['question_en'])),
                        'response_script': script(resp)}})
    return items


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    items = build()
    with open(OUT / 'sample.jsonl', 'w', encoding='utf-8') as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + '\n')
    with open(OUT / 'sample_flags.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['item_id', 'arm', 'condition', 'question_id', 'group', 'gold', 'prediction', 'parse_status',
                    'truncated', 'repetition', 'gold_in_response', 'n_arithmetic_errors', 'gold_ops', 'response_ops',
                    'demo_numbers_copied', 'response_script'])
        for it in items:
            fl = it['flags']
            w.writerow([it['item_id'], it['arm'], it['condition'], it['question_id'], it['group'], it['gold_answer'],
                        it['prediction'], it['parse_status'], fl['truncated'], fl['repetition'], fl['gold_in_response'],
                        len(fl['arithmetic_errors']), json.dumps(fl['gold_ops']), json.dumps(fl['response_ops']),
                        ' '.join(fl['demo_numbers_copied']), fl['response_script']])
    print(json.dumps({'items': len(items), 'by_arm_condition': Counter(f"{i['arm']}:{i['condition']}" for i in items)}))


if __name__ == '__main__':
    main()
