
import { useEffect, useState } from 'react'
import './App.css'

const API_URL = 'http://127.0.0.1:8000'

const popularMovies = [
  { title: 'Начало', year: 2010, genre: 'Фантастика', color: 'blue' },
  { title: 'Интерстеллар', year: 2014, genre: 'Фантастика', color: 'gray' },
  { title: 'Тёмный рыцарь', year: 2008, genre: 'Боевик', color: 'navy' },
  { title: 'Криминальное чтиво', year: 1994, genre: 'Криминал', color: 'brown' },
  { title: 'Форрест Гамп', year: 1994, genre: 'Драма', color: 'cream' },
]

const newMovies = [
  { title: 'Дюна: Часть вторая', year: 2024, genre: 'Фантастика', color: 'orange' },
  { title: 'Бедные-несчастные', year: 2023, genre: 'Драма', color: 'blue' },
  { title: 'Оппенгеймер', year: 2023, genre: 'Драма', color: 'brown' },
  { title: 'Барби', year: 2023, genre: 'Комедия', color: 'pink' },
  { title: 'Граф Монте-Кристо', year: 2024, genre: 'Приключения', color: 'navy' },
]

const genreMovies = {
  'Драма': [
    { title: 'Побег из Шоушенка', year: 1994, genre: 'Драма', color: 'navy' },
    { title: 'Зелёная миля', year: 1999, genre: 'Драма', color: 'green' },
    { title: 'Форрест Гамп', year: 1994, genre: 'Драма', color: 'cream' },
  ],
  'Комедия': [
    { title: '1+1', year: 2011, genre: 'Комедия', color: 'orange' },
    { title: 'Маска', year: 1994, genre: 'Комедия', color: 'green' },
    { title: 'Один дома', year: 1990, genre: 'Комедия', color: 'red' },
  ],
  'Триллер': [
    { title: 'Остров проклятых', year: 2010, genre: 'Триллер', color: 'navy' },
    { title: 'Семь', year: 1995, genre: 'Триллер', color: 'gray' },
    { title: 'Исчезнувшая', year: 2014, genre: 'Триллер', color: 'brown' },
  ],
  'Фантастика': [
    { title: 'Начало', year: 2010, genre: 'Фантастика', color: 'blue' },
    { title: 'Интерстеллар', year: 2014, genre: 'Фантастика', color: 'gray' },
    { title: 'Матрица', year: 1999, genre: 'Фантастика', color: 'green' },
  ],
  'Детектив': [
    { title: 'Достать ножи', year: 2019, genre: 'Детектив', color: 'brown' },
    { title: 'Шерлок Холмс', year: 2009, genre: 'Детектив', color: 'navy' },
    { title: 'Убийство в Восточном экспрессе', year: 2017, genre: 'Детектив', color: 'cream' },
  ],
  'Боевик': [
    { title: 'Тёмный рыцарь', year: 2008, genre: 'Боевик', color: 'navy' },
    { title: 'Гладиатор', year: 2000, genre: 'Боевик', color: 'brown' },
    { title: 'Безумный Макс: Дорога ярости', year: 2015, genre: 'Боевик', color: 'orange' },
  ],
  'Ужасы': [
    { title: 'Сияние', year: 1980, genre: 'Ужасы', color: 'red' },
    { title: 'Заклятие', year: 2013, genre: 'Ужасы', color: 'gray' },
    { title: 'Оно', year: 2017, genre: 'Ужасы', color: 'brown' },
  ],
  'Приключения': [
    { title: 'Парк Юрского периода', year: 1993, genre: 'Приключения', color: 'green' },
    { title: 'Индиана Джонс', year: 1981, genre: 'Приключения', color: 'orange' },
    { title: 'Пираты Карибского моря', year: 2003, genre: 'Приключения', color: 'navy' },
  ],
}

function MovieCard({ movie, onSelect }) {
  const genre = movie.genres || movie.genre || ''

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
      <div className={`movie-poster ${movie.color || 'navy'}`} />

      <div className="movie-card-info">
        <h3>{movie.title}</h3>
        {genre && <p>{genre.replaceAll('|', ' · ')}</p>}
        {movie.year && <p>{movie.year}</p>}
      </div>
    </article>
  )
}


function MovieDetailsPage({ movie, onBack, onWatch }) {
  if (!movie) return null

  const genre = movie.genres || movie.genre || ''
  const year = movie.year

  return (
    <section className="movie-details-page">
      <button className="back-button" onClick={onBack}>
        ← Назад к каталогу
      </button>

      <div className="movie-details-layout">
        <div className={`movie-details-poster ${movie.color || 'navy'}`}>
          <span className="poster-title">{movie.title}</span>
        </div>

        <div className="movie-details-content">
          <span className="eyebrow">LAMBDAREC · КАТАЛОГ</span>

          <h1>{movie.title}</h1>

          <div className="movie-details-meta">
            {year && <span>{year}</span>}
            {genre && (
              <span>{genre.replaceAll('|', ' · ')}</span>
            )}
          </div>

          <p className="movie-details-description">
            Информация о фильме. Подробное описание, актёрский состав
            и другие сведения можно будет добавить при подключении
            расширенного каталога фильмов.
          </p>

          {movie.movie_id && (
            <p className="movie-details-id">
              ID фильма: {movie.movie_id}
            </p>
          )}

          <button
            className="movie-watch-button"
            onClick={onWatch}
          >
            ▶ Смотреть
          </button>
        </div>
      </div>
    </section>
  )
}


function App() {
  const [userId] = useState(24)
  const [lambda, setLambda] = useState(0.5)

  const [theme, setTheme] = useState(
    () => localStorage.getItem('lambdarec-theme') || 'dark'
  )

  const [movies, setMovies] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const [search, setSearch] = useState('')
  const [searchResults, setSearchResults] = useState([])
  const [searchLoading, setSearchLoading] = useState(false)
  const [searchError, setSearchError] = useState('')

  const [selectedGenre, setSelectedGenre] = useState('Все жанры')
  const [currentPage, setCurrentPage] = useState('home')
  const [selectedMovie, setSelectedMovie] = useState(null)

  async function getRecommendations() {
    setLoading(true)
    setError('')

    try {
      const response = await fetch(
        `${API_URL}/recommend/${userId}?limit=10&lambda=${lambda}`
      )

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Не удалось загрузить рекомендации')
      }

      setMovies(data.recommendations)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  async function searchMovies(query) {
    if (!query.trim()) {
      setSearchResults([])
      setSearchError('')
      return
    }

    setSearchLoading(true)
    setSearchError('')
    setSearchResults([])

    try {
      const response = await fetch(
        `${API_URL}/movies/search?q=${encodeURIComponent(query)}&limit=10`
      )

      if (!response.ok) {
        throw new Error('Не удалось выполнить поиск')
      }

      const data = await response.json()
      setSearchResults(data.movies || [])
    } catch (err) {
      setSearchError(err.message)
      setSearchResults([])
    } finally {
      setSearchLoading(false)
    }
  }

  useEffect(() => {
    const timer = setTimeout(() => {
      getRecommendations()
    }, 500)

    return () => clearTimeout(timer)
  }, [lambda])

  function changeTheme() {
    const nextTheme = theme === 'dark' ? 'light' : 'dark'
    setTheme(nextTheme)
    localStorage.setItem('lambdarec-theme', nextTheme)
  }

  return (
    <main className={`app ${theme}`}>

      {currentPage === 'movie' ? (
  <MovieDetailsPage
    movie={selectedMovie}
    onBack={() => setCurrentPage('home')}
    onWatch={() => {
      alert('Видеоплеер подключим на следующем этапе')
    }}
  />
) : currentPage === 'genre' ? (
        <section className="genre-page">
          <button
            className="back-button"
            onClick={() => setCurrentPage('home')}
          >
            ← На главную
          </button>

          <div className="genre-page-heading">
            <span className="eyebrow">КАТАЛОГ ФИЛЬМОВ</span>
            <h1>{selectedGenre}</h1>
            <p>Подборка фильмов в жанре «{selectedGenre}»</p>
          </div>

          <div className="movie-grid">
            {(genreMovies[selectedGenre] || []).map((movie) => (
              <MovieCard
                  key={movie.title}
                  movie={movie}
                  onSelect={(movie) => {
  setSelectedMovie(movie)
  setCurrentPage('movie')
}}
                />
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
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') {
                      searchMovies(search)
                    }
                  }}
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

              {searchLoading && (
                <div className="search-dropdown">
                  Поиск фильмов...
                </div>
              )}

              {searchError && (
                <div className="search-dropdown">
                  {searchError}
                </div>
              )}

              {!searchLoading && search.trim() && searchResults.length > 0 && (
                <div className="search-dropdown">
                  {searchResults.map((movie) => (
                    <div
                      className="search-result"
                      key={movie.movie_id}
                      onClick={() => {
                          setSelectedMovie(movie)
                          setCurrentPage('movie')
                          setSearch('')
                          setSearchResults([])
                        }}
                    >
                      <strong>{movie.title}</strong>
                      <span>
                        {(movie.genres || '').replaceAll('|', ' · ')}
                      </span>
                    </div>
                  ))}
                </div>
              )}

              {!searchLoading &&
                search.trim() &&
                !searchError &&
                searchResults.length === 0 && (
                  <div className="search-dropdown">
                    Ничего не найдено
                  </div>
                )}
            </div>

            <nav className="navigation">
              <a href="#movies">Фильмы</a>
              <a href="#series">Сериалы</a>
              <a href="#collections">Подборки</a>
            </nav>

            <div className="header-actions">
              <button title="Закладки">♡</button>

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
                  Персональная подборка фильмов с балансом
                  релевантности и разнообразия.
                </p>
              </div>
            </div>

            <div className="personalized-block">
              <div className="personalized-header">
                <div>
                  <span className="eyebrow">ДЛЯ ВАС</span>
                  <h2>Персональные рекомендации</h2>
                </div>

                <span className="top-label">TOP-10</span>
              </div>

              <div className="lambda-panel">
                <div className="lambda-title">
                  <strong>Настройте баланс рекомендаций</strong>
                  <span>{lambda.toFixed(2)}</span>
                </div>

                <div className="lambda-labels">
                  <span>Больше разнообразия</span>
                  <span>Больше релевантности</span>
                </div>

                <div className="lambda-controls">
                  <input
                    type="range"
                    min="0"
                    max="1"
                    step="0.05"
                    value={lambda}
                    onChange={(e) => setLambda(Number(e.target.value))}
                  />
                </div>

                <p className="lambda-hint">
                  Выберите, что для вас важнее: точность или разнообразие
                </p>
              </div>

              {error && <p className="error-message">{error}</p>}

              {loading && movies.length === 0 && (
                <p className="loading-message">
                  Подбираем фильмы для вас...
                </p>
              )}

              {!loading && movies.length === 0 && !error && (
                <p className="loading-message">
                  Рекомендаций пока нет.
                </p>
              )}

              <div className="movie-grid">
                  {movies.map((movie, index) => (
                    <MovieCard
                      key={movie.movie_id}
                      movie={{
                        ...movie,
                        color: ['blue', 'brown', 'navy', 'orange', 'cream'][index % 5],
                      }}
                      onSelect={(movie) => {
  setSelectedMovie(movie)
  setCurrentPage('movie')
}}
                    />
                  ))}
                </div>
            </div>
          </section>

          <section className="genre-section">
            <div className="genre-section-inner">
              <div className="personalized-header">
                <div>
                  <span className="eyebrow">ОТКРОЙТЕ ДЛЯ СЕБЯ</span>
                  <h2>Выберите жанр</h2>
                </div>

                <span className="top-label">8 ЖАНРОВ</span>
              </div>

              <div className="genre-grid">
                {[
                  { name: 'Драма', color: 'genre-drama' },
                  { name: 'Комедия', color: 'genre-comedy' },
                  { name: 'Триллер', color: 'genre-thriller' },
                  { name: 'Фантастика', color: 'genre-scifi' },
                  { name: 'Детектив', color: 'genre-detective' },
                  { name: 'Боевик', color: 'genre-action' },
                  { name: 'Ужасы', color: 'genre-horror' },
                  { name: 'Приключения', color: 'genre-adventure' },
                ].map((genre) => (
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

                <a className="section-link" href="#popular">
                  Все фильмы <span>→</span>
                </a>
              </div>

              <div className="popular-panel-heading">
                <span>Популярные фильмы</span>
                <span className="popular-count">TOP-5</span>
              </div>

              <div className="movie-grid">
                {popularMovies.map((movie) => (
                  <MovieCard
                      key={movie.title}
                      movie={movie}
                      onSelect={(movie) => {
  setSelectedMovie(movie)
  setCurrentPage('movie')
}}
                    />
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
    </main>
  )
}

export default App
