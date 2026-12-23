import { describe, expect, it, vi, beforeEach } from 'vitest'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import App from './App'

// ---- поддельный бэкенд ----
const MOVIES = Array.from({ length: 40 }, (_, i) => ({
  movie_id: 100 + i,
  title: `Film ${i}, The (${1990 + (i % 20)})`,
  genres: i % 2 ? 'Drama|Comedy' : 'Action',
}))

function recs(ids, lambda) {
  return ids.map((id, i) => ({
    ...MOVIES[id - 100],
    rank: i + 1,
    relevance: 1 - i * 0.05,
    max_similarity: i === 0 ? 0 : 0.3,
    because: i % 2 === 0 ? [{ movie_id: 7, title: 'Source Movie, The (1999)' }] : [],
  })).map((m) => ({ ...m, lambdaUsed: lambda }))
}

const RELEVANT = [100, 101, 102, 103, 104, 105, 106, 107, 108, 109]
const DIVERSE = [100, 101, 102, 103, 104, 105, 106, 120, 121, 122] // 3 новых

let calls
function installBackend({ unknownUsers = [] } = {}) {
  calls = []
  vi.stubGlobal('fetch', vi.fn(async (url, options = {}) => {
    const u = new URL(url)
    calls.push({ path: u.pathname, search: u.search, method: options.method || 'GET', body: options.body })
    const json = (data, status = 200) => ({ ok: status < 400, status, json: async () => data })

    if (u.pathname === '/config')
      return json({ model: 'EASE', default_lambda: 0.7, supports_explanations: true })
    if (u.pathname === '/users/sample')
      return json({ users: [{ user_id: 5, history_len: 20 }, { user_id: 24, history_len: 60 }, { user_id: 77, history_len: 300 }] })
    if (u.pathname === '/movies/popular') return json({ movies: MOVIES.slice(0, 24) })
    if (u.pathname === '/movies/search') return json({ movies: MOVIES.filter((m) => m.title.includes(u.searchParams.get('q'))).slice(0, 5) })

    const metrics = (lam) => ({ genre_diversity: lam === 1 ? 0.62 : 0.81, n_genres: lam === 1 ? 5 : 9, mean_relevance: lam === 1 ? 0.85 : 0.7 })
    const pick = (lam) => (lam === 1 ? RELEVANT : DIVERSE)

    const m = u.pathname.match(/^\/recommend\/(\d+)$/)
    if (m) {
      if (unknownUsers.includes(Number(m[1]))) return json({ detail: `Пользователь ${m[1]} не найден` }, 404)
      const lam = Number(u.searchParams.get('lambda'))
      return json({ user_id: Number(m[1]), lambda: lam, metrics: metrics(lam), recommendations: recs(pick(lam), lam) })
    }
    if (u.pathname === '/recommend/custom') {
      const body = JSON.parse(options.body)
      return json({ lambda: body.lambda, metrics: metrics(body.lambda), recommendations: recs(pick(body.lambda), body.lambda) })
    }
    return json({ detail: 'not found' }, 404)
  }))
}

beforeEach(() => {
  vi.restoreAllMocks()
})

function renderDemo() {
  localStorage.setItem('lambdarec-demo', '1')
  return render(<App />)
}

describe('LambdaRec UI', () => {
  it('показывает подборку, модель и рекомендуемое значение λ', async () => {
    installBackend()
    renderDemo()

    await screen.findByText(/TOP-10 · EASE \+ MMR/)
    await waitFor(() => expect(document.querySelectorAll('.lr-card').length).toBe(10))
    expect(screen.getByText('λ = 0.70')).toBeInTheDocument()
    expect(screen.getByText('Сбалансированная подборка')).toBeInTheDocument()
    // по умолчанию берётся пользователь из середины списка примеров
    expect(calls.some((c) => c.path === '/recommend/24')).toBe(true)
  })

  it('λ < 1: помечает добавленные фильмы и показывает сравнение с λ = 1', async () => {
    installBackend()
    renderDemo()
    await waitFor(() => expect(document.querySelectorAll('.lr-card').length).toBe(10))

    // при λ = 0.7 (макет бэкенда возвращает «разнообразную» подборку) отмечены 3 добавленных фильма
    await waitFor(() => expect(document.querySelectorAll('.lr-badge').length).toBe(3))
    expect(screen.getByText(/3 из 10/)).toBeInTheDocument()
    expect(screen.getByText(/при λ = 1: 5/)).toBeInTheDocument()
    expect(screen.getByText(/Вместо них при λ = 1 были бы/)).toBeInTheDocument()

    // λ = 1: пометок нет
    fireEvent.click(screen.getByRole('button', { name: 'Точность' }))
    await waitFor(() => expect(screen.getByText('Только самые подходящие')).toBeInTheDocument())
    await waitFor(() => expect(document.querySelectorAll('.lr-badge').length).toBe(0))
    expect(screen.queryByText(/Вместо них/)).not.toBeInTheDocument()
  })

  it('ползунок отправляет запрос с новым λ', async () => {
    installBackend()
    renderDemo()
    await waitFor(() => expect(document.querySelectorAll('.lr-card').length).toBe(10))

    fireEvent.change(screen.getByLabelText(/Баланс между разнообразием/), { target: { value: '0.3' } })
    await waitFor(() => expect(calls.some((c) => c.search.includes('lambda=0.3'))).toBe(true))
    expect(screen.getByText('λ = 0.30')).toBeInTheDocument()
    expect(screen.getByText('Максимум разнообразия')).toBeInTheDocument()
  })

  it('объяснение «почему» содержит исходные фильмы', async () => {
    installBackend()
    renderDemo()
    await waitFor(() => expect(document.querySelectorAll('.lr-card').length).toBe(10))
    expect(screen.getAllByText(/Вам понравилось: «The Source Movie»/).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/Добавлен ради разнообразия/).length).toBe(3)
  })

  it('пользователь без истории: сообщение и переход к своему профилю', async () => {
    installBackend({ unknownUsers: [24] })
    renderDemo()
    await screen.findByText(/нет истории в обучающих данных/)
    await userEvent.click(screen.getByRole('button', { name: 'Собрать свой профиль' }))
    expect(await screen.findByText(/Выберите несколько фильмов/)).toBeInTheDocument()
  })

  it('онбординг: выбор фильмов, запрос /recommend/custom, сохранение профиля', async () => {
    installBackend()
    renderDemo()
    await waitFor(() => expect(document.querySelectorAll('.lr-card').length).toBe(10))

    await userEvent.click(screen.getByTitle('Мой профиль: выбранные фильмы'))
    const dialog = await screen.findByRole('dialog')
    const first = await within(dialog).findByRole('button', { name: /The Film 0\s*1990$/ })
    await userEvent.click(first)
    await userEvent.click(within(dialog).getByRole('button', { name: /The Film 1\s*1991$/ }))
    expect(within(dialog).getByText(/лучше выбрать хотя бы три/)).toBeInTheDocument()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Показать рекомендации' }))

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    await waitFor(() => expect(calls.some((c) => c.path === '/recommend/custom')).toBe(true))
    const custom = calls.find((c) => c.path === '/recommend/custom')
    expect(JSON.parse(custom.body).liked_movie_ids).toEqual([100, 101])
    expect(screen.getByRole('tab', { name: /Мой профиль · 2/ })).toHaveAttribute('aria-selected', 'true')
    expect(JSON.parse(localStorage.getItem('lambdarec-liked')).map((m) => m.movie_id)).toEqual([100, 101])

    // удаление фильма из профиля
    await userEvent.click(screen.getByRole('button', { name: /Убрать The Film 0/ }))
    await waitFor(() => expect(screen.getByRole('tab', { name: /Мой профиль · 1/ })).toBeInTheDocument())
  })

  it('сообщает, если сервер недоступен', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('Failed to fetch') }))
    renderDemo()
    expect((await screen.findAllByText(/Сервер рекомендаций недоступен/)).length).toBeGreaterThan(0)
  })

  it('каталог жанра берётся из API', async () => {
    installBackend()
    renderDemo()
    await userEvent.click(await screen.findByRole('button', { name: /Фантастика/ }))
    await waitFor(() => expect(calls.some((c) => c.path === '/movies/popular' && c.search.includes('genre=Sci-Fi'))).toBe(true))
    expect(await screen.findByText(/Самые популярные фильмы в жанре «Фантастика»/)).toBeInTheDocument()
  })
})


describe('отображение названий', () => {
  it('в поиске, профиле и подсказках артикль стоит в начале', async () => {
    installBackend()
    renderDemo()
    await waitFor(() => expect(document.querySelectorAll('.lr-card').length).toBe(10))

    await userEvent.type(screen.getByPlaceholderText('Поиск фильмов...'), 'Film 2')
    await userEvent.keyboard('{Enter}')
    const dropdown = await waitFor(() => {
      const el = document.querySelector('.search-dropdown')
      expect(el).toBeTruthy()
      return el
    })
    await waitFor(() => expect(dropdown.textContent).toContain('The Film 2 (1992)'))
    expect(dropdown.textContent).not.toContain('Film 2, The')
  })
})


describe('обычный режим и режим демонстрации', () => {
  it('новый пользователь видит приглашение вместо ползунка и вкладок', async () => {
    installBackend()
    render(<App />)

    expect(await screen.findByText('Начнём с нескольких фильмов')).toBeInTheDocument()
    expect(screen.queryByRole('tab')).not.toBeInTheDocument()
    expect(screen.queryByLabelText(/Баланс между разнообразием/)).not.toBeInTheDocument()
    await waitFor(() => expect(screen.getAllByText(/The Film \d+/).length).toBeGreaterThan(0)) // «Популярное»
    expect(calls.some((c) => c.path.startsWith('/recommend'))).toBe(false)
  })

  it('после выбора фильмов: подборка без показателей, пометок и запроса эталона', async () => {
    installBackend()
    render(<App />)

    await userEvent.click(await screen.findByRole('button', { name: 'Выбрать фильмы' }))
    const dialog = await screen.findByRole('dialog')
    await userEvent.click(await within(dialog).findByRole('button', { name: /The Film 0\s*1990$/ }))
    await userEvent.click(within(dialog).getByRole('button', { name: 'Показать рекомендации' }))

    await waitFor(() => expect(document.querySelectorAll('.lr-card').length).toBe(10))
    expect(screen.getByLabelText(/Баланс между разнообразием/)).toBeInTheDocument()
    expect(screen.queryByText('Как выглядит эта подборка')).not.toBeInTheDocument()
    expect(document.querySelectorAll('.lr-badge').length).toBe(0)
    expect(screen.queryByRole('tab')).not.toBeInTheDocument()
    expect(document.querySelector('.personalized-header .top-label').textContent).toBe('TOP-10')

    const recCalls = calls.filter((c) => c.path === '/recommend/custom')
    expect(recCalls.length).toBeGreaterThan(0)
    expect(recCalls.every((c) => JSON.parse(c.body).lambda === 0.7)).toBe(true) // эталон λ = 1 не запрашивается
  })

  it('кнопка «Демо» включает вкладки и показатели, настройка запоминается', async () => {
    installBackend()
    render(<App />)
    const toggle = await screen.findByRole('button', { name: 'Демо' })
    expect(toggle).toHaveAttribute('aria-pressed', 'false')

    await userEvent.click(toggle)
    expect(toggle).toHaveAttribute('aria-pressed', 'true')
    expect(await screen.findByRole('tab', { name: /Пользователь из датасета/ })).toBeInTheDocument()
    expect(localStorage.getItem('lambdarec-demo')).toBe('1')
    await waitFor(() => expect(document.querySelectorAll('.lr-card').length).toBe(10))
    expect(screen.getByText(/Как выглядит эта подборка/)).toBeInTheDocument()

    await userEvent.click(toggle)
    await waitFor(() => expect(screen.queryByRole('tab', { name: /Пользователь из датасета/ })).not.toBeInTheDocument())
  })
})
