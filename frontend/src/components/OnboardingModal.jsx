import { useEffect, useState } from 'react'
import * as api from '../api'
import { parseTitle } from '../utils'

export default function OnboardingModal({ liked, onToggle, onClose, onDone }) {
  const [query, setQuery] = useState('')
  const [popular, setPopular] = useState([])
  const [found, setFound] = useState([])
  const [message, setMessage] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    api
      .getPopular({ limit: 24 }, controller.signal)
      .then((data) => setPopular(data.movies || []))
      .catch((error) => {
        if (error.name !== 'AbortError') setMessage(error.message)
      })
    return () => controller.abort()
  }, [])

  useEffect(() => {
    const text = query.trim()
    if (!text) return undefined

    const controller = new AbortController()
    const timer = setTimeout(async () => {
      try {
        const data = await api.searchMovies(text, 12, controller.signal)
        setFound(data.movies || [])
        setMessage('')
      } catch (error) {
        if (error.name !== 'AbortError') setMessage(error.message)
      }
    }, 300)

    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [query])

  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  const searching = query.trim().length > 0
  const shown = searching ? found : popular
  const likedIds = new Set(liked.map((m) => m.movie_id))

  return (
    <div className="lr-modal-overlay" onClick={onClose}>
      <div
        className="lr-modal"
        role="dialog"
        aria-modal="true"
        aria-label="Выбор фильмов для профиля"
        onClick={(e) => e.stopPropagation()}
      >
        <button type="button" className="lr-modal-close" onClick={onClose} aria-label="Закрыть">
          ×
        </button>

        <span className="eyebrow">МОЙ ПРОФИЛЬ</span>
        <h2>Какие фильмы вам нравятся?</h2>
        <p className="lr-modal-hint">
          Отметьте от трёх до десяти фильмов: по ним система построит подборку без регистрации
          и обучения. Можно искать по названию или выбрать из популярных.
        </p>

        <input
          className="lr-modal-search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Найти фильм по названию..."
          autoFocus
        />

        {message && <p className="error-message">{message}</p>}

        <div className="lr-pick-list">
          {searching && shown.length === 0 && !message && (
            <p className="lr-pick-empty">Ничего не найдено</p>
          )}
          {shown.map((movie) => {
            const selected = likedIds.has(movie.movie_id)
            return (
              <button
                key={movie.movie_id}
                type="button"
                className={selected ? 'lr-pick selected' : 'lr-pick'}
                aria-pressed={selected}
                onClick={() => onToggle(movie)}
              >
                <span>{selected ? '✓' : '＋'}</span>
                <strong>{parseTitle(movie.title).name}</strong>
                <em>{parseTitle(movie.title).year}</em>
              </button>
            )
          })}
        </div>

        <div className="lr-modal-footer">
          <span>
            Выбрано: <strong>{liked.length}</strong>
            {liked.length > 0 && liked.length < 3 && ' · лучше выбрать хотя бы три'}
          </span>
          <button
            type="button"
            className="primary-button"
            disabled={liked.length === 0}
            onClick={onDone}
          >
            Показать рекомендации
          </button>
        </div>
      </div>
    </div>
  )
}
