// Русские названия жанров интерфейса -> жанры MovieLens
export const GENRE_MAP = {
  'Драма': 'Drama',
  'Комедия': 'Comedy',
  'Триллер': 'Thriller',
  'Фантастика': 'Sci-Fi',
  'Детектив': 'Mystery',
  'Боевик': 'Action',
  'Ужасы': 'Horror',
  'Приключения': 'Adventure',
}

const POSTER_COLORS = ['blue', 'brown', 'navy', 'orange', 'cream', 'gray', 'pink']

export function posterColor(movieId) {
  return POSTER_COLORS[Math.abs(Number(movieId) || 0) % POSTER_COLORS.length]
}

// Артикли в конце названия, как в MovieLens: "Matrix, The (1999)"
const ARTICLES = 'The|A|An|Les|La|Le|Il|El|Das|Der|Die|Los|Las|Un|Une'
const ARTICLE_RE = new RegExp(`^(.*), (${ARTICLES})$`)

// "Matrix, The (1999)" -> { name: "The Matrix", year: "1999", alt: "" }
// "Boot, Das (Boat, The) (1981)" -> { name: "Das Boot", year: "1981", alt: "Boat, The" }
export function parseTitle(rawTitle = '') {
  const yearMatch = rawTitle.match(/^(.*?)\s*\((\d{4})\)\s*$/)
  let body = yearMatch ? yearMatch[1] : rawTitle
  const year = yearMatch ? yearMatch[2] : ''

  // Альтернативные названия в скобках в конце: убираем из основного названия
  const alternatives = []
  for (let match = body.match(/^(.*?)\s*\(([^()]*)\)\s*$/); match; match = body.match(/^(.*?)\s*\(([^()]*)\)\s*$/)) {
    alternatives.unshift(match[2])
    body = match[1]
  }

  const article = body.match(ARTICLE_RE)
  const name = article ? `${article[2]} ${article[1]}` : body.replace(/^(.*), L'$/, "L'$1")

  return { name, year, alt: alternatives.join('; ') }
}

// Название для показа в тексте: "The Matrix (1999)"
export function displayTitle(rawTitle = '') {
  const { name, year } = parseTitle(rawTitle)
  return year ? `${name} (${year})` : name
}

export function genreList(genres = '') {
  return genres ? genres.split('|').filter(Boolean) : []
}

export const percent = (value) => `${Math.round((Number(value) || 0) * 100)}%`

// Текстовая подпись положения ползунка λ
export function lambdaLabel(value, recommended = 0.7) {
  if (value >= 0.95) return 'Только самые подходящие'
  if (Math.abs(value - recommended) <= 0.1) return 'Сбалансированная подборка'
  if (value > recommended) return 'Чуть больше разнообразия'
  if (value >= 0.4) return 'Заметно разнообразнее'
  return 'Максимум разнообразия'
}

// Что изменилось по сравнению с подборкой «только релевантность» (λ = 1)
export function diffRecommendations(current = [], baseline = []) {
  const baselineIds = new Set(baseline.map((m) => m.movie_id))
  const currentIds = new Set(current.map((m) => m.movie_id))
  return {
    addedIds: new Set(current.filter((m) => !baselineIds.has(m.movie_id)).map((m) => m.movie_id)),
    dropped: baseline.filter((m) => !currentIds.has(m.movie_id)),
  }
}

export function toggleMovie(list, movie) {
  const exists = list.some((m) => m.movie_id === movie.movie_id)
  if (exists) return list.filter((m) => m.movie_id !== movie.movie_id)
  return [...list, { movie_id: movie.movie_id, title: movie.title, genres: movie.genres }]
}

export function loadLiked() {
  try {
    const parsed = JSON.parse(localStorage.getItem('lambdarec-liked') || '[]')
    return Array.isArray(parsed) ? parsed.filter((m) => m && m.movie_id) : []
  } catch {
    return []
  }
}

export function saveLiked(list) {
  try {
    localStorage.setItem('lambdarec-liked', JSON.stringify(list))
  } catch {
    /* хранилище недоступно: профиль живёт только в памяти */
  }
}

// Режим демонстрации: ?demo=1 в адресе или сохранённая настройка
export function loadDemo() {
  try {
    const param = new URLSearchParams(window.location.search).get('demo')
    if (param === '1' || param === 'true') return true
    if (param === '0' || param === 'false') return false
    return localStorage.getItem('lambdarec-demo') === '1'
  } catch {
    return false
  }
}

export function saveDemo(value) {
  try {
    localStorage.setItem('lambdarec-demo', value ? '1' : '0')
  } catch {
    /* хранилище недоступно */
  }
}
