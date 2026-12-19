"""Embed MultiMWP Urdu questions with the pinned encoder and freeze two-shot selections.

--dataset multimwp_v1 (default): v1 text, original 31 dev questions (dev_31_archive.jsonl), seed 42 -> multimwp_v1_plan.json
--dataset multimwp_v2: v2 corrected text, 101 dev questions, random seeds 42/43/44 + similarity -> multimwp_v2_plan.json

Two steps, so model weights are needed only once:

  --embed   compute genuine vectors for every pool and dev Urdu question with the pinned encoder
            (needs sentence-transformers/torch, see requirements-encoder.txt; downloads the encoder once)
  (default) replay Rayyan's production random and cosine selectors on the saved vectors, without
            loading weights, and write data/selection/multimwp_v1_plan.json

The GSM8K pilot plan (data/selection/approved_plan.json) and its vectors are not touched.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np  # noqa: E402
from src.selection import select_examples  # noqa: E402
from src.selection.similarity import EmbeddingCache, text_key  # noqa: E402

ENCODER = 'sentence-transformers/paraphrase-multilingual-mpnet-base-v2'
REVISION = '4328cf26390c98c5e3c738b4460a05b95f4911f5'
CACHE_KEY = 'sentence-transformers_paraphrase-multilingual-mpnet-base-v2_' + REVISION
# dataset -> (folder, dev file, dev count, vector cache folder, plan, random seeds). Similarity always uses seed 42.
DATASETS = {
    'multimwp_v1': ('data/processed/multimwp_v1', 'dev_31_archive.jsonl', 31, 'data/selection/vectors_multimwp_v1',
                    'data/selection/multimwp_v1_plan.json', (42,)),
    'multimwp_v2': ('data/processed/multimwp_v2', 'dev.jsonl', 101, 'data/selection/vectors_multimwp_v2',
                    'data/selection/multimwp_v2_plan.json', (42, 43, 44)),
}
DATASET = 'multimwp_v1'


def paths(dataset=None):
    folder, dev_file, n_dev, cache_dir, plan, seeds = DATASETS[dataset or DATASET]
    return ROOT / folder, ROOT / folder / dev_file, n_dev, ROOT / cache_dir, ROOT / plan, seeds


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def canonical_sha(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def load():
    data, dev_path, n_dev, _, _, _ = paths()
    pool = [json.loads(l) for l in (data / 'demo_pool.jsonl').read_text().splitlines()]
    dev = [json.loads(l) for l in dev_path.read_text().splitlines()]
    if len(pool) != 240 or len(dev) != n_dev or {p['id'] for p in pool} & {d['id'] for d in dev}:
        raise ValueError(f'Expected 240 pool and {n_dev} disjoint dev records')
    if not all(p['verified'] is True for p in pool):
        raise ValueError('Every pool demonstration must be verified')
    return pool, dev


def embed():
    from src.selection.encoders import SentenceTransformerEncoder
    pool, dev = load()
    encoder = SentenceTransformerEncoder(ENCODER, revision=REVISION, device='cpu')
    cache = EmbeddingCache(paths()[3], CACHE_KEY)
    texts = [r['question_ur'] for r in pool + dev]
    cache.get_many(texts, encoder)
    resolved = encoder.cache_key
    if REVISION not in resolved:
        raise ValueError(f'Encoder resolved to an unexpected revision: {resolved}')
    truncated = len(getattr(encoder, 'truncated_texts', []))
    print(json.dumps({'cache': str(cache.path.relative_to(ROOT)), 'vectors': len(cache), 'newly_encoded': cache.n_encoded,
                      'encoder_cache_key': resolved, 'n_truncated_texts': truncated, 'sha256': sha(cache.path)}))


def freeze():
    pool, dev = load()
    data, dev_path, _, cache_dir, plan_path, seeds = paths()
    cache_path = cache_dir / f'{CACHE_KEY}.npz'
    cache = EmbeddingCache(cache_dir, CACHE_KEY)
    with np.load(cache_path, allow_pickle=False) as arrays:
        if arrays['vectors'].shape[1] != 768 or not np.isfinite(arrays['vectors']).all():
            raise ValueError('Unexpected cached vector shape or values')
    if any(text_key(r['question_ur']) not in cache._store for r in pool + dev):
        raise ValueError('A question has no genuine vector; run with --embed first')

    class NoEncoding:
        cache_key = CACHE_KEY

        def encode(self, texts):
            raise ValueError('Missing genuine vector; run with --embed first')

    pairs = []
    for query in dev:
        for strategy in ('random', 'similarity'):
            for seed in (seeds if strategy == 'random' else (42,)):
                ids = select_examples({'id': query['id'], 'question_ur': query['question_ur']}, pool,
                                      2, strategy, seed, encoder=NoEncoding(), cache=cache)
                pairs.append({'question_id': query['id'], 'question_ur_sha256': text_key(query['question_ur']),
                              'strategy': strategy, 'seed': seed, 'shot_count': 2, 'demo_ids': ids})
    output = {'kind': 'real_frozen_selection', 'dataset': DATASET, 'owner': 'Rayyan Hasib',
              'encoder_id': ENCODER, 'encoder_revision': REVISION, 'embedding_cache_sha256': sha(cache_path),
              'method': 'Rayyan production random and cosine selectors replayed on genuine pinned-encoder vectors',
              'pool_records': len(pool), 'dev_records': len(dev), 'pool_canonical_sha256': canonical_sha(pool),
              'input_files': {'demo_pool.jsonl': sha(data / 'demo_pool.jsonl'), 'dev.jsonl': sha(dev_path)},
              'pairs': pairs}
    plan_path.write_text(json.dumps(output, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'path': str(plan_path.relative_to(ROOT)), 'sha256': sha(plan_path), 'pairs': len(pairs)}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--embed', action='store_true', help='compute vectors with the pinned encoder (downloads it once)')
    parser.add_argument('--dataset', choices=sorted(DATASETS), default='multimwp_v1')
    args = parser.parse_args()
    DATASET = args.dataset
    embed() if args.embed else freeze()
