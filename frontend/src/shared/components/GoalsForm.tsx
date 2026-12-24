import { useState, type FormEvent } from 'react'
import type { Nutrition } from '../api/chat.ts'
import { ApiError } from '../api/client.ts'
import { saveGoals } from '../api/profile.ts'

const FIELDS = [
  ['kcal', 'Calorías (kcal)', 800, 6000],
  ['protein', 'Proteínas (g)', 0, 500],
  ['carbs', 'Carbohidratos (g)', 0, 900],
  ['fat', 'Grasas (g)', 0, 400],
] as const

interface Props {
  goals: Nutrition
  onSaved: () => void
}

export function GoalsForm({ goals, onSaved }: Props) {
  const [values, setValues] = useState(goals)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function save(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await saveGoals(values)
      onSaved()
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : 'Algo falló. Probá de nuevo.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="flex flex-col gap-3" onSubmit={(event) => void save(event)}>
      <div className="grid grid-cols-2 gap-3">
        {FIELDS.map(([field, label, min, max]) => (
          <label key={field} className="block text-[13px] font-semibold">
            {label}
            <input
              className="mt-1 w-full rounded-2xl border border-line bg-card px-3.5 py-2.5 text-[16px]"
              type="number"
              inputMode="numeric"
              required
              min={min}
              max={max}
              value={values[field] || ''}
              onChange={(event) => setValues({ ...values, [field]: Number(event.target.value) })}
            />
          </label>
        ))}
      </div>
      {error && (
        <p className="text-[13px] font-semibold" role="alert">
          {error}
        </p>
      )}
      <button
        className="self-end rounded-full bg-primary px-4.5 py-2.5 font-bold text-on-primary"
        disabled={busy}
      >
        Guardar objetivos
      </button>
    </form>
  )
}
