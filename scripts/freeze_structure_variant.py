"""Freeze the plan for P-ur, the Urdu-only structure-aware variant (docs/LOCAL_RUNS_PLAN.md, written 18 Dec 2026,
before the run). The scoring code and weights are those of P (src/selection/structure.py); only the inputs change.

  --variant ur   P-ur, Gemma 3 1B. Query structure from the 1B zero-shot **U-U-E** draft (the model read only the
                 Urdu question), similarity = cosine of **raw Urdu** question embeddings (the cache B4 uses), MMR as P.
                 No English question text is used anywhere. Needs only committed files.
                 -> data/selection/multimwp_v2_structure_ur_plan.json, strategy 'structure_ur'

Dev records are cut to {id, question_en, question_ur}: gold answers and gold operations are never read.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))
import numpy as np  # noqa: E402
import freeze_structure_selection as F  # noqa: E402
from src.selection import structure as S  # noqa: E402
from src.selection.similarity import EmbeddingCache, text_key  # noqa: E402

VARIANTS = {
    'ur': {'drafts': 'results/multimwp_v2_gemma3_1b_zeroshot/pilot_raw.jsonl', 'model': 'gemma3:1b', 'condition': 'U-U-E',
           'sim': 'urdu_raw', 'cache_dir': 'data/selection/vectors_multimwp_v2', 'strategy': 'structure_ur',
           'plan': 'data/selection/multimwp_v2_structure_ur_plan.json'}
}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load_drafts(path, model, condition, dev_ids):
    drafts = {}
    for r in map(json.loads, filter(str.strip, (ROOT / path).read_text().splitlines())):
        if r.get('condition') == condition and r.get('status') == 'success':
            if r.get('model_id') != model or r.get('shot_count') != 0:
                raise ValueError(f'{path} is not the {model} zero-shot run')
            drafts[r['question_id']] = r['raw_response']
    if set(drafts) != set(dev_ids):
        raise ValueError(f'{condition} drafts missing for {len(set(dev_ids) - set(drafts))} questions; finish the zero-shot run first')
    return drafts


def build(variant):
    v = VARIANTS[variant]
    pool, dev = F.load()
    cache = EmbeddingCache(ROOT / v['cache_dir'], F.CACHE_KEY)
    if v['sim'] == 'urdu_raw':
        texts = {r['id']: r['question_ur'] for r in pool + dev}
    else:
        _, texts = F.masked_texts(pool, dev)
    missing = [i for i, t in texts.items() if text_key(t) not in cache._store]
    if missing:
        raise ValueError(f'{len(missing)} texts have no cached vector')
    vectors = {i: cache._store[text_key(t)] for i, t in texts.items()}
    drafts = load_drafts(v['drafts'], v['model'], v['condition'], [q['id'] for q in dev])
    pool_ids = sorted(p['id'] for p in pool)
    feats = {}
    for p in pool:
        ops, n = S.operations(p['reasoning_en'])
        feats[p['id']] = {'ops': ops, 'n': n}
    P = np.stack([vectors[i] for i in pool_ids])
    pool_sim = S.cosine_matrix(P, P)
    pairs, questions = [], []
    for q in dev:
        ops, n = S.operations(drafts[q['id']])
        parsed = ops is not None
        query = {'ops': ops, 'n': n} if parsed else {'ops': None, 'n': S.fallback_steps(q['question_en'])}
        sim = S.cosine_matrix(vectors[q['id']][None, :], P)[0]
        ids, details = S.select(query, feats, sim, pool_ids, k=F.K, pool_sim=pool_sim, use_struct=True, use_sim=True, use_mmr=True)
        pairs.append({'question_id': q['id'], 'question_ur_sha256': text_key(q['question_ur']), 'strategy': v['strategy'],
                      'seed': F.SEED, 'shot_count': F.K, 'demo_ids': ids})
        questions.append({'question_id': q['id'], 'draft_parsed': parsed, 'n_steps': query['n'],
                          'ops': dict(sorted(ops.items())) if parsed else None, 'chosen': details,
                          'pool_exact_op_matches': sum(1 for pid in pool_ids if parsed and feats[pid]['ops'] == ops)})
    cache_path = ROOT / v['cache_dir'] / f'{F.CACHE_KEY}.npz'
    out = {'kind': 'real_frozen_selection', 'dataset': 'multimwp_v2', 'variant': variant,
           'method': 'Structure-aware variant (docs/LOCAL_RUNS_PLAN.md); P scoring and weights unchanged',
           'settings': {'w_ops': S.W_OPS, 'w_steps': S.W_STEPS, 'w_struct': S.W_STRUCT, 'w_sim': S.W_SIM,
                        'mmr_penalty': S.MMR_PENALTY, 'k': F.K, 'tie_break': 'smaller id'},
           'similarity_text': 'question_ur, unmasked' if v['sim'] == 'urdu_raw' else 'question_en, numbers -> N, names -> PERSON',
           'encoder_id': F.ENCODER, 'encoder_revision': F.REVISION, 'embedding_cache_sha256': sha(cache_path),
           'draft_source': {'path': v['drafts'], 'sha256': sha(ROOT / v['drafts']), 'model': v['model'],
                            'condition': v['condition'], 'shot_count': 0},
           'pool_records': len(pool), 'dev_records': len(dev), 'pool_canonical_sha256': F.canonical_sha(pool),
           'input_files': {'demo_pool.jsonl': sha(F.DATA / 'demo_pool.jsonl'), 'dev.jsonl': sha(F.DATA / 'dev.jsonl')},
           'coverage': {'questions': len(dev), 'draft_parsed': sum(q['draft_parsed'] for q in questions),
                        'exact_match_2plus': sum(q['pool_exact_op_matches'] >= 2 for q in questions),
                        'distinct_demos': len({d for p in pairs for d in p['demo_ids']})},
           'questions': questions, 'pairs': pairs}
    path = ROOT / v['plan']
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'path': v['plan'], 'sha256': sha(path), 'pairs': len(pairs), 'coverage': out['coverage']}))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--variant', choices=sorted(VARIANTS), required=True)
    build(ap.parse_args().variant)
