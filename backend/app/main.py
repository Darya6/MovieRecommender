from typing import List, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field

from app.recommender import load_engine

app = FastAPI(
    title="LambdaRec API",
    description="Двухстадийная рекомендательная система: SASRec + MMR",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Всё тяжёлое загружается один раз при старте.
engine = load_engine()


class CustomRecommendationRequest(BaseModel):
    """Рекомендации для нового пользователя по выбранным им фильмам."""

    model_config = ConfigDict(populate_by_name=True)

    liked_movie_ids: List[int] = Field(min_length=1, max_length=50)
    lambda_: Optional[float] = Field(default=None, ge=0, le=1, alias="lambda")
    limit: int = Field(default=10, ge=1, le=10)


@app.get("/")
def root():
    return {"message": "LambdaRec API is running"}


@app.get("/config")
def get_config():
    return {
        "model": engine.model_name,
        "default_lambda": engine.default_lambda,
        "top_n": engine.top_n,
        "top_k": engine.top_k,
        "supports_explanations": engine.supports_explanations,
        "history_is_complete": getattr(engine.base_model, "seen_is_complete", True),
    }


@app.get("/users/sample")
def sample_users(count: int = Query(default=6, ge=1, le=20)):
    return {"users": engine.sample_users(count)}


@app.get("/movies/search")
def search_movies(
    q: str = Query(default="", max_length=100),
    limit: int = Query(default=10, ge=1, le=50),
):
    results = engine.catalog.search_movies(query=q, limit=limit)
    return {"query": q, "count": len(results), "movies": results}


@app.get("/movies/popular")
def popular_movies(
    limit: int = Query(default=20, ge=1, le=50),
    genre: Optional[str] = Query(default=None, max_length=30),
):
    movies = engine.popular(limit=limit, genre=genre)
    return {"count": len(movies), "genre": genre, "movies": movies}


@app.get("/recommend/{user_id}")
def get_recommendations(
    user_id: int,
    limit: int = Query(default=10, ge=1, le=10),
    lambda_: Optional[float] = Query(default=None, ge=0, le=1, alias="lambda"),
):
    try:
        lam, recommendations, metrics = engine.recommend_for_user(
            user_id=user_id, lam=lambda_, limit=limit
        )
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))

    return {
        "user_id": user_id,
        "lambda": lam,
        "metrics": metrics,
        "recommendations": recommendations,
    }


@app.post("/recommend/custom")
def get_custom_recommendations(request: CustomRecommendationRequest):
    try:
        lam, recommendations, metrics = engine.recommend_for_liked(
            liked_movie_ids=request.liked_movie_ids,
            lam=request.lambda_,
            limit=request.limit,
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))

    return {"lambda": lam, "metrics": metrics, "recommendations": recommendations}
