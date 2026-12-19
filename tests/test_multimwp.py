"""Offline checks for running the registered MultiMWP v1 dataset. No model or encoder is called."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import pytest

from src.inference import runner as r
from src.selection import multimwp_adapter as adapter
from src.selection.encoders import normalize_urdu

REPO = Path(__file__).resolve().parents[1]
DATA = 'data/processed/multimwp_v1'
DEV31 = f'{DATA}/dev_31_archive.jsonl'  # the 31 questions the 9 Dec runs used (then named dev.jsonl)
ZERO = 'configs/multimwp_zeroshot_ollama_gemma3_4b.yaml'


def load(path):
    return [json.loads(l) for l in (REPO / path).read_text(encoding='utf-8').splitlines() if l.strip()]


def test_registered_datasets_include_both_pilots():
    assert r.REAL_DATASETS[('data/processed/demo_pool.jsonl', 'data/processed/dev.jsonl')] == (18, 10)
    assert r.REAL_DATASETS[(f'{DATA}/demo_pool.jsonl', DEV31)] == (240, 31)
    assert r.REAL_DATASETS[(f'{DATA}/demo_pool.jsonl', f'{DATA}/dev.jsonl')] == (240, 101)
    assert r.REAL_DATASETS[('data/processed/multimwp_v2/demo_pool.jsonl', 'data/processed/multimwp_v2/dev.jsonl')] == (240, 101)


def test_multimwp_data_contract():
    pool, dev = load(f'{DATA}/demo_pool.jsonl'), load(DEV31)
    assert len(pool) == 240 and len(dev) == 31
    assert not {p['id'] for p in pool} & {d['id'] for d in dev}
    assert all(p['verified'] is True for p in pool)
    assert len({p['id'] for p in pool}) == 240 and len({d['id'] for d in dev}) == 31


def test_multimwp_zero_shot_plan_has_93_records():
    plan = r.prepare(r.load_config(ZERO))['plan']
    assert len(plan) == 31 * 3 and all(p['demo_ids'] == [] for p in plan)


def test_unregistered_real_dataset_is_rejected():
    c = r.load_config(ZERO)
    c['dev_path'] = 'data/processed/multimwp_v1/additions_153_verified.jsonl'
    with pytest.raises(ValueError, match='registered dataset'):
        r.validate_config(c)


def test_mismatched_registered_pair_is_rejected():
    c = r.load_config(ZERO)
    c['dev_path'] = 'data/processed/dev.jsonl'  # GSM8K dev with MultiMWP pool
    with pytest.raises(ValueError, match='registered dataset'):
        r.validate_config(c)


def test_question_limit_above_ten_is_allowed():
    assert r.main(['preview', '--config', ZERO, '--question-limit', '31']) == 0
    assert r.main(['preview', '--config', ZERO, '--question-limit', '0']) == 2


def _plan(pool, dev):
    pairs = [{'question_id': q['id'],
              'question_ur_sha256': hashlib.sha256(normalize_urdu(q['question_ur']).encode()).hexdigest(),
              'strategy': s, 'seed': 42, 'shot_count': 2, 'demo_ids': [pool[0]['id'], pool[1]['id']]}
             for q in dev for s in ('random', 'similarity')]
    return {'kind': 'real_frozen_selection', 'dataset': 'multimwp_v1', 'encoder_id': 'e', 'encoder_revision': 'r',
            'embedding_cache_sha256': 'c', 'pool_canonical_sha256': adapter._digest(pool), 'pairs': pairs}


def test_adapter_serves_frozen_pairs_and_guards_inputs(tmp_path, monkeypatch):
    pool, dev = load(f'{DATA}/demo_pool.jsonl'), load(DEV31)
    plan = tmp_path / 'plan.json'
    plan.write_text(json.dumps(_plan(pool, dev), ensure_ascii=False))
    monkeypatch.setattr(adapter, 'PLAN', plan)
    q = {'id': dev[0]['id'], 'question_ur': dev[0]['question_ur']}
    assert adapter.select_examples(q, pool, 2, 'similarity', 42) == [pool[0]['id'], pool[1]['id']]
    with pytest.raises(ValueError, match='selector boundary'):
        adapter.select_examples({**q, 'answer': dev[0]['answer']}, pool, 2, 'random', 42)
    changed = deepcopy(pool)
    changed[0]['question_en'] += ' edited'
    with pytest.raises(ValueError, match='Pool differs'):
        adapter.select_examples(q, changed, 2, 'random', 42)
    with pytest.raises(ValueError, match='settings differ'):
        adapter.select_examples(q, pool, 2, 'random', 43)
    with pytest.raises(ValueError, match='settings differ'):
        adapter.select_examples({**q, 'question_ur': q['question_ur'] + '؟'}, pool, 2, 'random', 42)


def test_v1_plan_still_matches_archived_dev_file():
    plan = json.loads((REPO / 'data/selection/multimwp_v1_plan.json').read_text())
    assert plan['input_files']['dev.jsonl'] == hashlib.sha256((REPO / DEV31).read_bytes()).hexdigest()


def test_v2_plan_covers_101_questions_three_random_seeds_and_similarity():
    plan = json.loads((REPO / 'data/selection/multimwp_v2_plan.json').read_text())
    pool, dev = load('data/processed/multimwp_v2/demo_pool.jsonl'), load('data/processed/multimwp_v2/dev.jsonl')
    assert plan['dataset'] == 'multimwp_v2' and plan['pool_canonical_sha256'] == adapter._digest(pool)
    keys = {(p['strategy'], p['seed']) for p in plan['pairs']}
    assert keys == {('random', 42), ('random', 43), ('random', 44), ('similarity', 42)}
    assert len(plan['pairs']) == 4 * 101 == 4 * len(dev)
    q = {'id': dev[0]['id'], 'question_ur': dev[0]['question_ur']}
    assert len(adapter.select_examples_v2(q, pool, 2, 'random', 44)) == 2


def test_v2_random_plan_replays_live_random_selector():
    from src.selection import select_examples as live
    plan = json.loads((REPO / 'data/selection/multimwp_v2_plan.json').read_text())
    pool, dev = load('data/processed/multimwp_v2/demo_pool.jsonl'), load('data/processed/multimwp_v2/dev.jsonl')
    by_id = {d['id']: d for d in dev}
    for p in [x for x in plan['pairs'] if x['strategy'] == 'random'][:30]:
        q = by_id[p['question_id']]
        assert live({'id': q['id'], 'question_ur': q['question_ur']}, pool, 2, 'random', p['seed']) == p['demo_ids']
