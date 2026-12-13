
import numpy as np

from app.recommender import load_recommender


# Загружаем рекомендательную систему.
recommender = load_recommender()
base_model = recommender.base_model

# Берём пользователя с непустой историей.
user_id = next(
    user_id
    for user_id, sequence in sorted(
        base_model.user_sequences.items()
    )
    if len(sequence) > 0
)

# Переводим просмотренные внутренние индексы
# в множество для исключения из кандидатов.
seen_indices = set(
    base_model.user_sequences[user_id]
)

# Формируем полный каталог кандидатов,
# исключая фильмы из истории пользователя.
candidate_items = np.asarray(
    [
        movie_id
        for movie_id, item_idx in base_model.item2idx.items()
        if item_idx not in seen_indices
    ],
    dtype=np.int64
)

# Получаем оценки SASRec + MMR.
scores = recommender.score(
    user_id,
    candidate_items
)

# Сортируем по убыванию оценок.
order = np.argsort(-scores)

# Выводим десять лучших рекомендаций.
print("\nПользователь:", user_id)
print("\nТОП-10 рекомендаций:")

count = 0

for idx in order:
    if scores[idx] <= -1e8:
        continue

    print(
        f"{count + 1}. MovieID={candidate_items[idx]}, "
        f"MMR score={scores[idx]:.1f}"
    )

    count += 1

    if count == 10:
        break

print("\nКоличество рекомендаций:", count)
