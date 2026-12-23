import { percent } from '../utils'

function MetricBar({ label, hint, value, baseline }) {
  const changed = baseline !== null && Math.abs(value - baseline) >= 0.005
  const delta = changed ? value - baseline : 0

  return (
    <div className="lr-metric" title={hint}>
      <div className="lr-metric-head">
        <span>{label}</span>
        <strong>
          {percent(value)}
          {changed && (
            <em className={delta > 0 ? 'up' : 'down'}>
              {delta > 0 ? ' ▲' : ' ▼'}
              {Math.abs(Math.round(delta * 100))}
            </em>
          )}
        </strong>
      </div>
      <div className="lr-bar">
        <div className="lr-bar-fill" style={{ width: percent(value) }} />
        {baseline !== null && (
          <div
            className="lr-bar-baseline"
            style={{ left: percent(baseline) }}
            title={`При λ = 1: ${percent(baseline)}`}
          />
        )}
      </div>
    </div>
  )
}

export default function MetricsPanel({ metrics, baselineMetrics, addedCount, total }) {
  if (!metrics) return null
  const base = baselineMetrics || null

  return (
    <div className="lr-metrics" aria-live="polite">
      <div className="lr-metrics-title">
        <strong>Как выглядит эта подборка</strong>
        <span>тонкая черта на шкале — подборка при λ = 1 (только релевантность)</span>
      </div>

      <MetricBar
        label="Разнообразие жанров"
        hint="Средняя непохожесть фильмов подборки по жанрам (ILD)"
        value={metrics.genre_diversity}
        baseline={base ? base.genre_diversity : null}
      />
      <MetricBar
        label="Релевантность"
        hint="Средняя близость фильмов к лучшим кандидатам модели"
        value={metrics.mean_relevance}
        baseline={base ? base.mean_relevance : null}
      />

      <div className="lr-facts">
        <div>
          <strong>{metrics.n_genres}</strong>
          <span>
            жанров в подборке
            {base && base.n_genres !== metrics.n_genres && ` (при λ = 1: ${base.n_genres})`}
          </span>
        </div>
        <div>
          <strong>
            {addedCount} из {total}
          </strong>
          <span>фильмов заменено ради разнообразия</span>
        </div>
      </div>
    </div>
  )
}
