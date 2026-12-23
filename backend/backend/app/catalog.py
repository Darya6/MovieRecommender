from pathlib import Path

import pandas as pd


ARTIFACTS_DIR = (
    Path(__file__).resolve().parent.parent
    / "artifacts"
    / "sasrec_backend"
)


class MovieCatalog:
    def __init__(self, artifacts_dir=ARTIFACTS_DIR):
        movies_path = Path(artifacts_dir) / "movies.csv"

        self.movies = pd.read_csv(movies_path)
        self.movies["movie_id"] = self.movies["movie_id"].astype(int)

        self.movies_by_id = (
            self.movies.set_index("movie_id")[["title", "genres"]]
            .to_dict(orient="index")
        )

    def __contains__(self, movie_id):
        return int(movie_id) in self.movies_by_id

    def get_movie(self, movie_id):
        return self.movies_by_id.get(int(movie_id))

    def search_movies(self, query, limit=10):
        query = query.strip()

        if not query:
            return []

        matches = self.movies[
            self.movies["title"].astype(str).str.contains(
                query,
                case=False,
                regex=False,
                na=False,
            )
        ].head(limit)

        return [
            {
                "movie_id": int(row["movie_id"]),
                "title": row["title"],
                "genres": row["genres"],
            }
            for _, row in matches.iterrows()
        ]
