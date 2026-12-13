
import torch
import numpy as np
from pathlib import Path

from app.model import SASRecOriginalModel
from app.mmr import MMRRecommender
from app.similarity import MovieSimilarity

from app.catalog import MovieCatalog

ARTIFACTS_DIR = (
    Path(__file__).resolve().parent.parent
    / "artifacts"
    / "sasrec_backend"
)


class SASRecBaseRecommender:
    """Загрузка обученной SASRec и вычисление оценок фильмов."""

    def __init__(self, checkpoint_path, device=None):
        self.device = torch.device(
            device or ("cuda" if torch.cuda.is_available() else "cpu")
        )

        checkpoint = torch.load(
            checkpoint_path,
            map_location=self.device,
            weights_only=False
        )

        self.config = checkpoint["config"]

        self.item2idx = {
            int(movie_id): int(idx)
            for movie_id, idx in checkpoint["item2idx"].items()
        }

        self.user_sequences = {
            int(user_id): sequence
            for user_id, sequence in checkpoint["user_sequences"].items()
        }

        self.popularity = {
            int(movie_id): int(count)
            for movie_id, count in checkpoint["popularity"].items()
        }

        self.threshold = checkpoint["threshold"]
        self.seed = checkpoint["seed"]

        self.model = SASRecOriginalModel(
            num_items=checkpoint["num_items"],
            max_len=self.config["max_len"],
            hidden_dim=self.config["hidden_dim"],
            num_layers=self.config["num_layers"],
            dropout=self.config["dropout"]
        ).to(self.device)

        self.model.load_state_dict(
            checkpoint["model_state_dict"]
        )

        self.model.eval()

    @torch.inference_mode()
    def score(self, user_id, candidate_items):
        candidate_items = np.asarray(
            candidate_items,
            dtype=np.int64
        )

        if len(candidate_items) == 0:
            return np.asarray([], dtype=np.float32)

        sequence = self.user_sequences.get(int(user_id), [])

        # Fallback для пользователя без истории.
        if len(sequence) == 0:
            return np.asarray(
                [
                    self.popularity.get(int(movie_id), 0)
                    for movie_id in candidate_items
                ],
                dtype=np.float32
            )

        sequence = np.asarray(
            sequence,
            dtype=np.int64
        )[-self.config["max_len"]:]

        x = np.zeros(
            (1, self.config["max_len"]),
            dtype=np.int64
        )

        x[0, -len(sequence):] = sequence

        x = torch.tensor(
            x,
            dtype=torch.long,
            device=self.device
        )

        hidden = self.model(x)
        user_vector = hidden[0, -1]

        candidate_indices = np.asarray(
            [
                self.item2idx.get(int(movie_id), -1)
                for movie_id in candidate_items
            ],
            dtype=np.int64
        )

        scores = np.full(
            len(candidate_items),
            -1e9,
            dtype=np.float32
        )

        valid = candidate_indices > 0

        if valid.any():
            indices = torch.tensor(
                candidate_indices[valid],
                dtype=torch.long,
                device=self.device
            )

            item_vectors = self.model.item_embedding(indices)
            values = item_vectors @ user_vector

            scores[valid] = values.cpu().numpy()

        return scores


def load_recommender():
    """Загружает SASRec и объединяет её с MMR."""

    checkpoint_path = ARTIFACTS_DIR / "sasrec_checkpoint.pt"

    if not checkpoint_path.exists():
        raise FileNotFoundError(
            f"Не найден checkpoint: {checkpoint_path}"
        )

    base_model = SASRecBaseRecommender(checkpoint_path)

    similarity = MovieSimilarity(ARTIFACTS_DIR)

    recommender = MMRRecommender(
        base_model=base_model,
        similarity_func=similarity,
        lambda_param=0.7,
        top_n=200,
        top_k=10
    )

    return recommender


class MovieRecommendationService:
    def __init__(self, recommender):
        self.recommender = recommender
        self.catalog = MovieCatalog()

    def recommend(self, user_id, limit=10):
        base_model = self.recommender.base_model

        if user_id not in base_model.user_sequences:
            raise ValueError(f"Пользователь {user_id} не найден")

        seen_indices = set(base_model.user_sequences[user_id])

        candidate_items = np.asarray(
            [
                movie_id
                for movie_id, item_idx in base_model.item2idx.items()
                if item_idx not in seen_indices
            ],
            dtype=np.int64,
        )

        scores = self.recommender.score(user_id, candidate_items)

        recommendations = []
        order = np.argsort(-scores)

        for idx in order:
            if scores[idx] <= -1e8:
                continue

            movie_id = int(candidate_items[idx])
            movie_info = self.catalog.get_movie(movie_id)

            if movie_info is None:
                continue

            recommendations.append({
                "movie_id": movie_id,
                "title": movie_info["title"],
                "genres": movie_info["genres"],
                "rank": len(recommendations) + 1,
            })

            if len(recommendations) >= limit:
                break

        return recommendations
