"""Offline tests for the structure-aware selector (FINAL_PROJECT_README.md, module M3). No model or encoder."""
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import sys

import numpy as np
import pytest

from src.selection import structure as S
from src.selection import structure_adapter
from src.selection.multimwp_adapter import _digest
from src.selection.encoders import normalize_urdu

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from scripts import freeze_structure_selection as F  # noqa: E402

V2 = REPO / 'data/processed/multimwp_v2'


def load(name):
    return [json.loads(l) for l in (V2 / name).read_text(encoding='utf-8').splitlines() if l.strip()]


def test_pool_solutions_parse_to_correct_arithmetic():
    """Every pool solution yields steps whose arithmetic holds and whose last result is the answer."""
    for p in load('demo_pool.jsonl'):
        ops, n = S.operations(p['reasoning_en'])
        assert ops and n >= 1
        eqs = re.findall(r'(\d+(?:\.\d+)?) ([-+×÷]) (\d+(?:\.\d+)?) = (\d+(?:\.\d+)?)', p['reasoning_en'])
        assert len(eqs) == n
        for a, op, b, c in eqs:
            a, b, c = float(a), float(b), float(c)
            value = {'+': a + b, '-': a - b, '×': a * b, '÷': a / b}[op]
            assert abs(value - c) < 1e-6, p['id']
        assert float(eqs[-1][3]) == float(p['answer'])


def test_operation_extraction_on_draft_styles():
    assert S.operations('5 x 3 = 15, then 15 - 2 = 13') == (Counter({'*': 1, '-': 1}), 2)
    assert S.operations('(12 × 4) − 6 = 42') == (Counter({'*': 1, '-': 1}), 2)
    assert S.operations('$2.50 * 4 = $10.00') == (Counter({'*': 1}), 1)
    assert S.operations('35 - 6 - 3 - 4 = 22') == (Counter({'-': 3}), 3)
    assert S.operations('3 + 4 = 7. So 3 + 4 = 7.') == (Counter({'+': 1}), 1)  # repeated equation once
    assert S.operations('FINAL_ANSWER: 12') == (None, 0)
    assert S.operations(r'$5 \text{ newspapers/hour} \times 2 \text{ hours/day} = 10 \text{ newspapers/day}$') \
        == (Counter({'*': 1}), 1)
    assert S.operations(r'$3 \times (2 \times 350) = 3 \times 700 = 2100$') == (Counter({'*': 2}), 2)  # 2 x 350, then x 3
    assert S.operations(r'$t = \frac{25}{5}$ ... $\frac{25}{5} = 5$') == (Counter({'/': 1}), 1)
    assert S.operations('4. **Total:** 4 kg + 2 kg + 4 kg = 10 kg') == (Counter({'+': 2}), 2)
    assert S.operations('**35 - 6 = 29**') == (Counter({'-': 1}), 1)


def test_masking_removes_numbers_and_names():
    names = S.name_set(['Then Kamal gave Sunil 3 apples.', 'They met Mary.'])
    out = S.mask('Kamal gave Sunil 3 apples and Mary 12,500 pens on 2.5 days.', names)
    assert not re.search(r'\d', out)
    assert 'Kamal' not in out and 'Sunil' not in out and out.count('PERSON') == 3
    assert S.mask('Adam has 4 pens.', S.name_set([])) == 'PERSON has N pens.'  # sentence-initial, from NAME_LIST


def test_struct_score_formula_and_fallback():
    a = Counter({'*': 1, '-': 1})
    assert S.struct_score(a, 2, a, 2) == pytest.approx(1.0)
    assert S.struct_score(a, 2, Counter({'*': 1}), 1) == pytest.approx(0.6 * (2 / 3) + 0.4 * 0.5)
    assert S.struct_score(None, 2, Counter({'+': 1}), 1) == pytest.approx(0.4 * 0.5)


def _toy():
    ids = ['d1', 'd2', 'd3', 'd4']
    feats = {'d1': {'ops': Counter({'+': 1}), 'n': 1}, 'd2': {'ops': Counter({'*': 1, '-': 1}), 'n': 2},
             'd3': {'ops': Counter({'*': 1, '-': 1}), 'n': 2}, 'd4': {'ops': Counter({'*': 1, '-': 1}), 'n': 2}}
    vecs = np.array([[1, 0, 0], [0, 1, 0], [0, 1, 0], [0, 0, 1]], dtype=float)  # d3 duplicates d2's text
    return ids, feats, vecs


def test_structure_prefers_matching_operations_and_mmr_diversifies():
    ids, feats, vecs = _toy()
    q = {'ops': Counter({'*': 1, '-': 1}), 'n': 2}
    sim = S.cosine_matrix(np.array([[0, 1, 0.5]], float), vecs)[0]
    pool_sim = S.cosine_matrix(vecs, vecs)
    no_mmr, _ = S.select(q, feats, sim, ids, use_mmr=False)
    mmr, _ = S.select(q, feats, sim, ids, pool_sim=pool_sim)
    assert no_mmr == ['d2', 'd3']          # both exact structure matches, near-identical text
    assert mmr == ['d2', 'd4']  # MMR: 1.447 - 0.5 for the duplicate d3 < 1.224 - 0 for d4
    masked_only, _ = S.select(q, feats, S.cosine_matrix(np.array([[1, 0, 0]], float), vecs)[0], ids,
                              use_struct=False, use_mmr=False)
    assert masked_only[0] == 'd1'


def test_ties_break_on_smaller_id_and_selection_is_deterministic():
    ids = ['b', 'a', 'c']
    feats = {i: {'ops': Counter({'+': 1}), 'n': 1} for i in ids}
    sim = np.zeros(3)
    first = S.select({'ops': Counter({'+': 1}), 'n': 1}, feats, sim, ids, use_mmr=False)
    assert first[0] == ['a', 'b'] and first == S.select({'ops': Counter({'+': 1}), 'n': 1}, feats, sim, ids, use_mmr=False)


def _fixture_inputs():
    pool, dev = load('demo_pool.jsonl')[:30], load('dev.jsonl')[:6]
    rng = np.random.default_rng(0)
    vectors = {r['id']: rng.normal(size=8) for r in pool + dev}
    drafts = {q['id']: ('5 x 3 = 15 then 15 - 2 = 13' if i % 2 else 'I do not know') for i, q in enumerate(dev)}
    return pool, dev, drafts, vectors


def test_plan_never_reads_gold_answers():
    """Removing answer fields from the dev questions leaves the plan unchanged."""
    pool, dev, drafts, vectors = _fixture_inputs()
    stripped = [{k: q[k] for k in ('id', 'question_en', 'question_ur')} for q in dev]
    poisoned = [{**q, 'answer': '999999', 'answer_expression': 'x', 'parameters': {}} for q in stripped]
    assert F.build_plan(pool, stripped, drafts, vectors) == F.build_plan(pool, poisoned, drafts, vectors)
    pairs, questions, coverage = F.build_plan(pool, stripped, drafts, vectors)
    assert coverage['draft_parsed'] == 3 and coverage['fallback'] == 3
    assert {p['strategy'] for p in pairs} == {'structure', 'masked_similarity', 'structure_nommr'}


def test_loader_drops_gold_fields():
    _, dev = F.load()
    assert all(set(q) == {'id', 'question_en', 'question_ur'} for q in dev)


def test_adapter_refuses_changed_pool_or_question(tmp_path, monkeypatch):
    pool, dev = load('demo_pool.jsonl'), load('dev.jsonl')
    q = {'id': dev[0]['id'], 'question_ur': dev[0]['question_ur']}
    plan = {'kind': 'real_frozen_selection', 'dataset': 'multimwp_v2', 'pool_canonical_sha256': _digest(pool),
            'pairs': [{'question_id': q['id'], 'strategy': 'structure', 'seed': 42, 'shot_count': 2,
                       'question_ur_sha256': hashlib.sha256(normalize_urdu(q['question_ur']).encode()).hexdigest(),
                       'demo_ids': [pool[0]['id'], pool[1]['id']]}]}
    path = tmp_path / 'plan.json'
    path.write_text(json.dumps(plan, ensure_ascii=False))
    monkeypatch.setattr(structure_adapter, 'PLAN', path)
    assert structure_adapter.select_examples(q, pool, 2, 'structure', 42) == [pool[0]['id'], pool[1]['id']]
    changed = deepcopy(pool)
    changed[3]['question_ur'] += ' '
    with pytest.raises(ValueError, match='Pool differs'):
        structure_adapter.select_examples(q, changed, 2, 'structure', 42)
    with pytest.raises(ValueError, match='settings differ'):
        structure_adapter.select_examples({**q, 'question_ur': q['question_ur'] + 'ا'}, pool, 2, 'structure', 42)
    with pytest.raises(ValueError, match='selector boundary'):
        structure_adapter.select_examples({**q, 'answer': '1'}, pool, 2, 'structure', 42)
