
import numpy as np


class MMRRecommender:
    """
    Maximal Marginal Relevance (MMR).

    Сначала выбирает top_n фильмов по релевантности,
    затем жадно формирует разнообразный Top-K.
    """

    def __init__(
        self,
        base_model,
        similarity_func,
        lambda_param=0.7,
        top_n=200,
        top_k=10
    ):
        if not 0.0 <= lambda_param <= 1.0:
            raise ValueError(
                "lambda_param должен быть в [0, 1]."
            )

        self.base_model = base_model
        self.similarity_func = similarity_func
        self.lambda_param = float(lambda_param)
        self.top_n = int(top_n)
        self.top_k = int(top_k)

    def fit(self, data=None):
        """
        Базовая модель уже обучена отдельно.
        Повторное обучение не требуется.
        """
        return self

    def score(self, user_id, candidate_items):
        """
        Возвращает оценки кандидатов.

        Выбранные MMR-фильмы получают ранговые оценки,
        остальные кандидаты получают -1e9.
        """

        items = np.asarray(
            candidate_items,
            dtype=np.int64
        )

        if len(items) == 0:
            return np.asarray([], dtype=np.float32)

        # Получаем исходные оценки SASRec.
        relevance = np.asarray(
            self.base_model.score(user_id, items),
            dtype=np.float64
        )

        if relevance.shape != items.shape:
            raise ValueError(
                "base_model.score должен вернуть "
                "одну оценку на каждый item."
            )

        relevance = np.nan_to_num(
            relevance,
            nan=-np.inf,
            neginf=-np.inf,
            posinf=np.inf
        )

        # 1. Формируем shortlist по исходной релевантности.
        shortlist_size = min(
            self.top_n,
            len(items)
        )

        shortlist_order = np.lexsort(
            (items, -relevance)
        )[:shortlist_size]

        shortlist_items = items[shortlist_order]
        shortlist_rel = relevance[shortlist_order]

        # 2. Нормализуем релевантность в диапазон [0, 1].
        finite = np.isfinite(shortlist_rel)

        if not finite.any():
            normalized_rel = np.zeros(
                len(shortlist_rel),
                dtype=np.float64
            )
        else:
            finite_values = shortlist_rel[finite]

            lo = finite_values.min()
            hi = finite_values.max()

            normalized_rel = np.zeros(
                len(shortlist_rel),
                dtype=np.float64
            )

            if hi > lo:
                normalized_rel[finite] = (
                    (finite_values - lo) / (hi - lo)
                )
            else:
                normalized_rel[finite] = 1.0

        # 3. Жадный выбор фильмов по MMR.
        selected_positions = []

        remaining = list(
            range(len(shortlist_items))
        )

        target_k = min(
            self.top_k,
            len(shortlist_items)
        )

        while (
            remaining
            and len(selected_positions) < target_k
        ):
            best_pos = None
            best_value = -np.inf

            for pos in remaining:

                if not selected_positions:
                    redundancy = 0.0

                else:
                    redundancy = max(
                        self.similarity_func(
                            int(shortlist_items[pos]),
                            int(shortlist_items[chosen])
                        )
                        for chosen in selected_positions
                    )

                mmr_value = (
                    self.lambda_param
                    * normalized_rel[pos]
                    -
                    (1.0 - self.lambda_param)
                    * redundancy
                )

                if mmr_value > best_value:
                    best_value = mmr_value
                    best_pos = pos

            selected_positions.append(best_pos)
            remaining.remove(best_pos)

        # 4. Формируем итоговый вектор оценок.
        output = np.full(
            len(items),
            -1e9,
            dtype=np.float32
        )

        item_to_original_pos = {
            int(item): idx
            for idx, item in enumerate(items)
        }

        for rank, shortlist_pos in enumerate(
            selected_positions
        ):
            movie_id = int(
                shortlist_items[shortlist_pos]
            )

            output[item_to_original_pos[movie_id]] = float(
                target_k - rank
            )

        return output
