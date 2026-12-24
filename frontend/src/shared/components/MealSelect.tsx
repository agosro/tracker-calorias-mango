import type { MealKind } from '../api/chat.ts'
import { MEALS } from '../utils/meals.ts'
import { FIELD } from './styles.ts'

interface Props {
  value: MealKind | ''
  onChange: (meal: MealKind) => void
}

export function MealSelect({ value, onChange }: Props) {
  return (
    <label className="block font-semibold">
      Comida
      <select
        className={`${FIELD} mt-1 font-medium`}
        required
        value={value}
        onChange={(event) => onChange(event.target.value as MealKind)}
      >
        <option value="" disabled>
          Elegí la comida
        </option>
        {MEALS.map(([kind, name]) => (
          <option key={kind} value={kind}>
            {name}
          </option>
        ))}
      </select>
    </label>
  )
}
