"""
Рекомендательное ядро LambdaRec: SASRec (этап 1) + MMR (этап 2).

Модуль не импортирует torch на верхнем уровне, поэтому RecommendationEngine
можно тестировать с «поддельной» базовой моделью без GPU и без обученных весов.
"""
import json
import os
import warnings
from pathlib import Path

import numpy as np

from app.catalog import MovieCatalog
from app.mmr import MMRRecommender
from app.similarity import MovieSimilarity

ARTIFACTS_DIR = (
    Path(__file__).resolve().parent.parent
    / "artifacts"
    / "sasrec_backend"
)

FALLBACK_LAMBDA = 0.7


class SASRecBaseRecommender:
    """Загрузка обученной SASRec и вычисление оценок фильмов."""

    def __init__(self, checkpoint_path, device=None):
        import torch

        self._torch = torch
        self.device = torch.device(
            device or ("cuda" if torch.cuda.is_available() else "cpu")
        )

        checkpoint = torch.load(
            checkpoint_path, map_location=self.device, weights_only=False
        )

        self.config = checkpoint["config"]

        self.item2idx = {
            int(movie_id): int(idx)
            for movie_id, idx in checkpoint["item2idx"].items()
        }
        self.idx2item = {idx: movie_id for movie_id, idx in self.item2idx.items()}

        self.user_sequences = {
            int(user_id): [int(x) for x in sequence]
            for user_id, sequence in checkpoint["user_sequences"].items()
        }

        self.popularity = {
            int(movie_id): int(count)
            for movie_id, count in checkpoint["popularity"].items()
        }

        # Все просмотренные/оценённые фильмы пользователя в train
        # (в том числе с низкой оценкой). Именно их исключает evaluator.
        if "user_seen" in checkpoint:
            self.user_seen = {
                int(user_id): {int(m) for m in movie_ids}
                for user_id, movie_ids in checkpoint["user_seen"].items()
            }
            self.seen_is_complete = True
        else:
            warnings.warn(
                "В checkpoint нет 'user_seen': исключаются только фильмы "
                "с высокой оценкой. Заново выполните экспорт из ноутбука.",
                RuntimeWarning,
            )
            self.user_seen = {
                user_id: {self.idx2item[i] for i in sequence if i in self.idx2item}
                for user_id, sequence in self.user_sequences.items()
            }
            self.seen_is_complete = False

        self.threshold = checkpoint["threshold"]
        self.seed = checkpoint["seed"]

        self.architecture = checkpoint.get("architecture", "legacy")

        if self.architecture == "sasrec_original_v2":
            from app.model import SASRecOriginalModel

            model = SASRecOriginalModel(
                num_items=checkpoint["num_items"],
                max_len=self.config["max_len"],
                hidden_dim=self.config["hidden_dim"],
                num_layers=self.config["num_layers"],
                dropout=self.config["dropout"],
                num_heads=self.config.get("num_heads", 1),
            )
        elif self.architecture == "legacy":
            # Checkpoint прежнего формата (до приближения SASRec к оригиналу).
            from app.model_legacy import SASRecLegacyModel

            model = SASRecLegacyModel(
                num_items=checkpoint["num_items"],
                max_len=self.config["max_len"],
                hidden_dim=self.config["hidden_dim"],
                num_layers=self.config["num_layers"],
                dropout=self.config["dropout"],
            )
        else:
            raise ValueError(f"Неизвестная архитектура checkpoint: {self.architecture}")

        self.model = model.to(self.device)

        self.model.load_state_dict(checkpoint["model_state_dict"])
        self.model.eval()

    def score_sequence(self, sequence, candidate_items):
        """Оценки кандидатов по последовательности индексов фильмов."""
        torch = self._torch
        candidate_items = np.asarray(candidate_items, dtype=np.int64)

        if len(candidate_items) == 0:
            return np.asarray([], dtype=np.float32)

        # Нет истории: оценка по популярности.
        if len(sequence) == 0:
            return np.asarray(
                [self.popularity.get(int(m), 0) for m in candidate_items],
                dtype=np.float32,
            )

        max_len = self.config["max_len"]
        sequence = np.asarray(sequence, dtype=np.int64)[-max_len:]

        x = np.zeros((1, max_len), dtype=np.int64)
        x[0, -len(sequence):] = sequence
        x = torch.tensor(x, dtype=torch.long, device=self.device)

        candidate_indices = np.asarray(
            [self.item2idx.get(int(m), -1) for m in candidate_items],
            dtype=np.int64,
        )
        scores = np.full(len(candidate_items), -1e9, dtype=np.float32)
        valid = candidate_indices > 0

        with torch.inference_mode():
            hidden = self.model(x)
            user_vector = hidden[0, -1]

            if valid.any():
                indices = torch.tensor(
                    candidate_indices[valid], dtype=torch.long, device=self.device
                )
                values = self.model.item_embedding(indices) @ user_vector
                scores[valid] = values.cpu().numpy()

        return scores

    def score(self, user_id, candidate_items):
        sequence = self.user_sequences.get(int(user_id), [])
        return self.score_sequence(sequence, candidate_items)


class EASEBaseRecommender:
    """
    EASE (Steck, 2019): оценка кандидата j = сумма B[i, j] по фильмам i из истории.
    Работает без torch. Умеет объяснять рекомендации: вклад каждого фильма из истории
    в оценку кандидата — это слагаемое B[i, j] (объяснение точное, а не приближённое).
    """

    architecture = "ease"

    def __init__(self, artifacts_dir):
        artifacts_dir = Path(artifacts_dir)

        with open(artifacts_dir / "ease_meta.json", "r", encoding="utf-8") as f:
            meta = json.load(f)

        self.B = np.load(artifacts_dir / "ease_B.npy")
        self.config = meta.get("config", {})
        self.threshold = meta.get("threshold", 4.0)

        self.item2idx = {int(k): int(v) for k, v in meta["item2idx"].items()}
        self.idx2item = {idx: movie_id for movie_id, idx in self.item2idx.items()}

        if self.B.shape != (len(self.item2idx), len(self.item2idx)):
            raise ValueError("Размер матрицы B не соответствует словарю фильмов.")

        self.user_sequences = {
            int(u): [int(i) for i in seq] for u, seq in meta["user_histories"].items()
        }
        self.user_seen = {
            int(u): {int(m) for m in movie_ids} for u, movie_ids in meta["user_seen"].items()
        }
        self.popularity = {int(m): int(c) for m, c in meta["popularity"].items()}
        self.seen_is_complete = True

    def _candidate_indices(self, candidate_items):
        return np.fromiter(
            (self.item2idx.get(int(m), -1) for m in candidate_items),
            dtype=np.int64,
            count=len(candidate_items),
        )

    def score_sequence(self, sequence, candidate_items):
        candidate_items = np.asarray(candidate_items, dtype=np.int64)

        if len(candidate_items) == 0:
            return np.asarray([], dtype=np.float32)

        if len(sequence) == 0:
            return np.asarray(
                [self.popularity.get(int(m), 0) for m in candidate_items],
                dtype=np.float32,
            )

        history = np.unique(np.asarray(sequence, dtype=np.int64))
        full = self.B[history].sum(axis=0)

        candidate_indices = self._candidate_indices(candidate_items)
        scores = np.full(len(candidate_items), -1e9, dtype=np.float32)
        valid = candidate_indices >= 0
        scores[valid] = full[candidate_indices[valid]]
        return scores

    def score(self, user_id, candidate_items):
        return self.score_sequence(self.user_sequences.get(int(user_id), []), candidate_items)

    def explain(self, sequence, movie_ids, top=2):
        """Для каждого фильма — id фильмов из истории с наибольшим положительным вкладом."""
        movie_ids = [int(m) for m in movie_ids]
        if len(sequence) == 0 or len(movie_ids) == 0:
            return [[] for _ in movie_ids]

        history = np.unique(np.asarray(sequence, dtype=np.int64))
        candidate_indices = self._candidate_indices(movie_ids)

        explanations = []
        for column, valid in enumerate(candidate_indices >= 0):
            if not valid:
                explanations.append([])
                continue
            contributions = self.B[history, candidate_indices[column]]
            order = np.argsort(-contributions)[:top]
            explanations.append(
                [
                    self.idx2item[int(history[i])]
                    for i in order
                    if contributions[i] > 0
                ]
            )
        return explanations


class FixedSequenceModel:
    """Адаптер: базовая модель с заранее заданной последовательностью."""

    def __init__(self, base_model, sequence):
        self.base_model = base_model
        self.sequence = list(sequence)

    def score(self, user_id, candidate_items):
        return self.base_model.score_sequence(self.sequence, candidate_items)


class RecommendationEngine:
    """Двухстадийная система: генерация оценок моделью + MMR-переранжирование."""

    def __init__(
        self,
        base_model,
        similarity_func,
        catalog,
        default_lambda=FALLBACK_LAMBDA,
        top_n=200,
        top_k=10,
        model_name=None,
    ):
        self.base_model = base_model
        self.similarity_func = similarity_func
        self.catalog = catalog
        self.default_lambda = float(default_lambda)
        self.top_n = int(top_n)
        self.top_k = int(top_k)
        self.model_name = model_name or getattr(base_model, "architecture", "model")

    @property
    def supports_explanations(self):
        return hasattr(self.base_model, "explain")

    # ------------------------------------------------------------------

    def _candidates(self, seen_movie_ids):
        seen = {int(m) for m in seen_movie_ids}
        return np.asarray(
            sorted(
                movie_id
                for movie_id in self.base_model.item2idx
                if movie_id not in seen and movie_id in self.catalog
            ),
            dtype=np.int64,
        )

    def _mmr(self, base, lam):
        lam = self.default_lambda if lam is None else float(lam)
        return lam, MMRRecommender(
            base_model=base,
            similarity_func=self.similarity_func,
            lambda_param=lam,
            top_n=self.top_n,
            top_k=self.top_k,
        )

    def _list_metrics(self, rows):
        """Показатели подборки: разнообразие по жанрам (ILD), число жанров, релевантность."""
        movie_ids = [row["movie_id"] for row in rows]
        if not movie_ids:
            return {"genre_diversity": 0.0, "n_genres": 0, "mean_relevance": 0.0}

        pair_similarities = [
            self.similarity_func(movie_ids[i], movie_ids[j])
            for i in range(len(movie_ids))
            for j in range(i + 1, len(movie_ids))
        ]
        diversity = 1.0 - float(np.mean(pair_similarities)) if pair_similarities else 0.0

        genres = set()
        for movie_id in movie_ids:
            info = self.catalog.get_movie(movie_id)
            if info and info["genres"]:
                genres.update(str(info["genres"]).split("|"))

        return {
            "genre_diversity": round(diversity, 4),
            "n_genres": len(genres),
            "mean_relevance": round(float(np.mean([r["relevance"] for r in rows])), 4),
        }

    def _format(self, rows, limit, sequence=None):
        rows = [row for row in rows if self.catalog.get_movie(row["movie_id"]) is not None][:limit]

        because = [[] for _ in rows]
        if self.supports_explanations and sequence is not None and len(sequence) > 0:
            because = self.base_model.explain(sequence, [r["movie_id"] for r in rows])

        recommendations = []
        for rank, (row, reasons) in enumerate(zip(rows, because), start=1):
            info = self.catalog.get_movie(row["movie_id"])
            recommendations.append(
                {
                    "movie_id": row["movie_id"],
                    "title": info["title"],
                    "genres": info["genres"],
                    "rank": rank,
                    "relevance": round(row["relevance"], 4),
                    "max_similarity": round(row["max_similarity"], 4),
                    "because": [
                        {
                            "movie_id": movie_id,
                            "title": (self.catalog.get_movie(movie_id) or {}).get("title", str(movie_id)),
                        }
                        for movie_id in reasons
                    ],
                }
            )

        return recommendations, self._list_metrics(rows)

    # ------------------------------------------------------------------

    def recommend_for_user(self, user_id, lam=None, limit=10):
        user_id = int(user_id)

        if (
            user_id not in self.base_model.user_seen
            and user_id not in self.base_model.user_sequences
        ):
            raise ValueError(f"Пользователь {user_id} не найден")

        seen = self.base_model.user_seen.get(user_id, set())
        candidates = self._candidates(seen)

        lam, mmr = self._mmr(self.base_model, lam)
        rows = mmr.rerank(user_id, candidates)
        sequence = self.base_model.user_sequences.get(user_id, [])
        recommendations, metrics = self._format(rows, limit, sequence)
        return lam, recommendations, metrics

    def recommend_for_liked(self, liked_movie_ids, lam=None, limit=10):
        """Новый пользователь: рекомендации по выбранным им фильмам."""
        item2idx = self.base_model.item2idx

        liked, sequence = [], []
        for movie_id in liked_movie_ids:
            movie_id = int(movie_id)
            if movie_id in item2idx and movie_id not in liked:
                liked.append(movie_id)
                sequence.append(item2idx[movie_id])

        if not liked:
            raise ValueError("Не выбрано ни одного известного фильма")

        candidates = self._candidates(liked)
        base = FixedSequenceModel(self.base_model, sequence)

        lam, mmr = self._mmr(base, lam)
        rows = mmr.rerank(None, candidates)
        recommendations, metrics = self._format(rows, limit, sequence)
        return lam, recommendations, metrics

    def popular(self, limit=20, genre=None):
        ranked = sorted(
            self.base_model.popularity.items(), key=lambda kv: (-kv[1], kv[0])
        )
        result = []
        for movie_id, _ in ranked:
            info = self.catalog.get_movie(movie_id)
            if info is None:
                continue
            if genre and genre not in str(info["genres"]).split("|"):
                continue
            result.append(
                {"movie_id": movie_id, "title": info["title"], "genres": info["genres"]}
            )
            if len(result) >= limit:
                break
        return result

    def sample_users(self, count=6):
        """Примеры пользователей разной длины истории (для демонстрации)."""
        lengths = sorted(
            (len(seq), user_id)
            for user_id, seq in self.base_model.user_sequences.items()
            if len(seq) > 0
        )
        if not lengths:
            return []
        count = min(count, len(lengths))
        positions = np.linspace(0.05, 0.95, count) * (len(lengths) - 1)
        picked = []
        for pos in positions:
            length, user_id = lengths[int(round(pos))]
            picked.append({"user_id": int(user_id), "history_len": int(length)})
        return picked


def _selected_model(requested=None):
    requested = (requested or os.environ.get("LAMBDAREC_MODEL", "auto")).strip().lower()
    ease_ready = (ARTIFACTS_DIR / "ease_B.npy").exists() and (
        ARTIFACTS_DIR / "ease_meta.json"
    ).exists()
    sasrec_ready = (ARTIFACTS_DIR / "sasrec_checkpoint.pt").exists()

    if requested == "auto":
        if ease_ready:
            return "ease"
        if sasrec_ready:
            return "sasrec"
        raise FileNotFoundError(f"В {ARTIFACTS_DIR} нет артефактов модели (ease_* или sasrec_checkpoint.pt)")
    if requested == "ease" and not ease_ready:
        raise FileNotFoundError("Не найдены ease_B.npy / ease_meta.json")
    if requested == "sasrec" and not sasrec_ready:
        raise FileNotFoundError("Не найден sasrec_checkpoint.pt")
    if requested not in ("ease", "sasrec"):
        raise ValueError("LAMBDAREC_MODEL должна быть auto, ease или sasrec")
    return requested


def load_engine(model=None):
    """Загружает модель (EASE или SASRec), матрицу сходства и каталог; собирает движок."""
    chosen = _selected_model(model)

    config_path = ARTIFACTS_DIR / "mmr_config.json"
    config = {}
    if config_path.exists():
        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)

    if chosen == "ease":
        base_model, name = EASEBaseRecommender(ARTIFACTS_DIR), "EASE"
    else:
        base_model, name = SASRecBaseRecommender(ARTIFACTS_DIR / "sasrec_checkpoint.pt"), "SASRec"

    return RecommendationEngine(
        base_model=base_model,
        similarity_func=MovieSimilarity(ARTIFACTS_DIR),
        catalog=MovieCatalog(ARTIFACTS_DIR),
        default_lambda=config.get("lambda_param", FALLBACK_LAMBDA),
        top_n=config.get("top_n", 200),
        top_k=config.get("top_k", 10),
        model_name=name,
    )
