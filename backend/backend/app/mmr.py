import numpy as np


class MMRRecommender:
    """
    Maximal Marginal Relevance (MMR).

    1. Берёт shortlist из top_n фильмов по релевантности базовой модели.
    2. Min-max нормализует релевантность внутри shortlist в [0, 1].
    3. Жадно выбирает top_k фильмов по формуле
           MMR(i) = λ * rel(i) - (1 - λ) * max_{j in выбранные} sim(i, j).

    Если similarity_func имеет атрибуты `matrix` и `movie_to_idx`
    (например, MatrixSimilarity), используется быстрый векторный путь:
    матрица сходства shortlist строится один раз, а максимум сходства
    с выбранными обновляется инкрементально. Результат идентичен
    пошаговому вычислению через вызов similarity_func(a, b).
    """

    def __init__(
        self,
        base_model,
        similarity_func,
        lambda_param=0.7,
        top_n=200,
        top_k=10,
    ):
        if not 0.0 <= lambda_param <= 1.0:
            raise ValueError("lambda_param должен быть в [0, 1].")

        self.base_model = base_model
        self.similarity_func = similarity_func
        self.lambda_param = float(lambda_param)
        self.top_n = int(top_n)
        self.top_k = int(top_k)

    def fit(self, data=None):
        # Базовая модель уже обучена отдельно; повторное обучение не требуется.
        return self

    # ------------------------------------------------------------------
    # Внутренние шаги
    # ------------------------------------------------------------------

    def _shortlist(self, items, relevance):
        """Shortlist по исходной релевантности + нормализованная релевантность."""
        relevance = np.nan_to_num(
            relevance, nan=-np.inf, neginf=-np.inf, posinf=np.inf
        )

        shortlist_size = min(self.top_n, len(items))
        order = np.lexsort((items, -relevance))[:shortlist_size]

        shortlist_items = items[order]
        shortlist_rel = relevance[order]

        finite = np.isfinite(shortlist_rel)
        normalized = np.zeros(len(shortlist_rel), dtype=np.float64)

        if finite.any():
            values = shortlist_rel[finite]
            lo, hi = values.min(), values.max()
            if hi > lo:
                normalized[finite] = (values - lo) / (hi - lo)
            else:
                normalized[finite] = 1.0

        return order, shortlist_items, normalized

    def _similarity_block(self, shortlist_items):
        """Матрица S[i, j] = sim(shortlist[i], shortlist[j])."""
        n = len(shortlist_items)
        func = self.similarity_func
        block = np.zeros((n, n), dtype=np.float64)

        if hasattr(func, "matrix") and hasattr(func, "movie_to_idx"):
            idx = np.fromiter(
                (func.movie_to_idx.get(int(m), -1) for m in shortlist_items),
                dtype=np.int64,
                count=n,
            )
            valid = idx >= 0
            if valid.any():
                block[np.ix_(valid, valid)] = func.matrix[
                    np.ix_(idx[valid], idx[valid])
                ]
            return block

        for i in range(n):
            for j in range(n):
                block[i, j] = func(int(shortlist_items[i]), int(shortlist_items[j]))
        return block

    # ------------------------------------------------------------------
    # Публичный интерфейс
    # ------------------------------------------------------------------

    def rerank(self, user_id, candidate_items):
        """
        Возвращает список словарей в порядке итоговой выдачи:
        movie_id, relevance (нормализованная), max_similarity (к уже
        выбранным фильмам), mmr_value. Нужен для объяснений рекомендаций.
        """
        items = np.asarray(candidate_items, dtype=np.int64)
        if len(items) == 0:
            return []

        relevance = np.asarray(
            self.base_model.score(user_id, items), dtype=np.float64
        )
        if relevance.shape != items.shape:
            raise ValueError(
                "base_model.score должен вернуть одну оценку на каждый item."
            )

        order, shortlist_items, norm_rel = self._shortlist(items, relevance)
        n = len(shortlist_items)
        target_k = min(self.top_k, n)
        block = self._similarity_block(shortlist_items)

        lam = self.lambda_param
        available = np.ones(n, dtype=bool)
        max_sim = np.zeros(n, dtype=np.float64)
        result = []

        for _ in range(target_k):
            values = lam * norm_rel - (1.0 - lam) * max_sim
            values = np.where(available, values, -np.inf)
            pos = int(np.argmax(values))

            result.append(
                {
                    "movie_id": int(shortlist_items[pos]),
                    "relevance": float(norm_rel[pos]),
                    "max_similarity": float(max_sim[pos]),
                    "mmr_value": float(values[pos]),
                    "_shortlist_pos": int(pos),
                    "_candidate_pos": int(order[pos]),
                }
            )

            available[pos] = False
            max_sim = np.maximum(max_sim, block[:, pos])

        return result

    def score(self, user_id, candidate_items):
        """
        Вектор оценок для evaluator: выбранный Top-K получает уникальные
        ранговые значения (K, K-1, ..., 1), остальные кандидаты -1e9.
        """
        items = np.asarray(candidate_items, dtype=np.int64)
        if len(items) == 0:
            return np.asarray([], dtype=np.float32)

        selected = self.rerank(user_id, items)
        target_k = len(selected)

        output = np.full(len(items), -1e9, dtype=np.float32)
        for rank, row in enumerate(selected):
            output[row["_candidate_pos"]] = float(target_k - rank)
        return output
