import { useState, type FormEvent } from 'react'
import type { MealKind } from '../../shared/api/chat.ts'
import { ApiError } from '../../shared/api/client.ts'
import { addEntry, searchFoods, type Day, type FoodMatch } from '../../shared/api/diary.ts'
import { formatGrams, formatKcal } from '../../shared/utils/format.ts'
import { Dialog } from '../../shared/components/Dialog.tsx'
import { GramsField } from './GramsField.tsx'
import { LabelForm } from '../../shared/components/LabelForm.tsx'
import { addLabelFood } from '../../shared/api/foods.ts'
import { MealSelect } from '../../shared/components/MealSelect.tsx'
import { Searching } from '../../shared/components/Searching.tsx'
import { BUTTON, FIELD, SECONDARY } from '../../shared/components/styles.ts'

const STATES = { raw: ' · crudo', cooked: ' · cocido', not_applicable: '' }

interface Props {
  day: string
  meal: MealKind | ''
  onSaved: (day: Day) => void
  onClose: () => void
}

export function AddDialog({ day, meal: initialMeal, onSaved, onClose }: Props) {
  const [text, setText] = useState('')
  const [matches, setMatches] = useState<FoodMatch[] | null>(null)
  const [chosen, setChosen] = useState<FoodMatch | null>(null)
  const [amount, setAmount] = useState('')
  // Si el alimento se puede contar, arranca en una unidad
  const [byUnit, setByUnit] = useState(false)
  const [meal, setMeal] = useState(initialMeal)
  const [fromLabel, setFromLabel] = useState(false)
  const [busy, setBusy] = useState(false)
  const [searching, setSearching] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function run(action: () => Promise<void>) {
    setBusy(true)
    setError(null)
    try {
      await action()
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : 'Algo falló. Probá de nuevo.')
    } finally {
      setBusy(false)
    }
  }

  const unit = chosen?.unit

  function choose(match: FoodMatch) {
    setChosen(match)
    setByUnit(Boolean(match.unit))
    setAmount(match.unit ? '1' : '')
  }

  function measureBy(units: boolean) {
    setByUnit(units)
    setAmount(units ? '1' : '')
  }

  function search(event: FormEvent) {
    event.preventDefault()
    const wanted = text.trim()
    void run(async () => {
      setChosen(null)
      setMatches(null)
      setSearching(true)
      try {
        setMatches(await searchFoods(wanted))
      } finally {
        setSearching(false)
      }
    })
  }

  function save(event: FormEvent) {
    event.preventDefault()
    if (!chosen || !meal) return
    void run(async () => {
      const { source, source_id, name, state } = chosen
      // La fuente se vuelve a consultar con el nombre guardado o con lo que se buscó
      onSaved(
        await addEntry({
          day,
          meal,
          ...(byUnit ? { units: Number(amount) } : { grams: Number(amount) }),
          source,
          source_id,
          name,
          state,
          query: chosen.query,
        }),
      )
    })
  }

  if (fromLabel) {
    return (
      <Dialog title="Datos del envase" onClose={onClose}>
        <LabelForm
          name={text}
          save={async (label) => {
            const food = await addLabelFood(label)
            // Queda elegido: solo falta decir cuánto
            setMatches([food])
            choose(food)
            setFromLabel(false)
          }}
          onCancel={() => setFromLabel(false)}
        />
      </Dialog>
    )
  }

  return (
    <Dialog title="Anotar alimento" onClose={onClose}>
      <form className="flex gap-2" onSubmit={search}>
        <input
          className={FIELD}
          type="search"
          aria-label="Alimento"
          placeholder="Buscar alimento…"
          minLength={2}
          maxLength={100}
          required
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
        <button className={SECONDARY} disabled={busy}>
          Buscar
        </button>
      </form>

      {searching && <Searching />}
      {matches?.length === 0 && <p className="mt-3">No encontré nada con ese nombre.</p>}
      {matches && matches.length > 0 && (
        <ul className="mt-3 max-h-52 overflow-auto">
          {matches.map((match) => (
            <li key={`${match.source_id}-${match.name}`} className="border-t border-line py-1">
              <button
                type="button"
                className={`w-full rounded-xl px-2.5 py-1.5 text-left ${
                  chosen === match ? 'bg-soft' : ''
                }`}
                aria-pressed={chosen === match}
                onClick={() => choose(match)}
              >
                <span className="block first-letter:uppercase">{match.name}</span>
                <span className="block text-[13px] text-mute">
                  {formatKcal(match.kcal)} cada 100 g{STATES[match.state]}
                  {match.source === 'estimate' && ' · estimado'}
                  {match.source === 'off' && ' · Open Food Facts'}
                  {match.saved && ' · ya lo usaste'}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}

      <button
        type="button"
        className="mt-2 font-bold text-primary underline"
        onClick={() => setFromLabel(true)}
      >
        Cargar datos del envase
      </button>

      <form className="mt-3.5 flex flex-col gap-3.5" onSubmit={save}>
        {unit && (
          <div className="flex gap-2" role="group" aria-label="Cómo cargar la cantidad">
            {[true, false].map((units) => (
              <button
                key={String(units)}
                type="button"
                className={`rounded-full px-3.5 py-2 text-[13px] font-bold first-letter:uppercase ${
                  byUnit === units ? 'bg-primary text-on-primary' : 'bg-soft text-primary'
                }`}
                aria-pressed={byUnit === units}
                onClick={() => measureBy(units)}
              >
                {units ? `Por ${unit.name}` : 'Por gramos'}
              </button>
            ))}
          </div>
        )}
        <GramsField
          value={amount}
          onChange={setAmount}
          label={byUnit && unit ? `Cantidad (1 ${unit.name} ≈ ${formatGrams(unit.grams)})` : undefined}
        />
        <MealSelect value={meal} onChange={setMeal} />
        {error && (
          <p className="text-[13px] font-semibold" role="alert">
            {error}
          </p>
        )}
        <div className="flex justify-end gap-2">
          <button type="button" className={SECONDARY} onClick={onClose}>
            Cancelar
          </button>
          <button className={BUTTON} disabled={busy || !chosen}>
            Anotar
          </button>
        </div>
      </form>
    </Dialog>
  )
}
