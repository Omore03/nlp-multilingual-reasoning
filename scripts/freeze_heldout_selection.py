"""Freeze the selection plans for the held-out test split (docs/LOCAL_RUNS_PLAN.md). Nothing here is tuned:
the selectors, weights, encoder and seed are exactly those used on the dev set.

  --baselines   B1 random (seed 42) and B4 raw-Urdu similarity on the 180-item held-out pool.
                Needs only committed files. -> data/selection/multimwp_v2_heldout_plan.json
  --structure   P (structure + masked-English similarity + MMR, strategy 'structure'). Needs the Gemma 3 1B
                zero-shot E-E-E drafts of the 60 test questions, so run the held-out zero-shot config first.
                -> data/selection/multimwp_v2_heldout_structure_plan.json

No encoder is loaded: every held-out text is already in the v2 vector caches (the test questions were pool items).
Test records are cut to {id, question_en, question_ur}: the gold answer is never read.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))
import numpy as np  # noqa: E402
import freeze_structure_selection as F  # noqa: E402
from src.selection import select_examples  # noqa: E402
from src.selection import structure as S  # noqa: E402
from src.selection.similarity import EmbeddingCache, text_key  # noqa: E402

DATA = ROOT / 'data/processed/multimwp_v2_heldout'
URDU_CACHE = ROOT / 'data/selection/vectors_multimwp_v2'
MASKED_CACHE = ROOT / 'data/selection/vectors_multimwp_v2_masked_en'
DRAFTS = 'results/multimwp_v2_heldout_gemma3_1b_zeroshot/pilot_raw.jsonl'
PLANS = {'baselines': ROOT / 'data/selection/multimwp_v2_heldout_plan.json',
         'structure': ROOT / 'data/selection/multimwp_v2_heldout_structure_plan.json'}
SEED, K = 42, 2


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load():
    pool = [json.loads(l) for l in (DATA / 'demo_pool.jsonl').read_text().splitlines()]
    test = [{k: r[k] for k in ('id', 'question_en', 'question_ur')}
            for r in map(json.loads, (DATA / 'test.jsonl').read_text().splitlines())]
    if len(pool) != 180 or len(test) != 60 or {p['id'] for p in pool} & {t['id'] for t in test}:
        raise ValueError('Expected 180 pool and 60 disjoint test records; run scripts/make_heldout_split.py')
    if not all(p['verified'] is True for p in pool):
        raise ValueError('Every pool demonstration must be verified')
    return pool, test


def header(kind, pool, test, extra):
    return {'kind': 'real_frozen_selection', 'dataset': 'multimwp_v2_heldout', 'plan_kind': kind,
            'method': 'Dev-set selectors applied unchanged to the held-out split (docs/LOCAL_RUNS_PLAN.md)',
            'encoder_id': F.ENCODER, 'encoder_revision': F.REVISION, **extra,
            'pool_records': len(pool), 'dev_records': len(test), 'pool_canonical_sha256': F.canonical_sha(pool),
            'input_files': {'demo_pool.jsonl': sha(DATA / 'demo_pool.jsonl'), 'test.jsonl': sha(DATA / 'test.jsonl')}}


def baselines():
    pool, test = load()
    cache = EmbeddingCache(URDU_CACHE, F.CACHE_KEY)
    if any(text_key(r['question_ur']) not in cache._store for r in pool + test):
        raise ValueError('A held-out Urdu question has no cached vector')

    class NoEncoding:
        cache_key = F.CACHE_KEY

        def encode(self, texts):
            raise ValueError('Missing cached vector')

    pairs = []
    for q in test:
        for strategy in ('random', 'similarity'):
            ids = select_examples({'id': q['id'], 'question_ur': q['question_ur']}, pool, K, strategy, SEED,
                                  encoder=NoEncoding(), cache=cache)
            pairs.append({'question_id': q['id'], 'question_ur_sha256': text_key(q['question_ur']),
                          'strategy': strategy, 'seed': SEED, 'shot_count': K, 'demo_ids': ids})
    out = header('baselines', pool, test, {'embedding_cache_sha256': sha(URDU_CACHE / f'{F.CACHE_KEY}.npz')})
    out['pairs'] = pairs
    return out


def load_drafts(test_ids):
    drafts = {}
    for r in map(json.loads, filter(str.strip, (ROOT / DRAFTS).read_text().splitlines())):
        if r.get('condition') == 'E-E-E' and r.get('status') == 'success':
            if r.get('model_id') != F.DRAFT_MODEL or r.get('shot_count') != 0:
                raise ValueError(f'{DRAFTS} is not the Gemma 3 1B zero-shot run')
            drafts[r['question_id']] = r['raw_response']
    if set(drafts) != set(test_ids):
        raise ValueError(f'E-E-E drafts missing for {len(set(test_ids) - set(drafts))} test questions; '
                         'finish the held-out zero-shot run first')
    return drafts


def structure():
    pool, test = load()
    v2_pool, v2_dev = F.load()  # names are collected over the full v2 text, as when the masked cache was built
    names = S.name_set([r['question_en'] for r in v2_pool + v2_dev])
    masked = {r['id']: S.mask(r['question_en'], names) for r in pool + test}
    cache = EmbeddingCache(MASKED_CACHE, F.CACHE_KEY)
    if any(text_key(t) not in cache._store for t in masked.values()):
        raise ValueError('A held-out masked question has no cached vector')
    vectors = {i: cache._store[text_key(t)] for i, t in masked.items()}
    drafts = load_drafts([q['id'] for q in test])
    pool_ids = sorted(p['id'] for p in pool)
    feats = {}
    for p in pool:
        ops, n = S.operations(p['reasoning_en'])
        feats[p['id']] = {'ops': ops, 'n': n}
    P = np.stack([vectors[i] for i in pool_ids])
    pool_sim = S.cosine_matrix(P, P)
    pairs, questions = [], []
    for q in test:
        ops, n = S.operations(drafts[q['id']])
        parsed = ops is not None
        query = {'ops': ops, 'n': n} if parsed else {'ops': None, 'n': S.fallback_steps(q['question_en'])}
        sim = S.cosine_matrix(vectors[q['id']][None, :], P)[0]
        ids, details = S.select(query, feats, sim, pool_ids, k=K, pool_sim=pool_sim, **F.STRATEGIES['structure'])
        pairs.append({'question_id': q['id'], 'question_ur_sha256': text_key(q['question_ur']),
                      'strategy': 'structure', 'seed': SEED, 'shot_count': K, 'demo_ids': ids})
        questions.append({'question_id': q['id'], 'draft_parsed': parsed, 'n_steps': query['n'],
                          'ops': dict(sorted(ops.items())) if parsed else None, 'chosen': details,
                          'pool_exact_op_matches': sum(1 for pid in pool_ids if parsed and feats[pid]['ops'] == ops)})
    out = header('structure', pool, test, {
        'embedding_cache_sha256': sha(MASKED_CACHE / f'{F.CACHE_KEY}.npz'),
        'settings': {'w_ops': S.W_OPS, 'w_steps': S.W_STEPS, 'w_struct': S.W_STRUCT, 'w_sim': S.W_SIM,
                     'mmr_penalty': S.MMR_PENALTY, 'k': K, 'tie_break': 'smaller id'},
        'draft_source': {'path': DRAFTS, 'sha256': sha(ROOT / DRAFTS), 'model': F.DRAFT_MODEL,
                         'condition': 'E-E-E', 'shot_count': 0}})
    out['coverage'] = {'questions': len(test), 'draft_parsed': sum(q['draft_parsed'] for q in questions),
                       'exact_match_2plus': sum(q['pool_exact_op_matches'] >= 2 for q in questions),
                       'distinct_demos': len({d for p in pairs for d in p['demo_ids']}),
                       'top_demos': Counter(d for p in pairs for d in p['demo_ids']).most_common(5)}
    out['questions'], out['pairs'] = questions, pairs
    return out


def write(kind, path=None):
    out = baselines() if kind == 'baselines' else structure()
    path = Path(path or PLANS[kind])
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'path': str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path),
                      'sha256': sha(path), 'pairs': len(out['pairs']), 'coverage': out.get('coverage')}))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument('--baselines', action='store_true')
    group.add_argument('--structure', action='store_true')
    write('baselines' if ap.parse_args().baselines else 'structure')
