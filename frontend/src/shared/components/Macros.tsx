import type { Nutrition } from '../api/chat.ts'
import { formatMacro } from '../utils/format.ts'

export function Macros({ values }: { values: Nutrition }) {
  return (
    <div className="flex flex-wrap gap-x-3 gap-y-0.5 text-[13px] font-bold whitespace-nowrap">
      <span className="text-protein">Prot. {formatMacro(values.protein)}</span>
      <span className="text-carbs">Carb. {formatMacro(values.carbs)}</span>
      <span className="text-fat">Grasas {formatMacro(values.fat)}</span>
    </div>
  )
}
