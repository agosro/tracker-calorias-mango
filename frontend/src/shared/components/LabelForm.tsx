import { useState, type FormEvent } from 'react'
import { ApiError } from '../api/client.ts'
import type { LabelFood } from '../api/foods.ts'
import { BUTTON, FIELD, SECONDARY } from './styles.ts'

const NUMBERS = [
  ['per_grams', 'La tabla es por cada (g)'],
  ['kcal', 'Calorías (kcal)'],
  ['protein', 'Proteínas (g)'],
  ['carbs', 'Carbohidratos (g)'],
  ['fat', 'Grasas (g)'],
  ['grams_per_unit', 'Una unidad pesa (g), opcional'],
] as const

type Field = (typeof NUMBERS)[number][0]

interface Props {
  /** Datos para revisar o corregir; sin ellos, el formulario arranca vacío. */
  initial?: LabelFood
  name?: string
  /** Si se está corrigiendo algo que ya comió, cuántos gramos fueron. */
  eaten?: number
  save: (food: LabelFood & { eaten_grams?: number }) => Promise<void>
  onCancel: () => void
}

export function LabelForm({ initial, name: typed = '', eaten, save: store, onCancel }: Props) {
  const [grams, setGrams] = useState(String(eaten ?? ''))
  const [name, setName] = useState(initial?.name ?? typed)
  const [values, setValues] = useState<Record<Field, string>>(() => ({
    per_grams: String(initial?.per_grams ?? 100),
    kcal: String(initial?.kcal ?? ''),
    protein: String(initial?.protein ?? ''),
    carbs: String(initial?.carbs ?? ''),
    fat: String(initial?.fat ?? ''),
    grams_per_unit: String(initial?.grams_per_unit ?? ''),
  }))
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function save(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await store({
        name: name.trim(),
        per_grams: Number(values.per_grams),
        kcal: Number(values.kcal),
        protein: Number(values.protein),
        carbs: Number(values.carbs),
        fat: Number(values.fat),
        grams_per_unit: values.grams_per_unit ? Number(values.grams_per_unit) : null,
        ...(eaten !== undefined && { eaten_grams: Number(grams) }),
      })
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : 'Algo falló. Probá de nuevo.')
      setBusy(false)
    }
  }

  return (
    <form className="flex flex-col gap-3" onSubmit={(event) => void save(event)}>
      <label className="block font-semibold">
        Nombre, como lo vas a decir
        <input
          className={`${FIELD} mt-1 font-medium`}
          minLength={2}
          maxLength={80}
          required
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
      </label>
      {eaten !== undefined && (
        <label className="block font-semibold">
          Cantidad que fue (g)
          <input
            className={`${FIELD} mt-1 font-medium`}
            type="number"
            inputMode="decimal"
            min="0.1"
            max="5000"
            step="any"
            required
            value={grams}
            onChange={(event) => setGrams(event.target.value)}
          />
        </label>
      )}
      <p className="text-[13px] text-mute">
        Abajo, los valores como figuran en el envase y para cuántos gramos son. Se guardan cada 100
        g.
      </p>
      <div className="grid grid-cols-2 items-end gap-3">
        {NUMBERS.map(([field, label]) => (
          <label key={field} className="block text-[13px] font-semibold">
            {label}
            <input
              className={`${FIELD} mt-1 text-[15px] font-medium`}
              type="number"
              inputMode="decimal"
              min="0"
              step="any"
              required={field !== 'grams_per_unit'}
              value={values[field]}
              onChange={(event) => setValues({ ...values, [field]: event.target.value })}
            />
          </label>
        ))}
      </div>
      {error && (
        <p className="text-[13px] font-semibold" role="alert">
          {error}
        </p>
      )}
      <div className="flex justify-end gap-2">
        <button type="button" className={SECONDARY} onClick={onCancel}>
          Volver
        </button>
        <button className={BUTTON} disabled={busy}>
          Guardar alimento
        </button>
      </div>
    </form>
  )
}
