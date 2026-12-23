import { useEffect, useState } from 'react'
import './App.css'
import * as api from './api'
import MovieCard from './components/MovieCard'
import OnboardingModal from './components/OnboardingModal'
import Recommendations from './components/Recommendations'
import {
  GENRE_MAP,
  displayTitle,
  genreList,
  loadDemo,
  loadLiked,
  parseTitle,
  posterColor,
  saveDemo,
  saveLiked,
  toggleMovie,
} from './utils'

function MovieDetailsPage({ movie, isLiked, onToggleLike, onBack, onWatch }) {
  if (!movie) return null

  const { name, year } = parseTitle(movie.title)
  const genres = genreList(movie.genres)

  return (
    <section className="movie-details-page">
      <button className="back-button" onClick={onBack}>
        ← Назад к каталогу
      </button>

      <div className="movie-details-layout">
        <div className={`movie-details-poster ${posterColor(movie.movie_id)}`}>
          <span className="poster-title">{name}</span>
        </div>

        <div className="movie-details-content">
          <span className="eyebrow">LAMBDAREC · КАТАЛОГ</span>

          <h1>{name}</h1>

          <div className="movie-details-meta">
            {year && <span>{year}</span>}
            {genres.length > 0 && <span>{genres.join(' · ')}</span>}
          </div>

          <p className="movie-details-description">
            Информация о фильме. Подробное описание, актёрский состав и другие сведения можно
            будет добавить при подключении расширенного каталога фильмов.
          </p>

          {movie.movie_id && <p className="movie-details-id">ID фильма: {movie.movie_id}</p>}

          <div className="lr-details-actions">
            <button className="movie-watch-button" onClick={onWatch}>
              ▶ Смотреть
            </button>
            <button
              type="button"
              className={isLiked ? 'lr-like-button active' : 'lr-like-button'}
              onClick={() => onToggleLike(movie)}
              aria-pressed={isLiked}
            >
              {isLiked ? '♥ В моём профиле' : '♡ Мне нравится'}
            </button>
          </div>
        </div>
      </div>
    </section>
  )
}

function useCatalog(genre) {
  const [state, setState] = useState({ key: null, movies: [], error: '' })
  const key = genre || 'all'

  useEffect(() => {
    const controller = new AbortController()
    api
      .getPopular({ limit: genre ? 15 : 10, genre }, controller.signal)
      .then((data) => setState({ key, movies: data.movies || [], error: '' }))
      .catch((error) => {
        if (error.name !== 'AbortError') setState({ key, movies: [], error: error.message })
      })
    return () => controller.abort()
  }, [genre, key])

  return { ...state, loading: state.key !== key }
}

const GENRE_CARDS = [
  { name: 'Драма', color: 'genre-drama' },
  { name: 'Комедия', color: 'genre-comedy' },
  { name: 'Триллер', color: 'genre-thriller' },
  { name: 'Фантастика', color: 'genre-scifi' },
  { name: 'Детектив', color: 'genre-detective' },
  { name: 'Боевик', color: 'genre-action' },
  { name: 'Ужасы', color: 'genre-horror' },
  { name: 'Приключения', color: 'genre-adventure' },
]

function App() {
  const [config, setConfig] = useState(null)
  const [configError, setConfigError] = useState('')

  const [theme, setTheme] = useState(() => localStorage.getItem('lambdarec-theme') || 'dark')

  const [demo, setDemo] = useState(loadDemo)
  const [liked, setLiked] = useState(loadLiked)
  const [mode, setMode] = useState(() => (loadLiked().length > 0 ? 'profile' : 'user'))
  const [onboardingOpen, setOnboardingOpen] = useState(false)

  const [search, setSearch] = useState('')
  const [searchResults, setSearchResults] = useState([])
  const [searchLoading, setSearchLoading] = useState(false)
  const [searchError, setSearchError] = useState('')

  const [selectedGenre, setSelectedGenre] = useState('Драма')
  const [currentPage, setCurrentPage] = useState('home')
  const [selectedMovie, setSelectedMovie] = useState(null)

  const popular = useCatalog(null)
  const genreCatalog = useCatalog(currentPage === 'genre' ? GENRE_MAP[selectedGenre] : undefined)

  useEffect(() => {
    const controller = new AbortController()
    api
      .getConfig(controller.signal)
      .then(setConfig)
      .catch((error) => {
        if (error.name !== 'AbortError') setConfigError(error.message)
      })
    return () => controller.abort()
  }, [])

  function updateLiked(updater) {
    setLiked((previous) => {
      const next = updater(previous)
      saveLiked(next)
      return next
    })
  }

  function openMovie(movie) {
    setSelectedMovie(movie)
    setCurrentPage('movie')
  }

  async function runSearch(query) {
    if (!query.trim()) {
      setSearchResults([])
      setSearchError('')
      return
    }

    setSearchLoading(true)
    setSearchError('')

    try {
      const data = await api.searchMovies(query, 10)
      setSearchResults(data.movies || [])
    } catch (error) {
      setSearchError(error.message)
      setSearchResults([])
    } finally {
      setSearchLoading(false)
    }
  }

  function toggleDemo() {
    const next = !demo
    setDemo(next)
    saveDemo(next)
  }

  function changeTheme() {
    const nextTheme = theme === 'dark' ? 'light' : 'dark'
    setTheme(nextTheme)
    localStorage.setItem('lambdarec-theme', nextTheme)
  }

  const likedIds = new Set(liked.map((m) => m.movie_id))

  return (
    <main className={`app ${theme}`}>
      {currentPage === 'movie' ? (
        <MovieDetailsPage
          movie={selectedMovie}
          isLiked={selectedMovie ? likedIds.has(selectedMovie.movie_id) : false}
          onToggleLike={(movie) => updateLiked((prev) => toggleMovie(prev, movie))}
          onBack={() => setCurrentPage('home')}
          onWatch={() => alert('Видеоплеер подключим на следующем этапе')}
        />
      ) : currentPage === 'genre' ? (
        <section className="genre-page">
          <button className="back-button" onClick={() => setCurrentPage('home')}>
            ← На главную
          </button>

          <div className="genre-page-heading">
            <span className="eyebrow">КАТАЛОГ ФИЛЬМОВ</span>
            <h1>{selectedGenre}</h1>
            <p>Самые популярные фильмы в жанре «{selectedGenre}»</p>
          </div>

          {genreCatalog.error && <p className="error-message">{genreCatalog.error}</p>}
          {genreCatalog.loading && <p className="loading-message">Загружаем каталог...</p>}

          <div className="movie-grid">
            {genreCatalog.movies.map((movie) => (
              <MovieCard key={movie.movie_id} movie={movie} onSelect={openMovie} />
            ))}
          </div>
        </section>
      ) : (
        <>
          <header className="header">
            <a
              className="logo"
              href="/"
              onClick={(e) => {
                e.preventDefault()
                setCurrentPage('home')
              }}
            >
              λ LambdaRec
            </a>

            <div className="search-container">
              <div className="search-box">
                <span>⌕</span>

                <input
                  value={search}
                  onChange={(e) => {
                    setSearch(e.target.value)
                    if (!e.target.value.trim()) {
                      setSearchResults([])
                      setSearchError('')
                    }
                  }}
                  onKeyDown={(e) => e.key === 'Enter' && runSearch(search)}
                  placeholder="Поиск фильмов..."
                />

                {search && (
                  <button
                    type="button"
                    onClick={() => {
                      setSearch('')
                      setSearchResults([])
                      setSearchError('')
                    }}
                  >
                    ×
                  </button>
                )}
              </div>

              {searchLoading && <div className="search-dropdown">Поиск фильмов...</div>}
              {searchError && <div className="search-dropdown">{searchError}</div>}

              {!searchLoading && search.trim() && searchResults.length > 0 && (
                <div className="search-dropdown">
                  {searchResults.map((movie) => (
                    <div
                      className="search-result"
                      key={movie.movie_id}
                      onClick={() => {
                        openMovie(movie)
                        setSearch('')
                        setSearchResults([])
                      }}
                    >
                      <strong>{displayTitle(movie.title)}</strong>
                      <span>{genreList(movie.genres).join(' · ')}</span>
                    </div>
                  ))}
                </div>
              )}

              {!searchLoading &&
                search.trim() &&
                !searchError &&
                searchResults.length === 0 && (
                  <div className="search-dropdown">Нажмите Enter для поиска</div>
                )}
            </div>

            <nav className="navigation">
              <a href="#movies">Фильмы</a>
              <a href="#popular">Популярное</a>
              <a href="#genres">Жанры</a>
            </nav>

            <div className="header-actions">
              <button
                title="Мой профиль: выбранные фильмы"
                onClick={() => setOnboardingOpen(true)}
                className="lr-heart"
              >
                ♡{liked.length > 0 && <span className="lr-heart-count">{liked.length}</span>}
              </button>

              <button
                type="button"
                className={demo ? 'lr-demo-toggle active' : 'lr-demo-toggle'}
                onClick={toggleDemo}
                aria-pressed={demo}
                title="Режим демонстрации: пользователи датасета, показатели подборки, сравнение с λ = 1"
              >
                Демо
              </button>

              <button onClick={changeTheme} title="Сменить тему">
                {theme === 'dark' ? '☀' : '☾'}
              </button>

              <button className="profile-button" title="Профиль">
                A
              </button>
            </div>
          </header>

          <section className="recommendation-section" id="movies">
            <div className="hero-heading">
              <div>
                <span className="eyebrow">ВАШИ РЕКОМЕНДАЦИИ</span>
                <h1>Что посмотрим сегодня?</h1>
                <p>
                  Персональная подборка фильмов с балансом релевантности и разнообразия: двигайте
                  ползунок и смотрите, как меняется выдача.
                </p>
              </div>
            </div>

            {configError && <p className="error-message">{configError}</p>}

            {config && (
              <Recommendations
                key={config.model}
                config={config}
                demo={demo}
                mode={mode}
                onModeChange={setMode}
                liked={liked}
                onRemoveLiked={(movie) => updateLiked((prev) => toggleMovie(prev, movie))}
                onEditLiked={() => setOnboardingOpen(true)}
                onSelectMovie={openMovie}
              />
            )}
          </section>

          <section className="genre-section" id="genres">
            <div className="genre-section-inner">
              <div className="personalized-header">
                <div>
                  <span className="eyebrow">ОТКРОЙТЕ ДЛЯ СЕБЯ</span>
                  <h2>Выберите жанр</h2>
                </div>

                <span className="top-label">8 ЖАНРОВ</span>
              </div>

              <div className="genre-grid">
                {GENRE_CARDS.map((genre) => (
                  <button
                    key={genre.name}
                    className={`genre-card ${genre.color}`}
                    onClick={() => {
                      setSelectedGenre(genre.name)
                      setCurrentPage('genre')
                    }}
                  >
                    <span>{genre.name}</span>
                    <span className="genre-arrow">↗</span>
                  </button>
                ))}
              </div>
            </div>
          </section>

          <section className="content-section popular-section" id="popular">
            <div className="popular-movies-panel">
              <div className="popular-header">
                <div>
                  <span className="eyebrow">ВЫБОР ЗРИТЕЛЕЙ</span>
                  <h2>Популярное сейчас</h2>
                </div>
              </div>

              <div className="popular-panel-heading">
                <span>Чаще всего получают высокие оценки</span>
                <span className="popular-count">TOP-10</span>
              </div>

              {popular.error && <p className="error-message">{popular.error}</p>}

              <div className="movie-grid">
                {popular.movies.map((movie) => (
                  <MovieCard key={movie.movie_id} movie={movie} onSelect={openMovie} />
                ))}
              </div>
            </div>
          </section>

          <footer className="footer">
            <div className="logo">λ LambdaRec</div>
            <span>О проекте</span>
            <span>Помощь</span>
            <span>Контакты</span>
          </footer>
        </>
      )}

      {onboardingOpen && (
        <OnboardingModal
          liked={liked}
          onToggle={(movie) => updateLiked((prev) => toggleMovie(prev, movie))}
          onClose={() => setOnboardingOpen(false)}
          onDone={() => {
            setMode('profile')
            setOnboardingOpen(false)
          }}
        />
      )}
    </main>
  )
}

export default App
