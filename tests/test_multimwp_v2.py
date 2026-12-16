"""MultiMWP v2: corrected text on top of frozen v1, with nothing else changed."""
import importlib.util
import json
from pathlib import Path

import pytest

from src.inference.contracts import load_records

ROOT = Path(__file__).resolve().parents[1]
V1, V2 = ROOT / 'data/processed/multimwp_v1', ROOT / 'data/processed/multimwp_v2'
spec = importlib.util.spec_from_file_location('build_multimwp_v2', ROOT / 'scripts/build_multimwp_v2.py')
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


def rows(path):
    return {r['id']: r for r in builder.read_jsonl(path)}


def test_files_on_disk_match_a_fresh_build():
    for name, text in builder.render().items():
        assert (V2 / name).read_text(encoding='utf-8') == text, name


@pytest.mark.parametrize('name', ['demo_pool.jsonl', 'dev.jsonl'])
def test_only_question_text_and_review_flag_change(name):
    old, new = rows(V1 / name), rows(V2 / name)
    assert list(old) == list(new)
    for key, row in old.items():
        mutable = ('question_en', 'question_ur', 'verified', 'review_status', 'answer_review_status')
        assert {k: v for k, v in new[key].items() if k not in mutable} == \
               {k: v for k, v in row.items() if k not in mutable}


def test_english_and_urdu_numbers_agree_everywhere():
    for name in ('demo_pool.jsonl', 'dev.jsonl'):
        for row in rows(V2 / name).values():
            assert builder.numbers(row['question_en']) == builder.numbers(row['question_ur']), row['id']


@pytest.mark.parametrize('name', ['demo_pool.jsonl', 'dev.jsonl'])
def test_unreviewed_items_are_not_marked_verified(name):
    pending = {c['id'] for c in json.loads((V2 / 'corrections.json').read_text(encoding='utf-8')) if not c['approved']}
    for key, row in rows(V2 / name).items():
        assert row['verified'] is (key not in pending)
        if name == 'dev.jsonl':
            expected = 'pending_correction_review' if key in pending else 'reviewed'
            assert row['review_status'] == expected
            expected_answer = 'pending_correction_review' if key in pending else 'correct'
            assert row['answer_review_status'] == expected_answer


def test_runner_refuses_pool_until_review_and_accepts_dev():
    assert len(load_records(V2 / 'dev.jsonl')) == len(rows(V1 / 'dev.jsonl')) == 101
    if any(r['verified'] is False for r in rows(V2 / 'demo_pool.jsonl').values()):
        with pytest.raises(ValueError, match='human verified'):
            load_records(V2 / 'demo_pool.jsonl', demonstration=True)
    else:
        assert len(load_records(V2 / 'demo_pool.jsonl', demonstration=True)) == 240


def test_known_meaning_errors_are_fixed():
    dev, demos = rows(V2 / 'dev.jsonl'), rows(V2 / 'demo_pool.jsonl')
    assert 'رہ گئی ہیں' not in dev['multimwp-simple-2831']['question_ur']   # '12 tables remain' (answer 96)
    assert 'نمل کو 5' in demos['multimwp-simple-0788']['question_ur']      # Amal gives Nimal, not the reverse
    assert 'ہر ایک کو 15' in demos['multimwp-simple-2533']['question_ur']  # 15 apples each
    assert 'لامحدود' not in demos['multimwp-simple-1123']['question_ur']    # unreadable Urdu replaced


def test_spacing_normaliser_only_touches_whitespace():
    assert builder.normalise_spacing("Mike 's age , is 11 .", 'question_en') == "Mike's age, is 11."
    assert builder.normalise_spacing('دو  عدد ۔', 'question_ur') == 'دو عدد۔'
    assert builder.normalise_spacing('30​​ کا', 'question_ur') == '30 کا'
