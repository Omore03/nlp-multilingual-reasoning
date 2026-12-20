"""Run from the final project checkout with Python and numpy. Read-only post-hoc checks."""

from pathlib import Path
import sys, json, hashlib
from collections import defaultdict, Counter
import numpy as np

sys.path.insert(0, str(Path.cwd()))
from src.selection.structure import operations


def rows(f):
    return [json.loads(line) for line in Path(f).read_text().splitlines()]


base = "data/processed/multimwp_v2"
dev = {r["id"] for r in rows(base + "/dev.jsonl")}
held = {r["id"] for r in rows(base + "_heldout/test.jsonl")}
pool = {r["id"] for r in rows(base + "_heldout/demo_pool.jsonl")}
ref = {
    r["id"]: operations(r["reasoning_en"])[0] for r in rows(base + "/demo_pool.jsonl")
}
assert (
    all(ref.values())
    and held.isdisjoint(pool)
    and held | pool == set(ref)
    and dev.isdisjoint(ref)
)
plans = {}
for f in Path("data/selection").glob("multimwp_v2*plan.json"):
    p = json.loads(f.read_text())
    for x in p["pairs"]:
        key = x["question_id"], x["strategy"], x["seed"]
        assert key not in plans
        plans[key] = x["demo_ids"]
    if f.name == "multimwp_v2_heldout_structure_plan.json":
        hp = p
D = defaultdict(dict)
for f in sorted(Path("results").glob("multimwp_v2*/pilot_evaluated.jsonl")):
    for r in rows(f):
        q, t, c = r["question_id"], r["strategy"], r["condition"]
        assert r["status"] == "success" and q in dev | held
        if t != "none":
            assert r["demo_ids"] == plans[q, t, r["seed"]]
        arm = t + str(r["seed"]) if t == "random" else t
        assert (q, c) not in D[arm]
        D[arm][q, c] = int(r["correct"])
assert sum(map(len, D.values())) == 4435
orig = sorted(q for q in dev if q.startswith("multimwp-"))
auth = sorted(dev - set(orig))
assert (len(orig), len(auth)) == (31, 70)
for qs in [orig, auth, sorted(dev), sorted(held)]:
    print("questions", len(qs))
    for arm, v in D.items():
        vals = [n for (q, c), n in v.items() if q in qs]
        if vals:
            assert len(vals) == len(qs) * (3 if arm == "none" else 4)
            print(arm, sum(vals), len(vals))
    if qs == sorted(held):
        continue
    groups = defaultdict(list)
    for q in qs:
        g = q if q in orig else q.rsplit("-", 1)[0]
        groups[g].append(
            sum(
                D["structure_nommr"][q, c] - D["masked_similarity"][q, c]
                for c in ["U-U-U", "U-U-E", "U-E-E", "E-E-E"]
            )
        )
    rng = np.random.default_rng(20261220)
    idx = rng.integers(len(groups), size=(10000, len(groups)))
    sums = np.array(list(map(sum, groups.values())))
    sizes = np.array(list(map(len, groups.values())))
    print(
        "cluster sizes",
        Counter(sizes),
        "A2-A1 pp and percentile interval",
        25 * sums.sum() / sizes.sum(),
        np.percentile(25 * sums[idx].sum(1) / sizes[idx].sum(1), [2.5, 97.5]),
    )
s = hp["draft_source"]
assert hashlib.sha256(Path(s["path"]).read_bytes()).hexdigest() == s["sha256"]
draft = {
    r["question_id"]: operations(r["raw_response"])[0]
    for r in rows(s["path"])
    if r["condition"] == "E-E-E"
}
assert set(draft) == held
for r in hp["questions"]:
    o = draft[r["question_id"]]
    assert bool(o) == r["draft_parsed"] and (dict(o) if o else None) == r["ops"]
print(
    "parsed and exact",
    sum(bool(x) for x in draft.values()),
    sum(draft[q] == ref[q] for q in held),
)
for t in ["random", "similarity", "structure"]:
    hits = []
    for q in sorted(held):
        ids = plans[q, t, 42]
        assert len(set(ids)) == 2 and set(ids) <= pool
        hits.append(sum(ref[q] == ref[d] for d in ids))
    print(t, sum(hits), "of 120, hits per question", Counter(hits))
for c in ["U-U-U", "U-U-E", "U-E-E", "E-E-E"]:
    print(
        c,
        Counter(D["structure_nommr"][q, c] - D["masked_similarity"][q, c] for q in dev),
    )
from src.selection import structure as S
from src.selection.similarity import EmbeddingCache, text_key
from scripts.freeze_structure_selection import CACHE_DIR, CACHE_KEY

allpool = rows(base + "/demo_pool.jsonl")
names = S.name_set([x["question_en"] for x in allpool + rows(base + "/dev.jsonl")])
cache = EmbeddingCache(CACHE_DIR, CACHE_KEY)
byid = {x["id"]: x for x in allpool}
ids = sorted(ref)
V = np.stack(
    [cache._store[text_key(S.mask(byid[q]["question_en"], names))] for q in ids]
)
sim = S.cosine_matrix(V, V)
features = {q: dict(ops=o, n=sum(o.values())) for q, o in ref.items()}
counts = Counter()
for i, q in enumerate(ids):
    IX = [j for j in range(len(ids)) if j != i]
    others = [ids[j] for j in IX]
    if not any(ref[q] == ref[d] for d in others):
        continue
    counts["eligible"] += 1
    for structural in (True, False):
        picks, _ = S.select(
            features[q],
            features,
            sim[i, IX],
            others,
            use_struct=structural,
            use_mmr=structural,
            pool_sim=sim[np.ix_(IX, IX)],
        )
        counts["P" if structural else "A1"] += sum(ref[q] == ref[d] for d in picks)
print("reference-based leave-one-out", counts)
from math import comb

p = []
for c in ["U-U-U", "U-U-E", "U-E-E", "E-E-E"]:
    diff = Counter(D["structure"][q, c] - D["structure_nommr"][q, c] for q in dev)
    n = diff[1] + diff[-1]
    p.append(
        min(1, 2 * sum(comb(n, j) for j in range(min(diff[1], diff[-1]) + 1)) / 2**n)
    )
print("A2 vs P raw p", p, "Holm all 1", min(p) * 4 >= 1)
