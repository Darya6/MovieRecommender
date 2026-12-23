import pytest

from tests.conftest import FakeBase  # noqa: F401


def ids(recs):
    return [r["movie_id"] for r in recs]


def test_user_recommendations_exclude_all_seen_including_low_rated(engine):
    seen = engine.base_model.user_seen[1]
    lam, recs, _ = engine.recommend_for_user(1, lam=0.7, limit=10)
    assert lam == 0.7
    assert len(recs) == 10
    assert not set(ids(recs)) & seen
    # фильм с низкой оценкой (4-й в каталоге) тоже не должен попадать в выдачу
    assert engine.base_model.movie_ids[3] not in ids(recs)


def test_unknown_user_raises(engine):
    with pytest.raises(ValueError):
        engine.recommend_for_user(999)


def test_user_without_history_gets_popularity_based_list(engine):
    _, recs, _ = engine.recommend_for_user(2, lam=1.0, limit=10)
    assert len(recs) == 10
    top_popular = [m["movie_id"] for m in engine.popular(10)]
    assert ids(recs) == top_popular


def test_default_lambda_is_used_when_not_given(engine):
    lam, _, _ = engine.recommend_for_user(1)
    assert lam == engine.default_lambda


def test_lambda_changes_the_list(engine):
    _, relevant, _ = engine.recommend_for_user(1, lam=1.0)
    _, diverse, _ = engine.recommend_for_user(1, lam=0.1)
    assert ids(relevant) != ids(diverse)


def test_lambda_one_equals_plain_model_ranking(engine):
    import numpy as np

    base = engine.base_model
    candidates = engine._candidates(base.user_seen[1])
    scores = base.score(1, candidates).astype(np.float64)
    expected = list(candidates[np.lexsort((candidates, -scores))[:10]])
    _, recs, _ = engine.recommend_for_user(1, lam=1.0)
    assert ids(recs) == [int(m) for m in expected]


def test_custom_liked_movies_excluded_and_ranked(engine):
    liked = [20, 21, 22]
    lam, recs, _ = engine.recommend_for_liked(liked, lam=0.5, limit=10)
    assert lam == 0.5
    assert len(recs) == 10
    assert not set(liked) & set(ids(recs))
    assert [r["rank"] for r in recs] == list(range(1, 11))


def test_custom_ignores_unknown_and_duplicate_ids(engine):
    _, a, _ = engine.recommend_for_liked([20, 20, 21, 99999], lam=0.7)
    _, b, _ = engine.recommend_for_liked([20, 21], lam=0.7)
    assert ids(a) == ids(b)


def test_custom_without_known_movies_raises(engine):
    with pytest.raises(ValueError):
        engine.recommend_for_liked([99999])


def test_limit_is_respected(engine):
    _, recs, _ = engine.recommend_for_user(1, limit=4)
    assert len(recs) == 4


def test_list_metrics_are_returned(engine):
    _, recs, metrics = engine.recommend_for_user(1, lam=0.7)
    assert set(metrics) == {"genre_diversity", "n_genres", "mean_relevance"}
    assert 0.0 <= metrics["genre_diversity"] <= 1.0
    assert metrics["n_genres"] >= 1 and 0.0 <= metrics["mean_relevance"] <= 1.0


def test_lower_lambda_gives_more_diverse_list(engine):
    _, _, relevant = engine.recommend_for_user(1, lam=1.0)
    _, _, diverse = engine.recommend_for_user(1, lam=0.1)
    assert diverse["genre_diversity"] >= relevant["genre_diversity"]
    assert diverse["mean_relevance"] <= relevant["mean_relevance"]


def test_sample_users_cover_different_history_lengths(engine):
    users = engine.sample_users(2)
    assert users and all({"user_id", "history_len"} <= set(u) for u in users)


def test_popular_genre_filter(engine):
    movies = engine.popular(limit=5, genre="Drama")
    assert len(movies) == 5 and all("Drama" in m["genres"] for m in movies)
    assert engine.popular(limit=5, genre="NoSuchGenre") == []


def test_no_explanations_for_models_without_explain(engine):
    assert not engine.supports_explanations
    _, recs, _ = engine.recommend_for_user(1)
    assert all(r["because"] == [] for r in recs)
