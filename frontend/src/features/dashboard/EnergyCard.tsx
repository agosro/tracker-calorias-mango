import type { Day } from '../../shared/api/diary.ts'
import { Mango, type MangoState } from '../../shared/components/Mango.tsx'
import { formatGrams, formatKcal } from '../../shared/utils/format.ts'
import { MEALS } from '../../shared/utils/meals.ts'
import { MEAL_DOTS, MEAL_STROKES } from './mealColors.ts'

const RADIUS = 108
const LENGTH = 2 * Math.PI * RADIUS

interface Props {
  day: Day
  isToday: boolean
  onEditGoals: () => void
}

/** El anillo reparte las calorías del día entre las comidas. */
export function EnergyCard({ day, isToday, onEditGoals }: Props) {
  // El anillo completo es el objetivo, o lo consumido si ya lo pasó
  const whole = Math.max(day.goals.kcal, day.total.kcal)
  const left = Math.round(day.remaining.kcal)
  const arcs = day.meals.map((meal, index) => {
    const share = (kcal: number) => (kcal / whole) * LENGTH
    const before = day.meals.slice(0, index).reduce((sum, m) => sum + m.total.kcal, 0)
    return { kind: meal.kind, length: share(meal.total.kcal), offset: share(before) }
  })
  const [mood, message] = moodOf(day, isToday)

  return (
    <section className="on-hero rounded-[32px] bg-hero p-5 text-hero-ink">
      <div className="flex items-center justify-between gap-2">
        <h2 className="display-type text-[20px] font-extrabold">
          {isToday ? 'Energía de hoy' : 'Energía del día'}
        </h2>
        <button
          className="rounded-full border border-hero-ink/35 px-3.5 py-1.5 text-[13px] font-semibold"
          onClick={onEditGoals}
        >
          Cambiar objetivo
        </button>
      </div>
      <div className="relative mx-auto my-2 max-w-[270px]">
        <svg viewBox="0 0 270 270" className="w-full -rotate-90 fill-none stroke-[17px]">
          <circle cx="135" cy="135" r={RADIUS} className="stroke-hero-ink/15" />
          {arcs
            .filter((arc) => arc.length > 0)
            .map((arc) => (
              <circle
                key={arc.kind}
                cx="135"
                cy="135"
                r={RADIUS}
                className={MEAL_STROKES[arc.kind]}
                strokeDasharray={`${Math.max(arc.length - 3, 1)} ${LENGTH}`}
                strokeDashoffset={-arc.offset}
              />
            ))}
        </svg>
        <p className="absolute inset-0 flex flex-col items-center justify-center">
          <b className="display-type text-[52px] font-extrabold">
            {Math.abs(left).toLocaleString('es-AR')}
          </b>
          <span>kcal {left < 0 ? 'por encima' : 'te quedan'}</span>
          <span className="text-[13px] text-hero-mute">
            {formatKcal(day.total.kcal)} de {formatKcal(day.goals.kcal)}
          </span>
        </p>
      </div>
      <ul className="flex flex-wrap justify-center gap-x-3.5 gap-y-1.5 text-[12px]">
        {MEALS.map(([kind, name]) => (
          <li key={kind} className="flex items-center gap-1.5">
            <span className={`size-2.5 rounded-[3px] ${MEAL_DOTS[kind]}`} aria-hidden="true" />
            {name}
          </li>
        ))}
      </ul>
      <div className="mt-3.5 flex items-end gap-2.5">
        <Mango state={mood} animated large />
        <p className="flex-1 rounded-[18px_18px_18px_4px] bg-say px-3.5 py-2.5 text-[14px] font-semibold text-on-say">
          {message}
        </p>
      </div>
    </section>
  )
}

/** Cómo está Mango y qué dice, según lo que falta del día. */
function moodOf({ total, goals, remaining }: Day, isToday: boolean): [MangoState, string] {
  if (total.kcal === 0) {
    const text = isToday
      ? 'Todavía no anotaste nada. ¿Arrancamos con lo último que comiste?'
      : 'Este día no tiene nada anotado. Lo podés completar.'
    return ['thinking', text]
  }
  if (Math.abs(remaining.kcal) <= goals.kcal * 0.05) {
    return ['success', isToday ? '¡Llegaste a tu objetivo de hoy!' : 'Ese día llegaste al objetivo.']
  }
  if (remaining.kcal < 0) {
    return ['idle', `Vas ${formatKcal(-remaining.kcal)} por encima. Un día no define nada.`]
  }
  if (isToday && remaining.protein > 15) {
    return ['idle', `Te faltan ${formatGrams(remaining.protein)} de proteína.`]
  }
  return ['idle', '¡Buen ritmo! Seguimos anotando.']
}
