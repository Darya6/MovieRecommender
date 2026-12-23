"""Тесты EASE-модели бэкенда: формат артефактов, оценки, объяснения, выбор модели."""
import json

import numpy as np
import pytest

import app.recommender as recommender
from app.recommender import EASEBaseRecommender, load_engine

N = 40
MOVIE_IDS = list(range(100, 100 + N))
GENRES = ["Drama", "Comedy", "Action", "Horror", "Romance", "Sci-Fi"]


def write_artifacts(directory, seed=0):
    rng = np.random.default_rng(seed)
    # movies.csv
    rows = ["movie_id,title,genres"]
    genre_sets = []
    for m in MOVIE_IDS:
        chosen = sorted(rng.choice(GENRES, size=rng.integers(1, 3), replace=False))
        genre_sets.append(chosen)
        rows.append(f'{m},"Movie {m}",{"|".join(chosen)}')
    (directory / "movies.csv").write_text("\n".join(rows), encoding="utf-8")

    # жанровое сходство
    g = np.zeros((N, len(GENRES)), dtype=np.float32)
    for i, chosen in enumerate(genre_sets):
        for name in chosen:
            g[i, GENRES.index(name)] = 1
    norm = np.linalg.norm(g, axis=1)
    sim = ((g @ g.T) / np.outer(norm, norm)).astype(np.float32)
    np.save(directory / "similarity_matrix.npy", sim)
    (directory / "movie_to_idx.json").write_text(
        json.dumps({str(m): i for i, m in enumerate(MOVIE_IDS)}), encoding="utf-8"
    )

    # EASE
    B = rng.normal(scale=0.1, size=(N, N)).astype(np.float32)
    np.fill_diagonal(B, 0.0)
    np.save(directory / "ease_B.npy", B)
    histories = {1: [0, 1, 2, 3, 4], 2: [10, 11], 3: []}
    meta = {
        "architecture": "ease", "config": {"reg": 1000}, "threshold": 4.0,
        "item2idx": {str(m): i for i, m in enumerate(MOVIE_IDS)},
        "user_histories": {str(u): h for u, h in histories.items()},
        "user_seen": {"1": [100, 101, 102, 103, 104, 130], "2": [110, 111], "3": []},
        "popularity": {str(m): int(rng.integers(1, 50)) for m in MOVIE_IDS},
    }
    (directory / "ease_meta.json").write_text(json.dumps(meta), encoding="utf-8")
    (directory / "mmr_config.json").write_text(
        json.dumps({"lambda_param": 0.6, "top_n": 30, "top_k": 10}), encoding="utf-8"
    )
    return B


@pytest.fixture()
def ease_dir(tmp_path, monkeypatch):
    B = write_artifacts(tmp_path)
    monkeypatch.setattr(recommender, "ARTIFACTS_DIR", tmp_path)
    return tmp_path, B


def test_scores_equal_sum_of_history_rows(ease_dir):
    path, B = ease_dir
    model = EASEBaseRecommender(path)
    candidates = np.array([115, 120, 125])
    got = model.score(1, candidates)
    expected = B[[0, 1, 2, 3, 4]].sum(axis=0)[[15, 20, 25]]
    assert np.allclose(got, expected, atol=1e-6)
    assert np.allclose(model.score_sequence([0, 1, 2, 3, 4], candidates), expected, atol=1e-6)


def test_empty_history_falls_back_to_popularity(ease_dir):
    path, _ = ease_dir
    model = EASEBaseRecommender(path)
    scores = model.score(3, np.array([100, 101, 102]))
    assert np.array_equal(scores, np.array([model.popularity[m] for m in (100, 101, 102)], dtype=np.float32))


def test_explanations_are_exact_top_contributors(ease_dir):
    path, B = ease_dir
    model = EASEBaseRecommender(path)
    seq = [0, 1, 2, 3, 4]
    movie_ids = [120, 125, 130]
    explained = model.explain(seq, movie_ids, top=2)
    assert len(explained) == 3
    for movie_id, reasons in zip(movie_ids, explained):
        col = B[seq, movie_id - 100]
        expected = [100 + seq[i] for i in np.argsort(-col)[:2] if col[i] > 0]
        assert reasons == expected
        assert all(r in [100 + i for i in seq] for r in reasons)


def test_engine_with_ease_returns_because_and_excludes_seen(ease_dir):
    path, _ = ease_dir
    engine = load_engine()
    assert engine.model_name == "EASE" and engine.supports_explanations
    assert engine.default_lambda == 0.6

    lam, recs, metrics = engine.recommend_for_user(1)
    assert lam == 0.6 and len(recs) == 10
    seen = {100, 101, 102, 103, 104, 130}
    assert not seen & {r["movie_id"] for r in recs}
    assert all(1 <= len(r["because"]) <= 2 for r in recs if r["because"]) 
    assert any(r["because"] for r in recs)
    for r in recs:
        for reason in r["because"]:
            assert reason["movie_id"] in {100, 101, 102, 103, 104} and reason["title"].startswith("Movie")

    _, custom, _ = engine.recommend_for_liked([110, 111, 112], lam=0.9)
    assert not {110, 111, 112} & {r["movie_id"] for r in custom}
    assert any(r["because"] for r in custom)
    assert all(b["movie_id"] in {110, 111, 112} for r in custom for b in r["because"])


def test_lambda_changes_ease_list(ease_dir):
    engine = load_engine()
    _, a, _ = engine.recommend_for_user(1, lam=1.0)
    _, b, _ = engine.recommend_for_user(1, lam=0.1)
    assert [r["movie_id"] for r in a] != [r["movie_id"] for r in b]


def test_model_selection_by_env(ease_dir, monkeypatch):
    monkeypatch.setenv("LAMBDAREC_MODEL", "sasrec")
    with pytest.raises(FileNotFoundError):
        load_engine()
    monkeypatch.setenv("LAMBDAREC_MODEL", "ease")
    assert load_engine().model_name == "EASE"
    monkeypatch.setenv("LAMBDAREC_MODEL", "bogus")
    with pytest.raises(ValueError):
        load_engine()


def test_mismatched_matrix_is_rejected(ease_dir):
    path, _ = ease_dir
    np.save(path / "ease_B.npy", np.zeros((5, 5), dtype=np.float32))
    with pytest.raises(ValueError):
        EASEBaseRecommender(path)
