from app.catalog import MovieCatalog

catalog = MovieCatalog()

for movie_id in [2706, 3408, 2762]:
    print(movie_id, "->", catalog.get_movie(movie_id))
