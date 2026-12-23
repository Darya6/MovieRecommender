import importlib

import pytest

fastapi_testclient = pytest.importorskip("fastapi.testclient")


@pytest.fixture()
def client(engine, monkeypatch):
    import app.recommender as recommender

    monkeypatch.setattr(recommender, "load_engine", lambda: engine)
    import app.main as main

    importlib.reload(main)
    return fastapi_testclient.TestClient(main.app)


def test_root_and_config(client):
    assert client.get("/").status_code == 200
    cfg = client.get("/config").json()
    assert cfg["default_lambda"] == 0.7 and cfg["top_k"] == 10


def test_search(client):
    data = client.get("/movies/search", params={"q": "Movie 2"}).json()
    assert data["count"] > 0


def test_recommend_user_and_lambda_param(client):
    r = client.get("/recommend/1", params={"lambda": 0.3, "limit": 5})
    assert r.status_code == 200
    body = r.json()
    assert body["lambda"] == 0.3 and len(body["recommendations"]) == 5
    assert {"movie_id", "title", "genres", "rank"} <= set(body["recommendations"][0])


def test_recommend_user_not_found(client):
    assert client.get("/recommend/999").status_code == 404


def test_lambda_out_of_range_rejected(client):
    assert client.get("/recommend/1", params={"lambda": 1.5}).status_code == 422


def test_custom_endpoint(client):
    r = client.post("/recommend/custom", json={"liked_movie_ids": [20, 21, 22], "lambda": 0.4})
    assert r.status_code == 200
    assert r.json()["lambda"] == 0.4


def test_custom_endpoint_validation(client):
    assert client.post("/recommend/custom", json={"liked_movie_ids": []}).status_code == 422
    assert client.post("/recommend/custom", json={"liked_movie_ids": [99999]}).status_code == 422


def test_popular(client):
    data = client.get("/movies/popular", params={"limit": 5}).json()
    assert data["count"] == 5


def test_config_and_sample_users_and_metrics(client):
    cfg = client.get("/config").json()
    assert cfg["model"] and cfg["supports_explanations"] is False
    assert client.get("/users/sample", params={"count": 2}).json()["users"]
    body = client.get("/recommend/1").json()
    assert "metrics" in body and "n_genres" in body["metrics"]
    custom = client.post("/recommend/custom", json={"liked_movie_ids": [20, 21]}).json()
    assert "metrics" in custom


def test_popular_with_genre(client):
    data = client.get("/movies/popular", params={"genre": "Drama", "limit": 3}).json()
    assert data["genre"] == "Drama" and data["count"] == 3
