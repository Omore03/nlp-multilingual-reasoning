"""Serve the frozen structure-aware MultiMWP v2 plan (data/selection/multimwp_v2_structure_plan.json).

Strategies: structure (P), masked_similarity (A1), structure_nommr (A2). Same guards as the other
frozen-plan adapters; built by scripts/freeze_structure_selection.py after the zero-shot run (B5).
"""
from pathlib import Path

from .multimwp_adapter import MANIFESTS, plan_provenance, serve_plan

ROOT = Path(__file__).resolve().parents[2]
PLAN = ROOT / 'data/selection/multimwp_v2_structure_plan.json'


def select_examples(query, pool, k, strategy, seed):
    return serve_plan(PLAN, 'multimwp_v2', query, pool, k, strategy, seed)


select_examples.provenance = lambda: plan_provenance(PLAN, MANIFESTS['multimwp_v2'])
