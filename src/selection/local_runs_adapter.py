"""Serve the frozen plans of the local confirmatory runs (docs/LOCAL_RUNS_PLAN.md).

select_examples_ur              : P-ur on dev, data/selection/multimwp_v2_structure_ur_plan.json, strategy 'structure_ur'
select_examples_heldout         : B1 random + B4 similarity on the held-out split, data/selection/multimwp_v2_heldout_plan.json
select_examples_heldout_structure : P on the held-out split, data/selection/multimwp_v2_heldout_structure_plan.json
Built by scripts/freeze_structure_variant.py and scripts/freeze_heldout_selection.py. Same guards as the other
frozen-plan adapters: only the query ID and Urdu question cross the boundary, and the pool must match the plan.
"""
from pathlib import Path

from .multimwp_adapter import MANIFESTS, plan_provenance, serve_plan

ROOT = Path(__file__).resolve().parents[2]
PLAN_UR = ROOT / 'data/selection/multimwp_v2_structure_ur_plan.json'
PLAN_HELDOUT = ROOT / 'data/selection/multimwp_v2_heldout_plan.json'
PLAN_HELDOUT_STRUCTURE = ROOT / 'data/selection/multimwp_v2_heldout_structure_plan.json'
HELDOUT_MANIFEST = ROOT / 'data/processed/multimwp_v2_heldout/manifest.json'


def select_examples_ur(query, pool, k, strategy, seed):
    return serve_plan(PLAN_UR, 'multimwp_v2', query, pool, k, strategy, seed)


def select_examples_heldout(query, pool, k, strategy, seed):
    return serve_plan(PLAN_HELDOUT, 'multimwp_v2_heldout', query, pool, k, strategy, seed)


def select_examples_heldout_structure(query, pool, k, strategy, seed):
    return serve_plan(PLAN_HELDOUT_STRUCTURE, 'multimwp_v2_heldout', query, pool, k, strategy, seed)


select_examples_ur.provenance = lambda: plan_provenance(PLAN_UR, MANIFESTS['multimwp_v2'])
select_examples_heldout.provenance = lambda: plan_provenance(PLAN_HELDOUT, HELDOUT_MANIFEST)
select_examples_heldout_structure.provenance = lambda: plan_provenance(PLAN_HELDOUT_STRUCTURE, HELDOUT_MANIFEST)
