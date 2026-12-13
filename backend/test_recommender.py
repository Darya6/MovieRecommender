
from app.recommender import load_recommender

recommender = load_recommender()

print("Рекомендательная система загружена!")
print("Устройство:", recommender.base_model.device)
print("Количество пользователей:", len(
    recommender.base_model.user_sequences
))
print("Количество фильмов:", len(
    recommender.base_model.item2idx
))
print("MMR lambda:", recommender.lambda_param)
print("MMR top_n:", recommender.top_n)
print("MMR top_k:", recommender.top_k)
