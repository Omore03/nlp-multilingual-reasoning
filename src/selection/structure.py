"""Structure-aware demonstration selection (FINAL_PROJECT_README.md, section 5).

Components: (1) structure matching on operation multisets and step counts, (2) similarity of English
question text with names and numbers masked, (4) MMR diversity for the second example.

Fixed settings (section 5.4, set before any run; do not tune on dev):
    struct(q,d) = 0.6 * F1(ops_q, ops_d) + 0.4 * (1 - |n_q - n_d| / max(n_q, n_d))
    score(q,d)  = 1.0 * struct(q,d) + 0.5 * sim(q,d)
    d1 = argmax score;  d2 = argmax_{d != d1} score(q,d) - 0.5 * cosine(d, d1)

Question-side operations come from the model's own zero-shot E-E-E draft, never from the gold answer.
Fallback when no step parses: n_q = (numbers in the question) - 1, operations unknown, and struct keeps
only its step-count term (0.4 * step agreement; the operation term is dropped, weights unchanged).
Ties break on the smaller demonstration ID, so selection is deterministic.

Pure functions only: no model, encoder or file access here (see scripts/freeze_structure_selection.py).
"""
from collections import Counter
import re

import numpy as np

W_OPS, W_STEPS = 0.6, 0.4
W_STRUCT, W_SIM = 1.0, 0.5
MMR_PENALTY = 0.5
ROUND = 10  # score rounding before ranking, so float noise cannot reorder ties

_OPS = {'+': '+', '-': '-', '−': '-', '–': '-', '*': '*', 'x': '*', 'X': '*', '×': '*', '·': '*',
        '/': '/', '÷': '/'}
_NUM = r'\d[\d,]*(?:\.\d+)?'
_OP = r'[-+*/x×÷−–·X]'
# A chain "a op b [op c ...] = r". Parentheses, $ and spaces are removed first (see _clean).
_CHAIN = re.compile(rf'(?<![\w.])({_NUM}(?:{_OP}{_NUM})+)=({_NUM})(?![\d])')
_SPLIT = re.compile(rf'({_OP})')

# Capitalised words that are not person names, excluded from automatic name detection.
NOT_NAMES = frozenset({'I', 'T', 'The', 'SMS', 'CDs', 'Dad', 'A', 'An'})
# Names seen only at the start of a sentence in MultiMWP v2 question_en (read 17 Dec 2026, question
# text only), so the non-initial capitalisation rule cannot find them. Plus the plan's named examples.
NAME_LIST = frozenset("""Adam Akka Amy Bandara Betty Christina Ellen Frank Garrett George Guzman Hilt Isabel Jane
Jason Jenny Jesse Kaleb Kirsten Lucy Martha Mitch Namila Ned Nikki Nimala Oliver Paul Randy Sandy Santiago
Senaka Shiela Sumana Teresa Tessa Tori Tyler Warren Wijesekera Kamal Nimal Sunil""".split())


def _clean(text):
    text = text.replace('\u00a0', ' ')
    # LaTeX used in drafts (added 17 Dec after reading unparsed B5 drafts; format only, no answers read):
    # \text{units} dropped, \frac{a}{b} -> a/b, \times and \cdot -> ×, \div -> ÷.
    text = re.sub(r'\\text\{[^}]*\}', ' ', text)
    text = re.sub(r'\\frac\{([^}]*)\}\{([^}]*)\}', r'(\1)/(\2)', text)
    text = text.replace('\\times', '×').replace('\\cdot', '×').replace('\\div', '÷')
    text = re.sub(r'[{}\\]', ' ', text)
    text = re.sub(r'[()\[\]$*]{2,}', ' ', text)  # markdown bold markers, not multiplication
    text = re.sub(r'[()\[\]$]', '', text)
    # Up to two unit words between a number and the next operator: "4 kg + 2 kg = 6 kg" -> "4 + 2 = 6".
    text = re.sub(r'(\d)\s+(?:[A-Za-z/]+\s+)?[A-Za-z/]+\s*(?=[-+×÷*/=−–·]\s*\d)', r'\1 ', text)
    text = re.sub(r'(?<=\d)\s*([-+*/x×÷−–·X=])\s*(?=\d)', r'\1', text)  # "3 x 4 = 12" -> "3x4=12"
    return text


def extract_steps(text):
    """Arithmetic steps written as 'a op b [op c] = r'. Returns a list of operation lists, one per step
    (a chain with k operators counts as k steps). Exact duplicate equations are counted once."""
    seen, steps = set(), []
    for lhs, rhs in _CHAIN.findall(_clean(text)):
        eq = (lhs.replace(',', ''), rhs.replace(',', ''))
        if eq in seen:
            continue
        seen.add(eq)
        ops = [_OPS[o] for o in _SPLIT.findall(lhs)]
        steps.extend([o] for o in ops)
    return steps


def operations(text):
    """(operation Counter, step count) from a worked solution or a model draft; (None, 0) if nothing parses."""
    steps = extract_steps(text)
    if not steps:
        return None, 0
    return Counter(op for s in steps for op in s), len(steps)


def count_numbers(text):
    return len(re.findall(rf'(?<![\w.]){_NUM}', text))


def fallback_steps(question_en):
    return max(1, count_numbers(question_en) - 1)


def multiset_f1(a, b):
    overlap = sum((a & b).values())
    if not overlap:
        return 0.0
    p, r = overlap / sum(b.values()), overlap / sum(a.values())
    return 2 * p * r / (p + r)


def step_agreement(n_q, n_d):
    return 1 - abs(n_q - n_d) / max(n_q, n_d)


def struct_score(ops_q, n_q, ops_d, n_d):
    """ops_q None means the draft did not parse: only the step-count term is used."""
    steps = W_STEPS * step_agreement(n_q, n_d)
    return steps if ops_q is None else W_OPS * multiset_f1(ops_q, ops_d) + steps


def name_set(texts):
    """Person names: capitalised words that occur somewhere not at a sentence start, plus NAME_LIST."""
    names = set(NAME_LIST)
    for text in texts:
        for sentence in re.split(r'(?<=[.?!])\s+', text):
            words = re.findall(r"[A-Za-z]+", sentence)
            names.update(w for w in words[1:] if w[0].isupper() and w not in NOT_NAMES)
    return frozenset(names)


def mask(text, names):
    """Replace numbers with N and names with PERSON."""
    text = re.sub(rf'(?<![\w.]){_NUM}', 'N', text)
    return re.sub(r"[A-Za-z]+", lambda m: 'PERSON' if m.group(0) in names else m.group(0), text)


def _rank(items):
    """items: (score, id). Highest score first, then smaller ID."""
    return sorted(items, key=lambda x: (-round(x[0], ROUND), x[1]))


def select(query, pool_features, sim, pool_ids, k=2, use_struct=True, use_sim=True, use_mmr=True, pool_sim=None):
    """Choose k demonstration IDs for one question.

    query: {'ops': Counter|None, 'n': int}; pool_features: id -> {'ops': Counter, 'n': int};
    sim: cosine of the query against each pool item (array aligned with pool_ids);
    pool_sim: pool x pool cosine matrix (needed for MMR). Returns (ids, details).
    """
    scores = {}
    for i, pid in enumerate(pool_ids):
        f = pool_features[pid]
        s = W_STRUCT * struct_score(query['ops'], query['n'], f['ops'], f['n']) if use_struct else 0.0
        if use_sim:
            s += W_SIM * float(sim[i])
        scores[pid] = s
    ranked = _rank([(s, pid) for pid, s in scores.items()])
    chosen = [ranked[0][1]]
    index = {pid: i for i, pid in enumerate(pool_ids)}
    while len(chosen) < k:
        if use_mmr:
            cand = [(scores[pid] - MMR_PENALTY * max(float(pool_sim[index[pid], index[c]]) for c in chosen), pid)
                    for pid in pool_ids if pid not in chosen]
        else:
            cand = [(scores[pid], pid) for pid in pool_ids if pid not in chosen]
        chosen.append(_rank(cand)[0][1])
    details = [{'id': pid, 'score': round(scores[pid], 6),
                'struct': round(struct_score(query['ops'], query['n'], pool_features[pid]['ops'],
                                             pool_features[pid]['n']), 6),
                'sim': round(float(sim[index[pid]]), 6)} for pid in chosen]
    return chosen, details


def cosine_matrix(a, b):
    a = a / np.linalg.norm(a, axis=1, keepdims=True)
    b = b / np.linalg.norm(b, axis=1, keepdims=True)
    return a @ b.T
