
from app.recommender import (
    load_recommender,
    MovieRecommendationService,
)

recommender = load_recommender()
service = MovieRecommendationService(recommender)

recommendations = service.recommend(user_id=24, limit=10)

print("\nРекомендации для пользователя 24:\n")

for movie in recommendations:
    print(
        f'{movie["rank"]}. {movie["title"]} '
        f'— {movie["genres"]}'
    )
