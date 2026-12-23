import { genreList, parseTitle, posterColor } from '../utils'

export default function MovieCard({ movie, onSelect }) {
  const { name, year } = parseTitle(movie.title)
  const genres = genreList(movie.genres)

  return (
    <article
      className="movie-card"
      role="button"
      tabIndex={0}
      onClick={() => onSelect?.(movie)}
      onKeyDown={(e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault()
          onSelect?.(movie)
        }
      }}
    >
      <div className={`movie-poster ${posterColor(movie.movie_id)}`} />

      <div className="movie-card-info">
        <h3>{name}</h3>
        {genres.length > 0 && <p>{genres.join(' · ')}</p>}
        {year && <p>{year}</p>}
      </div>
    </article>
  )
}
