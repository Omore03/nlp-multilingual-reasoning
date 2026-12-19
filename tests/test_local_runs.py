"""Tests for the local confirmatory runs prepared in docs/LOCAL_RUNS_PLAN.md (P-ur and the held-out split)."""
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.selection.similarity import EmbeddingCache, text_key  # noqa: E402

HELDOUT = ROOT / 'data/processed/multimwp_v2_heldout'


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / f'{name}.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def rows(path):
    return [json.loads(l) for l in Path(path).read_text().splitlines()]


def test_heldout_split_is_reproducible(tmp_path, monkeypatch):
    split = load('make_heldout_split')
    monkeypatch.setattr(split, 'OUT', tmp_path)
    split.main()
    for name in ('test.jsonl', 'demo_pool.jsonl', 'manifest.json'):
        assert (tmp_path / name).read_bytes() == (HELDOUT / name).read_bytes()


def test_heldout_split_is_clean():
    test, pool = rows(HELDOUT / 'test.jsonl'), rows(HELDOUT / 'demo_pool.jsonl')
    source = {r['id']: r for r in rows(ROOT / 'data/processed/multimwp_v2/demo_pool.jsonl')}
    assert len(test) == 60 and len(pool) == 180 and not {t['id'] for t in test} & {p['id'] for p in pool}
    assert {t['id'] for t in test} | {p['id'] for p in pool} == set(source)
    assert all(p == source[p['id']] for p in pool)  # pool records are untouched copies
    assert all(t['answer'] == source[t['id']]['answer'] and t['question_ur'] == source[t['id']]['question_ur'] for t in test)
    assert sum(t['stratum'] == 'multi' for t in test) == 24
    cache = EmbeddingCache(ROOT / 'data/selection/vectors_multimwp_v2', load('make_heldout_split').CACHE_KEY)
    unit = lambda rs: np.stack([v / np.linalg.norm(v) for v in (cache._store[text_key(r['question_ur'])] for r in rs)])
    assert float((unit(test) @ unit(pool).T).max()) <= 0.90  # no test question has a near-copy among its candidates


def test_heldout_baseline_plan_is_reproducible_and_answer_free(tmp_path):
    fh = load('freeze_heldout_selection')
    out = tmp_path / 'plan.json'
    fh.write('baselines', out)
    committed = ROOT / 'data/selection/multimwp_v2_heldout_plan.json'
    assert out.read_bytes() == committed.read_bytes()
    plan = json.loads(committed.read_text())
    assert len(plan['pairs']) == 120 and plan['dataset'] == 'multimwp_v2_heldout'
    assert {p['strategy'] for p in plan['pairs']} == {'random', 'similarity'}
    pool_ids = {p['id'] for p in rows(HELDOUT / 'demo_pool.jsonl')}
    assert all(set(p['demo_ids']) <= pool_ids and len(set(p['demo_ids'])) == 2 for p in plan['pairs'])


def test_heldout_structure_freeze_waits_for_drafts(monkeypatch):
    fh = load('freeze_heldout_selection')
    monkeypatch.setattr(fh, 'DRAFTS', 'results/does_not_exist/pilot_raw.jsonl')
    with pytest.raises(OSError):
        fh.structure()


needs_results = pytest.mark.skipif(not (ROOT / 'results/multimwp_v2_gemma3_1b_structure/pilot_raw.jsonl').exists(),
                                   reason='final journals not present')


@needs_results
def test_urdu_variant_plan_is_reproducible_and_answer_free(tmp_path, monkeypatch):
    fv = load('freeze_structure_variant')
    committed = ROOT / 'data/selection/multimwp_v2_structure_ur_plan.json'
    out = tmp_path / 'plan.json'
    monkeypatch.setitem(fv.VARIANTS['ur'], 'plan', str(out))
    fv.build('ur')
    assert json.loads(out.read_text())['pairs'] == json.loads(committed.read_text())['pairs']
    plan = json.loads(committed.read_text())
    assert plan['draft_source']['condition'] == 'U-U-E' and plan['similarity_text'].startswith('question_ur')
    assert len(plan['pairs']) == 101 and all(len(p['demo_ids']) == 2 for p in plan['pairs'])


@needs_results
def test_analysis_reproduces_primary_with_stand_in(monkeypatch, tmp_path):
    """Pointing the P-ur slot at the existing P journal must reproduce P's predetermined dev result."""
    la = load('local_runs_analysis')
    monkeypatch.setattr(la, 'OUT', tmp_path)
    monkeypatch.setitem(la.DEV_ARMS, 'Pur', ('results/multimwp_v2_gemma3_1b_structure', 'structure', 2, 'stand-in'))
    for key, (_, strategy, shots, label) in la.HELDOUT_ARMS.copy().items():
        monkeypatch.setitem(la.HELDOUT_ARMS, key, (str(tmp_path / key), strategy, shots, label))
    la.main()
    out = json.loads((tmp_path / 'local_runs.json').read_text())
    numbers = json.loads((ROOT / 'reports/final/numbers.json').read_text())
    got, exp = out['dev']['Pur_vs_random_mean'], numbers['primary']['P']
    assert abs(got['mean_points'] - exp['mean_diff_points']) < 1e-9
    assert got['ci95_points'] == exp['ci95_points'] and got['wilcoxon']['p'] == exp['wilcoxon']['p']
    assert all(v['first_only'] == v['second_only'] == 0 for v in out['dev']['mcnemar_Pur_vs_P'].values())
    assert set(out['heldout']['status'].values()) == {'not run'}
