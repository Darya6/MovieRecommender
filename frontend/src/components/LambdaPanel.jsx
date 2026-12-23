import { lambdaLabel } from '../utils'

const PRESETS = [
  { name: 'Точность', value: 1 },
  { name: 'Баланс', value: null }, // подставляется рекомендуемое значение
  { name: 'Разнообразие', value: 0.3 },
]

export default function LambdaPanel({ value, onChange, recommended, modelName, simple = false }) {
  const markerPosition = `${recommended * 100}%`

  return (
    <div className="lambda-panel lr-lambda">
      <div className="lambda-title">
        <strong>Настройте баланс рекомендаций</strong>
        <span aria-label="Значение λ">λ = {value.toFixed(2)}</span>
      </div>

      <p className="lr-lambda-state">{lambdaLabel(value, recommended)}</p>

      <div className="lr-slider">
        <input
          type="range"
          min="0"
          max="1"
          step="0.05"
          value={value}
          onChange={(e) => onChange(Number(e.target.value))}
          aria-label="Баланс между разнообразием и релевантностью"
        />
        <span
          className="lr-slider-marker"
          style={{ left: markerPosition }}
          title={`Рекомендуемое значение ${recommended}: подобрано на валидационной выборке`}
        />
      </div>

      <div className="lambda-labels">
        <span>← Больше разнообразия</span>
        <span>Больше релевантности →</span>
      </div>

      <div className="lr-presets">
        {PRESETS.map((preset) => {
          const target = preset.value ?? recommended
          return (
            <button
              key={preset.name}
              type="button"
              className={Math.abs(value - target) < 0.001 ? 'lr-preset active' : 'lr-preset'}
              onClick={() => onChange(target)}
            >
              {preset.name}
            </button>
          )
        })}
      </div>

      <p className="lambda-hint">
        {simple ? (
          <>
            Сдвиньте ползунок влево — в подборке будет больше непохожих друг на друга фильмов,
            вправо — только самые подходящие вам.
          </>
        ) : (
          <>
            λ = 1 — только фильмы, максимально подходящие вам; чем меньше λ, тем сильнее каждый
            следующий фильм должен отличаться от уже выбранных (алгоритм MMR поверх модели{' '}
            {modelName}). Отметка на шкале — значение, подобранное в экспериментах.
          </>
        )}
      </p>
    </div>
  )
}
