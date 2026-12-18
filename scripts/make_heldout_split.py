"""Build the held-out test split for the final confirmatory runs (docs/LOCAL_RUNS_PLAN.md).

P's weights, the draft parser and every analysis choice were settled on the 101 dev questions. This split gives
questions none of that work has looked at. They come from the MultiMWP v2 demonstration pool, which holds the same
kind of human-written MultiMWP problems as the 31 original dev questions and no templated items.

  - Near-duplicates are kept together. Pool items are linked when their raw Urdu question embeddings have cosine
    > 0.90 or their masked English text is identical; each connected group goes wholly to test or wholly to the pool,
    so no test question has a near-copy among its candidate demonstrations.
  - 60 test questions: 36 single-step and 24 multi-step (2+ steps in the verified solution), sampled group by group
    with random.Random(20261218). The remaining 180 items are the candidate pool for test queries.
  - Reads only the committed v2 files and cached vectors; writes data/processed/multimwp_v2_heldout/.

    python scripts/make_heldout_split.py
"""
import hashlib
import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np  # noqa: E402
from src.selection import structure as S  # noqa: E402
from src.selection.similarity import EmbeddingCache, text_key  # noqa: E402

SRC = ROOT / 'data/processed/multimwp_v2'
OUT = ROOT / 'data/processed/multimwp_v2_heldout'
CACHE_KEY = 'sentence-transformers_paraphrase-multilingual-mpnet-base-v2_4328cf26390c98c5e3c738b4460a05b95f4911f5'
VECTORS = ROOT / 'data/selection/vectors_multimwp_v2'
SEED, THRESHOLD = 20261218, 0.90
QUOTA = {'single': 36, 'multi': 24}
TEST_FIELDS = ('id', 'question_en', 'question_ur', 'answer', 'verified')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load():
    pool = [json.loads(l) for l in (SRC / 'demo_pool.jsonl').read_text().splitlines()]
    dev = [json.loads(l) for l in (SRC / 'dev.jsonl').read_text().splitlines()]
    if len(pool) != 240 or len(dev) != 101:
        raise ValueError('Expected the 240-item v2 pool and 101 dev questions')
    return pool, dev


def groups(pool, dev):
    """Connected components of the near-duplicate graph, each a sorted list of ids; list sorted by first id."""
    cache = EmbeddingCache(VECTORS, CACHE_KEY)
    vec = np.stack([cache._store[text_key(p['question_ur'])] for p in pool])
    vec = vec / np.linalg.norm(vec, axis=1, keepdims=True)
    sim = vec @ vec.T
    names = S.name_set([r['question_en'] for r in pool + dev])
    masked = [S.mask(p['question_en'], names) for p in pool]
    parent = list(range(len(pool)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(len(pool)):
        for j in range(i + 1, len(pool)):
            if sim[i, j] > THRESHOLD or masked[i] == masked[j]:
                parent[find(i)] = find(j)
    comp = {}
    for i, p in enumerate(pool):
        comp.setdefault(find(i), []).append(p['id'])
    return sorted((sorted(g) for g in comp.values()), key=lambda g: g[0])


def stratum(record):
    return 'multi' if S.operations(record['reasoning_en'])[1] >= 2 else 'single'


def split(pool, dev):
    by_id = {p['id']: p for p in pool}
    rng = random.Random(SEED)
    chosen, group_of = [], {}
    for name, quota in QUOTA.items():
        candidates = [g for g in groups(pool, dev) if stratum(by_id[g[0]]) == name]
        rng.shuffle(candidates)
        taken = 0
        for g in candidates:
            if taken + len(g) <= quota:
                chosen += g
                taken += len(g)
                group_of.update({i: g[0] for i in g})
            if taken == quota:
                break
        if taken != quota:
            raise ValueError(f'Could not fill the {name} quota exactly')
    test_ids = set(chosen)
    test = [{**{k: by_id[i][k] for k in TEST_FIELDS}, 'stratum': stratum(by_id[i]), 'group': group_of[i]}
            for i in sorted(test_ids)]
    rest = [p for p in pool if p['id'] not in test_ids]
    return test, rest


def main():
    pool, dev = load()
    test, rest = split(pool, dev)
    OUT.mkdir(parents=True, exist_ok=True)
    dump = lambda rows: ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows)
    (OUT / 'test.jsonl').write_text(dump(test))
    (OUT / 'demo_pool.jsonl').write_text(dump(rest))
    manifest = {'dataset': 'multimwp_v2_heldout', 'built_by': 'scripts/make_heldout_split.py',
                'plan': 'docs/LOCAL_RUNS_PLAN.md', 'seed': SEED, 'near_duplicate_rule':
                f'raw Urdu cosine > {THRESHOLD} or identical masked English text; groups kept together',
                'quota': QUOTA, 'test_records': len(test), 'pool_records': len(rest),
                'multi_groups_in_test': sum(1 for g in {t['group'] for t in test}
                                            if sum(t['group'] == g for t in test) > 1),
                'source_files': {'demo_pool.jsonl': sha(SRC / 'demo_pool.jsonl'), 'dev.jsonl': sha(SRC / 'dev.jsonl'),
                                 'vectors': sha(VECTORS / f'{CACHE_KEY}.npz')},
                'files': {'test.jsonl': sha(OUT / 'test.jsonl'), 'demo_pool.jsonl': sha(OUT / 'demo_pool.jsonl')}}
    (OUT / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps(manifest))


if __name__ == '__main__':
    main()
