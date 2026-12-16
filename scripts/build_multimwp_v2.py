"""Build MultiMWP v2 from the frozen v1 files plus reviewed text corrections.

v1 stays unchanged: Rayyan's MultiMWP runs depend on it. v2 applies
data/processed/multimwp_v2/corrections.json on top of v1 and normalises
spacing. Answers, IDs, splits and worked solutions are never edited.
Review fields on corrected development questions are reset until approval.

An item whose question text was corrected (beyond spacing) is written with
verified=false until its correction is marked "approved": true in
corrections.json, so the runner refuses the demonstration pool until Hussain
has reviewed it.

    python scripts/build_multimwp_v2.py          # write v2
    python scripts/build_multimwp_v2.py --check  # verify files on disk match a rebuild
    python scripts/build_multimwp_v2.py --approve-all --reviewed-by "Name" --review-date 2026-12-16
        # record that a named person reviewed and accepted every correction, then rebuild
"""
import argparse
import csv
import hashlib
import io
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V1 = ROOT / 'data/processed/multimwp_v1'
V2 = ROOT / 'data/processed/multimwp_v2'
FIELDS = ('question_en', 'question_ur')
CATEGORIES = {'meaning', 'translation', 'consistency', 'grammar', 'typo'}
URDU_DIGITS = str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩', '01234567890123456789')


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def jsonl_text(rows):
    return ''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in rows)


def sha256(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def normalise_spacing(text, field):
    """Whitespace-only clean-up; never changes words or numbers."""
    text = text.replace('​', '').replace('﻿', '')
    text = re.sub(r'[ \t]+', ' ', text).strip()
    if field == 'question_en':
        text = re.sub(r" +([.,?!;:])", r'\1', text)
        text = re.sub(r" +'s\b", "'s", text)
    else:
        text = re.sub(r' +([۔،؟])', r'\1', text)
    return text


def numbers(text):
    return sorted(re.findall(r'\d+(?:\.\d+)?', text.translate(URDU_DIGITS).replace(',', '')))


def build():
    demos, dev = read_jsonl(V1 / 'demo_pool.jsonl'), read_jsonl(V1 / 'dev.jsonl')
    corrections = json.loads((V2 / 'corrections.json').read_text(encoding='utf-8'))
    rows = {row['id']: ('demo', row) for row in demos}
    rows.update({row['id']: ('dev', row) for row in dev})
    if len(rows) != len(demos) + len(dev):
        raise ValueError('Demonstration and development IDs overlap in v1')

    by_key = {}
    for c in corrections:
        if c['id'] not in rows or c['field'] not in FIELDS or c['category'] not in CATEGORIES:
            raise ValueError(f'Bad correction entry: {c}')
        if type(c['approved']) is not bool or not c['reason'].strip():
            raise ValueError(f'Correction needs a reason and a boolean approved flag: {c}')
        if (c['id'], c['field']) in by_key:
            raise ValueError(f'Duplicate correction for {c["id"]} {c["field"]}')
        by_key[(c['id'], c['field'])] = c

    changes, out = [], {'demo': [], 'dev': []}
    for split, source in (('demo', demos), ('dev', dev)):
        for original in source:
            row, pending = dict(original), False
            for field in FIELDS:
                old = original[field]
                fix = by_key.get((row['id'], field))
                new = normalise_spacing(fix['new'] if fix else old, field)
                if new == old:
                    if fix:
                        raise ValueError(f'Correction does not change text: {row["id"]} {field}')
                    continue
                category = fix['category'] if fix else 'format'
                approved = fix['approved'] if fix else True
                pending |= not approved
                row[field] = new
                changes.append({'id': row['id'], 'split': split, 'field': field, 'category': category,
                                'reason': fix['reason'] if fix else 'Spacing / invisible characters only',
                                'approved': approved, 'old': old, 'new': new})
            if numbers(row['question_en']) != numbers(row['question_ur']):
                raise ValueError(f'English and Urdu numbers differ after correction: {row["id"]}')
            if pending:
                row['verified'] = False
                if split == 'dev':
                    # v1 review applies to the original wording, not this correction.
                    row['review_status'] = 'pending_correction_review'
                    row['answer_review_status'] = 'pending_correction_review'
            out[split].append(row)
    return out['demo'], out['dev'], changes


def changes_csv(changes):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=['id', 'split', 'field', 'category', 'reason', 'approved', 'old', 'new'],
                            lineterminator='\n')
    writer.writeheader()
    writer.writerows(changes)
    return buffer.getvalue()


def review_record():
    path = V2 / 'review.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else None


def manifest(demos, dev, changes, outputs):
    content = [c for c in changes if c['category'] != 'format']
    return {
        'review': review_record(),
        'built_from': {name: sha256((V1 / name).read_text(encoding='utf-8')) for name in ('demo_pool.jsonl', 'dev.jsonl')},
        'corrections_sha256': sha256((V2 / 'corrections.json').read_text(encoding='utf-8')),
        'outputs_sha256': {name: sha256(text) for name, text in outputs.items()},
        'counts': {
            'demonstrations': len(demos), 'development': len(dev),
            'items_with_content_corrections': len({c['id'] for c in content}),
            'content_corrections': len(content),
            'content_corrections_by_category': {k: sum(c['category'] == k for c in content) for k in sorted(CATEGORIES)},
            'spacing_only_edits': sum(c['category'] == 'format' for c in changes),
            'corrections_pending_review': sum(not c['approved'] for c in content),
            'demonstrations_pending_review': sum(row['verified'] is False for row in demos),
            'development_pending_review': sum(row.get('verified') is False for row in dev),
        },
        'unchanged': 'IDs, splits, answers, worked solutions, families and source metadata are identical to v1; corrected review fields are reset pending approval',
    }


def render():
    demos, dev, changes = build()
    outputs = {'demo_pool.jsonl': jsonl_text(demos), 'dev.jsonl': jsonl_text(dev), 'changes.csv': changes_csv(changes)}
    outputs['manifest.json'] = json.dumps(manifest(demos, dev, changes, outputs), ensure_ascii=False, indent=2) + '\n'
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--check', action='store_true', help='fail if files on disk differ from a rebuild')
    parser.add_argument('--approve-all', action='store_true', help='mark every correction approved (needs --reviewed-by)')
    parser.add_argument('--reviewed-by', help='full name of the person who reviewed the corrections')
    parser.add_argument('--review-date', help='ISO date of the review (YYYY-MM-DD)')
    args = parser.parse_args()
    if args.approve_all:
        if not args.reviewed_by or not args.review_date:
            sys.exit('--approve-all needs --reviewed-by and --review-date')
        date.fromisoformat(args.review_date)
        path = V2 / 'corrections.json'
        corrections = json.loads(path.read_text(encoding='utf-8'))
        for c in corrections:
            c['approved'] = True
        path.write_text(json.dumps(corrections, ensure_ascii=False, indent=1), encoding='utf-8')
        (V2 / 'review.json').write_text(json.dumps({
            'reviewed_by': args.reviewed_by, 'review_date': args.review_date,
            'scope': f'all {len(corrections)} corrections in corrections.json accepted as written'},
            ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    outputs = render()
    if args.check:
        stale = [name for name, text in outputs.items()
                 if not (V2 / name).exists() or (V2 / name).read_text(encoding='utf-8') != text]
        if stale:
            sys.exit(f'MultiMWP v2 is out of date: {", ".join(stale)}. Run scripts/build_multimwp_v2.py')
        print('MultiMWP v2 files match a fresh build')
        return
    for name, text in outputs.items():
        (V2 / name).write_text(text, encoding='utf-8')
    print(json.dumps(json.loads(outputs['manifest.json'])['counts'], indent=2))


if __name__ == '__main__':
    main()
