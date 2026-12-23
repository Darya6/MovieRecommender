import { genreList, parseTitle, percent, posterColor } from '../utils'

function whyText(movie, added) {
  const lines = []

  if (movie.because && movie.because.length > 0) {
    const titles = movie.because.map((m) => `«${parseTitle(m.title).name}»`).join(' и ')
    lines.push(`Вам понравилось: ${titles}. Эти фильмы вносят наибольший вклад в оценку.`)
  } else if (!added) {
    lines.push('Один из самых подходящих вам фильмов по оценке модели.')
  }

  if (added) {
    lines.push(
      'Добавлен ради разнообразия: он заметно отличается от других фильмов подборки, ' +
        'поэтому вытеснил более похожий.'
    )
  }

  if (movie.rank > 1) {
    lines.push(`Похожесть на уже выбранные фильмы: ${percent(movie.max_similarity)}.`)
  }
  return lines
}

export default function RecommendationCard({ movie, added, onSelect }) {
  const { name, year } = parseTitle(movie.title)
  const genres = genreList(movie.genres)
  const reasons = whyText(movie, added)

  return (
    <article
      className={added ? 'lr-card added' : 'lr-card'}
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
      <div className={`movie-poster ${posterColor(movie.movie_id)}`}>
        <span className="lr-rank">{movie.rank}</span>
        {added && <span className="lr-badge">Для разнообразия</span>}
      </div>

      <div className="movie-card-info">
        <h3>{name}</h3>
        <div className="lr-chips">
          {genres.slice(0, 3).map((genre) => (
            <span key={genre}>{genre}</span>
          ))}
        </div>
        {year && <p>{year}</p>}

        <div className="lr-relevance" title="Релевантность относительно лучших кандидатов модели">
          <div className="lr-bar">
            <div className="lr-bar-fill" style={{ width: percent(movie.relevance) }} />
          </div>
          <span>{percent(movie.relevance)}</span>
        </div>
      </div>

      <div className="lr-popover" role="tooltip">
        <strong>Почему в подборке</strong>
        {reasons.map((line) => (
          <p key={line}>{line}</p>
        ))}
      </div>
    </article>
  )
}
