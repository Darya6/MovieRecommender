import test from 'node:test'
import assert from 'node:assert/strict'
import {
  loadDemo, saveDemo, parseTitle, displayTitle, lambdaLabel, diffRecommendations, toggleMovie, percent, genreList, posterColor,
} from './utils.js'

test('parseTitle переставляет артикль и выделяет год', () => {
  assert.deepEqual(parseTitle('Shining, The (1980)'), { name: 'The Shining', year: '1980', alt: '' })
  assert.deepEqual(parseTitle('Matrix, The (1999)'), { name: 'The Matrix', year: '1999', alt: '' })
  assert.deepEqual(parseTitle('Toy Story (1995)'), { name: 'Toy Story', year: '1995', alt: '' })
  assert.deepEqual(parseTitle('No Year'), { name: 'No Year', year: '', alt: '' })
  assert.deepEqual(parseTitle('American in Paris, An (1951)'), { name: 'An American in Paris', year: '1951', alt: '' })
})

test('parseTitle обрабатывает альтернативные названия и иностранные артикли', () => {
  assert.deepEqual(
    parseTitle('City of Lost Children, The (Cité des enfants perdus, La) (1995)'),
    { name: 'The City of Lost Children', year: '1995', alt: 'Cité des enfants perdus, La' }
  )
  assert.deepEqual(parseTitle('Boot, Das (Boat, The) (1981)'), { name: 'Das Boot', year: '1981', alt: 'Boat, The' })
  assert.deepEqual(parseTitle('Misérables, Les (1995)'), { name: 'Les Misérables', year: '1995', alt: '' })
  assert.deepEqual(
    parseTitle('Ghost in the Shell (Kôkaku kidôtai) (1995)'),
    { name: 'Ghost in the Shell', year: '1995', alt: 'Kôkaku kidôtai' }
  )
  assert.deepEqual(parseTitle("Postino, Il (The Postman) (1994)").name, 'Il Postino')
})

test('displayTitle даёт читаемую строку с годом', () => {
  assert.equal(displayTitle('Matrix, The (1999)'), 'The Matrix (1999)')
  assert.equal(displayTitle('Untitled'), 'Untitled')
})

test('lambdaLabel выбирает подпись по положению ползунка', () => {
  assert.equal(lambdaLabel(1), 'Только самые подходящие')
  assert.equal(lambdaLabel(0.7), 'Сбалансированная подборка')
  assert.equal(lambdaLabel(0.55), 'Заметно разнообразнее')
  assert.equal(lambdaLabel(0.1), 'Максимум разнообразия')
  assert.equal(lambdaLabel(0.8, 0.5), 'Чуть больше разнообразия')
})

test('diffRecommendations находит добавленные и вытесненные фильмы', () => {
  const base = [{ movie_id: 1 }, { movie_id: 2 }, { movie_id: 3 }]
  const cur = [{ movie_id: 1 }, { movie_id: 4 }, { movie_id: 3 }]
  const { addedIds, dropped } = diffRecommendations(cur, base)
  assert.deepEqual([...addedIds], [4])
  assert.deepEqual(dropped.map((m) => m.movie_id), [2])
  assert.equal(diffRecommendations([], []).addedIds.size, 0)
})

test('toggleMovie добавляет и убирает фильм, не мутируя список', () => {
  const movie = { movie_id: 5, title: 'X', genres: 'Drama', extra: 1 }
  const a = toggleMovie([], movie)
  assert.deepEqual(a, [{ movie_id: 5, title: 'X', genres: 'Drama' }])
  assert.deepEqual(toggleMovie(a, movie), [])
  assert.equal(a.length, 1)
})

test('мелкие помощники', () => {
  assert.equal(percent(0.876), '88%')
  assert.equal(percent(undefined), '0%')
  assert.deepEqual(genreList('Action|Sci-Fi'), ['Action', 'Sci-Fi'])
  assert.deepEqual(genreList(''), [])
  assert.equal(posterColor(7), posterColor(14))
})

test('loadDemo: адрес важнее сохранённой настройки', () => {
  const store = {}
  globalThis.localStorage = { getItem: (k) => store[k] ?? null, setItem: (k, v) => { store[k] = v } }
  globalThis.window = { location: { search: '' } }
  assert.equal(loadDemo(), false)
  saveDemo(true)
  assert.equal(loadDemo(), true)
  globalThis.window = { location: { search: '?demo=0' } }
  assert.equal(loadDemo(), false)
  globalThis.window = { location: { search: '?demo=1' } }
  saveDemo(false)
  assert.equal(loadDemo(), true)
})
