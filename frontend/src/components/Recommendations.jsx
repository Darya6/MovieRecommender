import { useEffect, useState } from 'react'
import * as api from '../api'
import { diffRecommendations, displayTitle } from '../utils'
import LambdaPanel from './LambdaPanel'
import MetricsPanel from './MetricsPanel'
import RecommendationCard from './RecommendationCard'

function ModeSwitch({ mode, onChange, likedCount }) {
  return (
    <div className="lr-mode" role="tablist" aria-label="Источник профиля">
      <button
        type="button"
        role="tab"
        aria-selected={mode === 'user'}
        className={mode === 'user' ? 'active' : ''}
        onClick={() => onChange('user')}
      >
        Пользователь из датасета
      </button>
      <button
        type="button"
        role="tab"
        aria-selected={mode === 'profile'}
        className={mode === 'profile' ? 'active' : ''}
        onClick={() => onChange('profile')}
      >
        Мой профиль{likedCount > 0 ? ` · ${likedCount}` : ''}
      </button>
    </div>
  )
}

function UserPicker({ samples, userId, onChange }) {
  const [draft, setDraft] = useState('')

  return (
    <div className="lr-profile-row">
      <label>
        Пример пользователя
        <select value={userId ?? ''} onChange={(e) => onChange(Number(e.target.value))}>
          {samples.map((u) => (
            <option key={u.user_id} value={u.user_id}>
              №{u.user_id} · {u.history_len} фильмов в истории
            </option>
          ))}
          {userId != null && !samples.some((u) => u.user_id === userId) && (
            <option value={userId}>№{userId}</option>
          )}
        </select>
      </label>

      <form
        onSubmit={(e) => {
          e.preventDefault()
          if (draft.trim() && Number(draft) > 0) onChange(Number(draft))
        }}
      >
        <label>
          или номер пользователя
          <input
            type="number"
            min="1"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            placeholder="например, 24"
          />
        </label>
        <button type="submit">Показать</button>
      </form>
    </div>
  )
}

function ProfileChips({ liked, onRemove, onEdit }) {
  if (liked.length === 0) {
    return (
      <div className="lr-empty">
        <p>
          Выберите несколько фильмов, которые вам нравятся, и система сразу подберёт похожие.
          Чем больше фильмов, тем точнее подборка (достаточно трёх-пяти).
        </p>
        <button type="button" className="primary-button" onClick={onEdit}>
          Выбрать фильмы
        </button>
      </div>
    )
  }

  return (
    <div className="lr-liked">
      <div className="lr-chips-row">
        {liked.map((movie) => (
          <span className="lr-liked-chip" key={movie.movie_id}>
            {displayTitle(movie.title)}
            <button type="button" aria-label={`Убрать ${displayTitle(movie.title)}`} onClick={() => onRemove(movie)}>
              ×
            </button>
          </span>
        ))}
      </div>
      <button type="button" className="lr-link" onClick={onEdit}>
        ＋ Добавить фильмы
      </button>
    </div>
  )
}

export default function Recommendations({
  config,
  demo,
  mode,
  onModeChange,
  liked,
  onRemoveLiked,
  onEditLiked,
  onSelectMovie,
}) {
  const recommended = config?.default_lambda ?? 0.7
  // В обычном режиме профиль один — собранный пользователем; выбор пользователя датасета — только в демо
  const activeMode = demo ? mode : 'profile'
  const modelName = config?.model ?? 'модель'

  const [samples, setSamples] = useState([])
  const [userId, setUserId] = useState(null)
  const [lambdaValue, setLambdaValue] = useState(null)

  const [current, setCurrent] = useState({ key: null, groupKey: null, data: null, error: null })
  const [baseline, setBaseline] = useState({ groupKey: null, data: null })

  const lambda = lambdaValue ?? recommended
  const activeUserId = userId ?? samples[Math.floor(samples.length / 2)]?.user_id ?? null
  const likedIds = liked.map((m) => m.movie_id)
  const likedKey = likedIds.join(',')

  // Профиль, для которого строится подборка (null — подборку строить не из чего)
  const groupKey =
    activeMode === 'user'
      ? activeUserId != null
        ? `u:${activeUserId}`
        : null
      : likedIds.length > 0
        ? `p:${likedKey}`
        : null
  const requestKey = groupKey ? `${groupKey}|${lambda}` : null

  useEffect(() => {
    const controller = new AbortController()
    api
      .getSampleUsers(6, controller.signal)
      .then((data) => setSamples(data.users || []))
      .catch(() => {})
    return () => controller.abort()
  }, [])

  function fetchRecommendations(value, signal) {
    return activeMode === 'user'
      ? api.getUserRecommendations(activeUserId, value, signal)
      : api.getCustomRecommendations(likedIds, value, signal)
  }

  // Подборка при текущем λ (с задержкой, чтобы не слать запрос на каждое движение ползунка)
  useEffect(() => {
    if (!requestKey) return undefined
    const controller = new AbortController()

    const timer = setTimeout(async () => {
      try {
        const data = await fetchRecommendations(lambda, controller.signal)
        setCurrent({ key: requestKey, groupKey, data, error: null })
      } catch (error) {
        if (error.name === 'AbortError') return
        setCurrent({ key: requestKey, groupKey, data: null, error })
      }
    }, 300)

    return () => {
      clearTimeout(timer)
      controller.abort()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [requestKey])

  // Эталон для сравнения: подборка «только релевантность» (λ = 1), один раз на профиль
  useEffect(() => {
    if (!groupKey || !demo) return undefined
    const controller = new AbortController()

    fetchRecommendations(1, controller.signal)
      .then((data) => setBaseline({ groupKey, data }))
      .catch(() => {})

    return () => controller.abort()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [groupKey])

  const isCurrent = current.key === requestKey
  const sameProfile = current.groupKey === groupKey
  const loading = requestKey !== null && !isCurrent
  const shown = sameProfile ? current : null
  const error = shown?.error
  const data = shown?.data
  const baselineData = demo && baseline.groupKey === groupKey ? baseline.data : null

  const recommendations = data?.recommendations ?? []
  const diff =
    baselineData && lambda < 1
      ? diffRecommendations(recommendations, baselineData.recommendations)
      : { addedIds: new Set(), dropped: [] }

  const unknownUser = error && error.status === 404 && activeMode === 'user'

  const isNewUser = !demo && liked.length === 0

  return (
    <div className="personalized-block">
      <div className="personalized-header">
        <div>
          <span className="eyebrow">ДЛЯ ВАС</span>
          <h2>Персональные рекомендации</h2>
        </div>
        <span className="top-label">{demo ? `TOP-10 · ${modelName} + MMR` : 'TOP-10'}</span>
      </div>

      {demo && (
        <>
          <p className="lr-demo-banner">
            Режим демонстрации: можно выбрать пользователя датасета и видно, чем подборка
            отличается от подборки «только релевантность» (λ = 1).
          </p>
          <ModeSwitch mode={mode} onChange={onModeChange} likedCount={liked.length} />
          {mode === 'user' && (
            <UserPicker samples={samples} userId={activeUserId} onChange={setUserId} />
          )}
        </>
      )}

      {isNewUser && (
        <div className="lr-welcome">
          <h3>Начнём с нескольких фильмов</h3>
          <p>
            Отметьте три-пять фильмов, которые вам нравятся, и мы сразу подберём похожие,
            без регистрации и долгого обучения. Подборку можно будет настроить: больше
            самых подходящих фильмов или больше разнообразия.
          </p>
          <button type="button" className="primary-button" onClick={onEditLiked}>
            Выбрать фильмы
          </button>
        </div>
      )}

      {!isNewUser && (demo ? mode === 'profile' : true) && (
        <ProfileChips liked={liked} onRemove={onRemoveLiked} onEdit={onEditLiked} />
      )}

      {!isNewUser && (
        <LambdaPanel
          value={lambda}
          onChange={setLambdaValue}
          recommended={recommended}
          modelName={modelName}
          simple={!demo}
        />
      )}

      {!isNewUser && error && !unknownUser && <p className="error-message">{error.message}</p>}

      {unknownUser && (
        <div className="lr-empty">
          <p>
            У пользователя №{activeUserId} нет истории в обучающих данных, поэтому персональную
            подборку построить нельзя. Выберите другого пользователя или соберите свой профиль.
          </p>
          <button type="button" className="primary-button" onClick={() => onModeChange('profile')}>
            Собрать свой профиль
          </button>
        </div>
      )}

      {!isNewUser && loading && !data && !error && (
        <p className="loading-message">Подбираем фильмы для вас...</p>
      )}

      {!isNewUser && data && !error && (
        <>
          {demo && (
            <MetricsPanel
              metrics={data.metrics}
              baselineMetrics={lambda < 1 ? baselineData?.metrics : null}
              addedCount={diff.addedIds.size}
              total={recommendations.length}
            />
          )}

          <div className={loading ? 'lr-rec-grid loading' : 'lr-rec-grid'}>
            {recommendations.map((movie) => (
              <RecommendationCard
                key={movie.movie_id}
                movie={movie}
                added={diff.addedIds.has(movie.movie_id)}
                onSelect={onSelectMovie}
              />
            ))}
          </div>

          {demo && diff.dropped.length > 0 && (
            <p className="lr-dropped">
              Вместо них при λ = 1 были бы: {diff.dropped.map((m) => displayTitle(m.title)).join('; ')}.
            </p>
          )}
        </>
      )}
    </div>
  )
}
