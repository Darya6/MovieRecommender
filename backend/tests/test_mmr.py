"""Тесты MMR: не требуют torch и обученных артефактов."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.mmr import MMRRecommender  # noqa: E402


class MatrixSim:
    def __init__(self, matrix, movie_to_idx):
        self.matrix = matrix
        self.movie_to_idx = movie_to_idx

    def __call__(self, a, b):
        ia, ib = self.movie_to_idx.get(int(a)), self.movie_to_idx.get(int(b))
        if ia is None or ib is None:
            return 0.0
        return float(self.matrix[ia, ib])


class FakeBase:
    def __init__(self, scores_by_item):
        self.scores_by_item = scores_by_item

    def score(self, user_id, items):
        return np.asarray([self.scores_by_item[int(i)] for i in items], dtype=np.float32)


def legacy_scores(base, sim_func, lam, top_n, top_k, user_id, items):
    """Исходная (медленная) реализация MMR из первой версии проекта."""
    items = np.asarray(items, dtype=np.int64)
    relevance = np.asarray(base.score(user_id, items), dtype=np.float64)
    relevance = np.nan_to_num(relevance, nan=-np.inf, neginf=-np.inf, posinf=np.inf)
    order = np.lexsort((items, -relevance))[: min(top_n, len(items))]
    s_items, s_rel = items[order], relevance[order]
    finite = np.isfinite(s_rel)
    norm = np.zeros(len(s_rel))
    if finite.any():
        v = s_rel[finite]
        lo, hi = v.min(), v.max()
        norm[finite] = (v - lo) / (hi - lo) if hi > lo else 1.0
    selected, remaining = [], list(range(len(s_items)))
    target_k = min(top_k, len(s_items))
    while remaining and len(selected) < target_k:
        best_pos, best_val = None, -np.inf
        for pos in remaining:
            red = 0.0 if not selected else max(
                sim_func(int(s_items[pos]), int(s_items[c])) for c in selected
            )
            val = lam * norm[pos] - (1.0 - lam) * red
            if val > best_val:
                best_val, best_pos = val, pos
        selected.append(best_pos)
        remaining.remove(best_pos)
    out = np.full(len(items), -1e9, dtype=np.float32)
    pos_in_items = {int(m): i for i, m in enumerate(items)}
    for rank, p in enumerate(selected):
        out[pos_in_items[int(s_items[p])]] = float(target_k - rank)
    return out


def make_world(seed, n_items=120):
    rng = np.random.default_rng(seed)
    ids = np.sort(rng.choice(np.arange(1, 5000), n_items, replace=False))
    g = (rng.random((n_items, 8)) < 0.3).astype(np.float32)
    g[g.sum(1) == 0, 0] = 1.0
    norm = np.linalg.norm(g, axis=1)
    sim = (g @ g.T) / np.outer(norm, norm)
    sim = sim.astype(np.float32)
    m2i = {int(m): i for i, m in enumerate(ids)}
    # часть оценок намеренно совпадает (проверка tie-breaking)
    scores = {int(m): float(rng.integers(0, 15)) for m in ids}
    return ids, sim, m2i, scores


@pytest.mark.parametrize("seed", range(5))
@pytest.mark.parametrize("lam", [0.0, 0.3, 0.7, 0.9, 1.0])
def test_fast_path_matches_legacy(seed, lam):
    ids, sim, m2i, scores = make_world(seed)
    base = FakeBase(scores)
    sim_obj = MatrixSim(sim, m2i)
    expected = legacy_scores(base, sim_obj, lam, 60, 10, 1, ids)

    fast = MMRRecommender(base, sim_obj, lam, top_n=60, top_k=10).score(1, ids)
    plain = MMRRecommender(base, lambda a, b: sim_obj(a, b), lam, top_n=60, top_k=10).score(1, ids)

    assert np.array_equal(fast, expected)
    assert np.array_equal(plain, expected)


@pytest.mark.parametrize("seed", range(5))
def test_lambda_one_keeps_base_topk(seed):
    ids, sim, m2i, scores = make_world(seed)
    base = FakeBase(scores)
    mmr = MMRRecommender(base, MatrixSim(sim, m2i), 1.0, top_n=60, top_k=10)

    base_scores = base.score(1, ids).astype(np.float64)
    expected = list(ids[np.lexsort((ids, -base_scores))[:10]])
    mmr_scores = mmr.score(1, ids).astype(np.float64)
    got = list(ids[np.lexsort((ids, -mmr_scores))[:10]])
    assert got == expected


def test_lower_lambda_does_not_reduce_diversity_on_average():
    ild = {}
    for lam in (1.0, 0.3):
        vals = []
        for seed in range(20):
            ids, sim, m2i, scores = make_world(seed)
            mmr = MMRRecommender(FakeBase(scores), MatrixSim(sim, m2i), lam, top_n=60, top_k=10)
            rec = [r["movie_id"] for r in mmr.rerank(1, ids)]
            idx = [m2i[m] for m in rec]
            pairs = [sim[a, b] for i, a in enumerate(idx) for b in idx[i + 1:]]
            vals.append(1.0 - float(np.mean(pairs)))
        ild[lam] = float(np.mean(vals))
    assert ild[0.3] > ild[1.0]


def test_rerank_details_are_consistent():
    ids, sim, m2i, scores = make_world(0)
    mmr = MMRRecommender(FakeBase(scores), MatrixSim(sim, m2i), 0.5, top_n=60, top_k=10)
    rows = mmr.rerank(1, ids)
    assert len(rows) == 10
    assert len({r["movie_id"] for r in rows}) == 10
    assert rows[0]["max_similarity"] == 0.0
    for r in rows:
        assert 0.0 <= r["relevance"] <= 1.0


def test_empty_and_small_candidate_sets():
    ids, sim, m2i, scores = make_world(1)
    mmr = MMRRecommender(FakeBase(scores), MatrixSim(sim, m2i), 0.5, top_n=60, top_k=10)
    assert mmr.score(1, []).shape == (0,)
    assert len(mmr.rerank(1, ids[:3])) == 3


def test_items_outside_similarity_matrix_have_zero_similarity():
    ids, sim, m2i, scores = make_world(2)
    partial = {m: i for m, i in m2i.items() if i % 2 == 0}
    base = FakeBase(scores)
    s = MatrixSim(sim, partial)
    expected = legacy_scores(base, s, 0.6, 60, 10, 1, ids)
    got = MMRRecommender(base, s, 0.6, top_n=60, top_k=10).score(1, ids)
    assert np.array_equal(got, expected)


def test_invalid_lambda():
    with pytest.raises(ValueError):
        MMRRecommender(None, None, 1.5)
