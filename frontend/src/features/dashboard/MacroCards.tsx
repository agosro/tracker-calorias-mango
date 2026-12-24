import type { Day } from '../../shared/api/diary.ts'
import { formatMacro } from '../../shared/utils/format.ts'

const MACROS = [
  ['protein', 'Proteínas', 'bg-protein'],
  ['carbs', 'Carbos', 'bg-carbs'],
  ['fat', 'Grasas', 'bg-fat'],
] as const

export function MacroCards({ day }: { day: Day }) {
  return (
    <section className="grid grid-cols-3 gap-2.5" aria-label="Macronutrientes">
      {MACROS.map(([key, name, color]) => {
        const share = day.goals[key] ? (day.total[key] / day.goals[key]) * 100 : 0
        return (
          <div key={key} className="rounded-[20px] bg-card p-3">
            <span className="text-[13px] text-mute">{name}</span>
            <span className="display-type block text-[22px] font-extrabold">
              {formatMacro(day.total[key])}
            </span>
            <div className="mt-2 mb-1 h-2 overflow-hidden rounded-full bg-line">
              <div className={`h-full rounded-full ${color}`} style={{ width: `${Math.min(100, share)}%` }} />
            </div>
            <span className="text-[13px] text-mute">de {formatMacro(day.goals[key])}</span>
          </div>
        )
      })}
    </section>
  )
}
