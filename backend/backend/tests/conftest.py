import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.recommender import RecommendationEngine  # noqa: E402


class FakeCatalog:
    def __init__(self, ids):
        self.data = {
            int(m): {"title": f"Movie {m}", "genres": "Drama"} for m in ids
        }

    def __contains__(self, movie_id):
        return int(movie_id) in self.data

    def get_movie(self, movie_id):
        return self.data.get(int(movie_id))

    def search_movies(self, query, limit=10):
        q = query.strip().lower()
        hits = [
            {"movie_id": m, **info}
            for m, info in self.data.items()
            if q and q in info["title"].lower()
        ]
        return hits[:limit]


class FakeSim:
    def __init__(self, matrix, movie_to_idx):
        self.matrix = matrix
        self.movie_to_idx = movie_to_idx

    def __call__(self, a, b):
        return float(self.matrix[self.movie_to_idx[int(a)], self.movie_to_idx[int(b)]])


class FakeBase:
    """Поддельная SASRec: оценка = скалярное произведение фиксированных векторов."""

    def __init__(self, movie_ids, seed=0):
        rng = np.random.default_rng(seed)
        self.movie_ids = [int(m) for m in movie_ids]
        self.item2idx = {m: i + 1 for i, m in enumerate(self.movie_ids)}
        self.idx2item = {i: m for m, i in self.item2idx.items()}
        self.vectors = rng.normal(size=(len(self.movie_ids) + 1, 8))
        self.popularity = {m: int(rng.integers(1, 100)) for m in self.movie_ids}
        # u=1: положительные 3 фильма + ещё один фильм, оценённый низко
        pos = self.movie_ids[:3]
        self.user_sequences = {1: [self.item2idx[m] for m in pos], 2: []}
        self.user_seen = {1: set(pos) | {self.movie_ids[3]}, 2: set()}
        self.seen_is_complete = True

    def score_sequence(self, sequence, items):
        items = np.asarray(items, dtype=np.int64)
        if len(sequence) == 0:
            return np.asarray([self.popularity.get(int(m), 0) for m in items], dtype=np.float32)
        user_vec = self.vectors[list(sequence)].mean(axis=0)
        idx = [self.item2idx[int(m)] for m in items]
        return (self.vectors[idx] @ user_vec).astype(np.float32)

    def score(self, user_id, items):
        return self.score_sequence(self.user_sequences.get(int(user_id), []), items)


@pytest.fixture()
def engine():
    ids = list(range(10, 90))
    base = FakeBase(ids)
    rng = np.random.default_rng(1)
    g = (rng.random((len(ids), 6)) < 0.4).astype(np.float32)
    g[g.sum(1) == 0, 0] = 1.0
    n = np.linalg.norm(g, axis=1)
    sim = ((g @ g.T) / np.outer(n, n)).astype(np.float32)
    return RecommendationEngine(
        base_model=base,
        similarity_func=FakeSim(sim, {m: i for i, m in enumerate(ids)}),
        catalog=FakeCatalog(ids),
        default_lambda=0.7,
        top_n=60,
        top_k=10,
    )
