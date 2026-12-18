"""Serve frozen MultiMWP selections without loading weights.

select_examples     -> data/selection/multimwp_v1_plan.json (v1 text, original 31 dev questions; 9 Dec runs)
select_examples_v2  -> data/selection/multimwp_v2_plan.json (v2 corrected text, 101 dev questions)

Same contract as pilot_adapter: only the query ID and Urdu question cross the selector boundary, and the
pool must match the pool the plan was frozen against. Plans built by scripts/freeze_multimwp_selection.py.
serve_plan is shared with the structure-aware adapter.
"""
import hashlib
import json
from pathlib import Path

from .encoders import normalize_urdu

ROOT = Path(__file__).resolve().parents[2]
PLAN = ROOT / 'data/selection/multimwp_v1_plan.json'
PLAN_V2 = ROOT / 'data/selection/multimwp_v2_plan.json'
MANIFESTS = {'multimwp_v1': ROOT / 'data/processed/multimwp_v1/expansion_manifest.json',
             'multimwp_v2': ROOT / 'data/processed/multimwp_v2/manifest.json'}


def _digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def plan_provenance(plan_path, manifest_path):
    plan = json.loads(Path(plan_path).read_text())
    keys = ('kind', 'dataset', 'encoder_id', 'encoder_revision', 'embedding_cache_sha256')
    out = {k: plan.get(k) for k in keys}
    out['frozen_plan_sha256'] = hashlib.sha256(Path(plan_path).read_bytes()).hexdigest()
    out['dataset_manifest_sha256'] = hashlib.sha256(Path(manifest_path).read_bytes()).hexdigest()
    return out


def serve_plan(plan_path, dataset, query, pool, k, strategy, seed):
    plan = json.loads(Path(plan_path).read_text())
    if plan.get('kind') != 'real_frozen_selection' or plan.get('dataset') != dataset \
            or _digest(pool) != plan['pool_canonical_sha256']:
        raise ValueError(f'Pool differs from the frozen {dataset} selection; regenerate the plan')
    if set(query) != {'id', 'question_ur'}:
        raise ValueError('Only the query ID and Urdu question may cross the selector boundary')
    query_hash = hashlib.sha256(normalize_urdu(query['question_ur']).encode()).hexdigest()
    rows = [p for p in plan['pairs'] if (p['question_id'], p['strategy'], p['seed'], p['shot_count']) ==
            (query['id'], strategy, seed, k)]
    if len(rows) != 1 or rows[0]['question_ur_sha256'] != query_hash:
        raise ValueError(f'Query/settings differ from the frozen {dataset} selection')
    return list(rows[0]['demo_ids'])


def select_examples(query, pool, k, strategy, seed):
    return serve_plan(PLAN, 'multimwp_v1', query, pool, k, strategy, seed)


def select_examples_v2(query, pool, k, strategy, seed):
    return serve_plan(PLAN_V2, 'multimwp_v2', query, pool, k, strategy, seed)


select_examples.provenance = lambda: plan_provenance(PLAN, MANIFESTS['multimwp_v1'])
select_examples_v2.provenance = lambda: plan_provenance(PLAN_V2, MANIFESTS['multimwp_v2'])
