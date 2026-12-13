
import json
from pathlib import Path

import numpy as np


class MovieSimilarity:
    def __init__(self, artifacts_dir):
        artifacts_dir = Path(artifacts_dir)

        matrix_path = artifacts_dir / "similarity_matrix.npy"
        mapping_path = artifacts_dir / "movie_to_idx.json"

        self.matrix = np.load(matrix_path)

        with open(mapping_path, "r", encoding="utf-8") as f:
            mapping = json.load(f)

        self.movie_to_idx = {
            int(movie_id): int(idx)
            for movie_id, idx in mapping.items()
        }

        if self.matrix.ndim != 2:
            raise ValueError("Матрица должна быть двумерной.")

        if self.matrix.shape[0] != self.matrix.shape[1]:
            raise ValueError("Матрица должна быть квадратной.")

        if any(
            idx < 0 or idx >= self.matrix.shape[0]
            for idx in self.movie_to_idx.values()
        ):
            raise ValueError("Некорректные индексы фильмов.")

    def __call__(self, movie_a, movie_b):
        idx_a = self.movie_to_idx.get(int(movie_a))
        idx_b = self.movie_to_idx.get(int(movie_b))

        if idx_a is None or idx_b is None:
            return 0.0

        return float(self.matrix[idx_a, idx_b])
