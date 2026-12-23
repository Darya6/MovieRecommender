const API_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'

export class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

async function request(path, { signal, method = 'GET', body } = {}) {
  let response
  try {
    response = await fetch(`${API_URL}${path}`, {
      method,
      signal,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    })
  } catch (err) {
    if (err.name === 'AbortError') throw err
    throw new ApiError('Сервер рекомендаций недоступен. Запущен ли бэкенд?', 0)
  }

  const data = await response.json().catch(() => ({}))

  if (!response.ok) {
    const detail = Array.isArray(data.detail) ? 'Некорректный запрос' : data.detail
    throw new ApiError(detail || 'Ошибка сервера', response.status)
  }
  return data
}

export const getConfig = (signal) => request('/config', { signal })

export const getSampleUsers = (count = 6, signal) =>
  request(`/users/sample?count=${count}`, { signal })

export const getPopular = ({ limit = 10, genre } = {}, signal) => {
  const params = new URLSearchParams({ limit: String(limit) })
  if (genre) params.set('genre', genre)
  return request(`/movies/popular?${params}`, { signal })
}

export const searchMovies = (query, limit = 10, signal) =>
  request(`/movies/search?q=${encodeURIComponent(query)}&limit=${limit}`, { signal })

export const getUserRecommendations = (userId, lambda, signal) =>
  request(`/recommend/${userId}?limit=10&lambda=${lambda}`, { signal })

export const getCustomRecommendations = (movieIds, lambda, signal) =>
  request('/recommend/custom', {
    signal,
    method: 'POST',
    body: { liked_movie_ids: movieIds, lambda, limit: 10 },
  })
