
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from app.catalog import MovieCatalog

from app.recommender import (
    load_recommender,
    MovieRecommendationService,
)
from app.mmr import MMRRecommender


app = FastAPI(
    title="Movie Recommendation API",
    description="Персонализированная рекомендательная система фильмов",
    version="1.0.0",
)

# Разрешаем React обращаться к FastAPI
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

base_recommender = load_recommender()
movie_catalog = MovieCatalog()

@app.get("/")
def root():
    return {"message": "Movie Recommendation API is running"}


@app.get("/movies/search")
def search_movies(
    q: str = Query(default="", max_length=100),
    limit: int = Query(default=10, ge=1, le=50),
):
    print(f"Поиск фильма: {q}")

    results = movie_catalog.search_movies(
        query=q,
        limit=limit,
    )

    print(f"Найдено фильмов: {len(results)}")

    return {
        "query": q,
        "count": len(results),
        "movies": results,
    }

@app.get("/recommend/{user_id}")
def get_recommendations(
    user_id: int,
    limit: int = Query(default=10, ge=1, le=10),
    lambda_: float = Query(
        default=0.7,
        ge=0,
        le=1,
        alias="lambda",
    ),
):
    try:
        # Создаём MMR с параметром из запроса
        current_recommender = MMRRecommender(
            base_model=base_recommender.base_model,
            similarity_func=base_recommender.similarity_func,
            lambda_param=lambda_,
            top_n=base_recommender.top_n,
            top_k=base_recommender.top_k,
        )

        service = MovieRecommendationService(
            current_recommender
        )

        recommendations = service.recommend(
            user_id=user_id,
            limit=limit,
        )

        return {
            "user_id": user_id,
            "lambda": lambda_,
            "recommendations": recommendations,
        }

    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        )
