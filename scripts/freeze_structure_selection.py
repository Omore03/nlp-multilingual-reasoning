"""Freeze the structure-aware selection plan for MultiMWP v2 (FINAL_PROJECT_README.md, sections 5.3-5.6).

  --embed   embed the masked English questions (pool + dev) with the pinned encoder (needs .venv-encoder)
  (default) read pool solutions, dev question text and the Gemma 3 1B zero-shot E-E-E drafts, then write
            data/selection/multimwp_v2_structure_plan.json with three strategies, seed 42, k = 2:
              structure          P  : struct + 0.5 * masked sim, MMR second pick (methods 1 + 2 + 4)
              masked_similarity  A1 : masked sim only, top two (method 2)
              structure_nommr    A2 : struct + 0.5 * masked sim, top two (methods 1 + 2)

Dev records are cut to {id, question_en, question_ur} on load: the gold answer, answer_expression and
parameters are never read. The plan also records, per question, the draft parse (or fallback) and the
scores of the chosen examples, plus hashes of every input.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np  # noqa: E402
from src.selection import structure as S  # noqa: E402
from src.selection.similarity import EmbeddingCache, text_key  # noqa: E402

ENCODER = 'sentence-transformers/paraphrase-multilingual-mpnet-base-v2'
REVISION = '4328cf26390c98c5e3c738b4460a05b95f4911f5'
CACHE_KEY = 'sentence-transformers_paraphrase-multilingual-mpnet-base-v2_' + REVISION
DATA = ROOT / 'data/processed/multimwp_v2'
CACHE_DIR = ROOT / 'data/selection/vectors_multimwp_v2_masked_en'
DRAFTS = ROOT / 'results/multimwp_v2_gemma3_1b_zeroshot/pilot_raw.jsonl'
DRAFT_MODEL = 'gemma3:1b'
PLAN = ROOT / 'data/selection/multimwp_v2_structure_plan.json'
STRATEGIES = {'structure': dict(use_struct=True, use_sim=True, use_mmr=True),
              'masked_similarity': dict(use_struct=False, use_sim=True, use_mmr=False),
              'structure_nommr': dict(use_struct=True, use_sim=True, use_mmr=False)}
SEED, K = 42, 2


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def canonical_sha(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def load():
    pool = [json.loads(l) for l in (DATA / 'demo_pool.jsonl').read_text().splitlines()]
    dev = [{k: r[k] for k in ('id', 'question_en', 'question_ur')}
           for r in map(json.loads, (DATA / 'dev.jsonl').read_text().splitlines())]
    if len(pool) != 240 or len(dev) != 101 or not all(p['verified'] is True for p in pool):
        raise ValueError('Expected 240 verified demonstrations and 101 dev questions')
    return pool, dev


def masked_texts(pool, dev):
    names = S.name_set([r['question_en'] for r in pool + dev])
    return names, {r['id']: S.mask(r['question_en'], names) for r in pool + dev}


def embed():
    from src.selection.encoders import SentenceTransformerEncoder
    pool, dev = load()
    _, masked = masked_texts(pool, dev)
    encoder = SentenceTransformerEncoder(ENCODER, revision=REVISION, device='cpu')
    cache = EmbeddingCache(CACHE_DIR, CACHE_KEY)
    cache.get_many(list(masked.values()), encoder)
    if REVISION not in encoder.cache_key:
        raise ValueError(f'Encoder resolved to an unexpected revision: {encoder.cache_key}')
    print(json.dumps({'cache': str(cache.path.relative_to(ROOT)), 'vectors': len(cache),
                      'newly_encoded': cache.n_encoded, 'sha256': sha(cache.path)}))


def load_drafts(dev_ids):
    rows = [json.loads(l) for l in DRAFTS.read_text().splitlines() if l.strip()]
    drafts = {}
    for r in rows:
        if r.get('condition') == 'E-E-E' and r.get('status') == 'success':
            if r.get('model_id') != DRAFT_MODEL or r.get('shot_count') != 0:
                raise ValueError('Draft journal is not the Gemma 3 1B zero-shot run')
            drafts[r['question_id']] = r['raw_response']
    if set(drafts) != set(dev_ids):
        raise ValueError(f'Zero-shot E-E-E drafts missing for {len(set(dev_ids) - set(drafts))} questions; finish B5 first')
    return drafts


def build_plan(pool, dev, drafts, vectors):
    """Pure plan construction. vectors: id -> masked-text embedding. Returns (pairs, questions, coverage)."""
    pool_ids = sorted(p['id'] for p in pool)
    feats = {}
    for p in pool:
        ops, n = S.operations(p['reasoning_en'])
        if ops is None:
            raise ValueError(f'No steps parsed from pool solution {p["id"]}')
        feats[p['id']] = {'ops': ops, 'n': n}
    P = np.stack([vectors[i] for i in pool_ids])
    pool_sim = S.cosine_matrix(P, P)
    pairs, questions = [], []
    for q in dev:
        ops, n = S.operations(drafts[q['id']])
        parsed = ops is not None
        query = {'ops': ops, 'n': n} if parsed else {'ops': None, 'n': S.fallback_steps(q['question_en'])}
        sim = S.cosine_matrix(vectors[q['id']][None, :], P)[0]
        info = {'question_id': q['id'], 'draft_parsed': parsed, 'n_steps': query['n'],
                'ops': dict(sorted(ops.items())) if parsed else None, 'chosen': {}}
        for strategy, flags in STRATEGIES.items():
            ids, details = S.select(query, feats, sim, pool_ids, k=K, pool_sim=pool_sim, **flags)
            pairs.append({'question_id': q['id'], 'question_ur_sha256': text_key(q['question_ur']),
                          'strategy': strategy, 'seed': SEED, 'shot_count': K, 'demo_ids': ids})
            info['chosen'][strategy] = details
        exact = sum(1 for pid in pool_ids if parsed and feats[pid]['ops'] == ops)
        info['pool_exact_op_matches'] = exact
        questions.append(info)
    coverage = {'questions': len(dev), 'draft_parsed': sum(q['draft_parsed'] for q in questions),
                'fallback': sum(not q['draft_parsed'] for q in questions),
                'exact_match_2plus': sum(q['pool_exact_op_matches'] >= 2 for q in questions),
                'demo_use': {s: Counter(d for p in pairs if p['strategy'] == s for d in p['demo_ids']).most_common(5)
                             for s in STRATEGIES}}
    return pairs, questions, coverage


def freeze():
    pool, dev = load()
    names, masked = masked_texts(pool, dev)
    cache_path = CACHE_DIR / f'{CACHE_KEY}.npz'
    cache = EmbeddingCache(CACHE_DIR, CACHE_KEY)
    if any(text_key(t) not in cache._store for t in masked.values()):
        raise ValueError('A masked question has no vector; run with --embed first')
    vectors = {i: cache._store[text_key(t)] for i, t in masked.items()}
    drafts = load_drafts([q['id'] for q in dev])
    pairs, questions, coverage = build_plan(pool, dev, drafts, vectors)
    output = {'kind': 'real_frozen_selection', 'dataset': 'multimwp_v2', 'owner': 'Rayyan Hasib',
              'method': 'Structure-aware selection, FINAL_PROJECT_README.md section 5; settings fixed in advance',
              'settings': {'w_ops': S.W_OPS, 'w_steps': S.W_STEPS, 'w_struct': S.W_STRUCT, 'w_sim': S.W_SIM,
                           'mmr_penalty': S.MMR_PENALTY, 'k': K, 'tie_break': 'smaller id',
                           'fallback': 'n = numbers in question - 1; ops unknown; struct = 0.4 * step agreement'},
              'encoder_id': ENCODER, 'encoder_revision': REVISION, 'embedding_cache_sha256': sha(cache_path),
              'masked_text': 'question_en, numbers -> N, names -> PERSON', 'n_names': len(names),
              'draft_source': {'path': str(DRAFTS.relative_to(ROOT)), 'sha256': sha(DRAFTS), 'model': DRAFT_MODEL,
                               'condition': 'E-E-E', 'shot_count': 0},
              'pool_records': len(pool), 'dev_records': len(dev), 'pool_canonical_sha256': canonical_sha(pool),
              'input_files': {'demo_pool.jsonl': sha(DATA / 'demo_pool.jsonl'), 'dev.jsonl': sha(DATA / 'dev.jsonl')},
              'coverage': coverage, 'questions': questions, 'pairs': pairs}
    PLAN.write_text(json.dumps(output, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'path': str(PLAN.relative_to(ROOT)), 'sha256': sha(PLAN), 'pairs': len(pairs),
                      'coverage': coverage}, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--embed', action='store_true')
    embed() if parser.parse_args().embed else freeze()
