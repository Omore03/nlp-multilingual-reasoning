"""Regression tests for the final-integration scripts (audit, M7 sampling, supplementary statistics)."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / f'{name}.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_arithmetic_flag_handles_unary_minus():
    m7 = load('m7_sample_failures')
    assert m7.arithmetic_errors('so -5 + 18 = 13') == []
    assert m7.arithmetic_errors('3 + 4 = 8') == ['3+4=8 (true 7)']
    assert m7.arithmetic_errors('12 × 3 = 36 and 36 - 6 = 30') == []


needs_results = pytest.mark.skipif(not (ROOT / 'results/multimwp_v2_gemma3_1b_structure/pilot_raw.jsonl').exists(),
                                   reason='final journals not present')


@needs_results
def test_m7_sample_is_reproducible():
    m7 = load('m7_sample_failures')
    items = m7.build()
    committed = [json.loads(l) for l in (ROOT / 'reports/m7/sample.jsonl').read_text().splitlines()]
    assert [i['item_id'] for i in items] == [c['item_id'] for c in committed]
    assert len(items) == 80 and all(not i['raw_response'] is None for i in items)


@needs_results
def test_final_audit_passes():
    audit = load('audit_final')
    data, pool, dev = audit.audit_dataset()
    runs = audit.audit_runs(pool, dev)
    assert audit.failures == []
    assert runs['_total_records'] == 3131
    assert runs['P']['total'] == 245 and runs['B5']['total'] == 175


def test_mcnemar_and_holm_known_values():
    fa = load('final_analysis')
    assert fa.mcnemar(0, 0) == 1.0
    assert abs(fa.mcnemar(21, 7) - 0.0125) < 1e-3
    assert fa.holm([0.01, 0.04, 0.03, 0.5]) == [0.04, 0.09, 0.09, 0.5]
