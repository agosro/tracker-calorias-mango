import { useState, type FormEvent } from 'react'
import { changeEntryState, type Entry, type MealKind } from '../../shared/api/chat.ts'
import { ApiError } from '../../shared/api/client.ts'
import { changeEntry, deleteEntry, type Day } from '../../shared/api/diary.ts'
import { Dialog } from '../../shared/components/Dialog.tsx'
import { GramsField } from './GramsField.tsx'
import { MealSelect } from '../../shared/components/MealSelect.tsx'
import { BUTTON, FIELD, SECONDARY } from '../../shared/components/styles.ts'

interface Props {
  entry: Entry
  meal: MealKind
  onSaved: (day: Day) => void
  /** Algo pudo haberse guardado a medias: hay que volver a leer el día. */
  onFailed: () => void
  onClose: () => void
}

export function EditDialog({ entry, meal: initialMeal, onSaved, onFailed, onClose }: Props) {
  const [grams, setGrams] = useState(String(entry.grams))
  const [meal, setMeal] = useState(initialMeal)
  const [state, setState] = useState(entry.state)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function run(action: () => Promise<Day>) {
    setBusy(true)
    setError(null)
    try {
      onSaved(await action())
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : 'Algo falló. Probá de nuevo.')
      setBusy(false)
      onFailed()
    }
  }

  function save(event: FormEvent) {
    event.preventDefault()
    void run(async () => {
      if (state !== entry.state && state !== 'not_applicable') {
        await changeEntryState(entry.id, state)
      }
      return changeEntry(entry.id, { grams: Number(grams), meal })
    })
  }

  function remove() {
    if (window.confirm(`¿Eliminar ${entry.name}?`)) void run(() => deleteEntry(entry.id))
  }

  return (
    <Dialog title={`Corregir ${entry.name}`} onClose={onClose}>
      <form className="flex flex-col gap-3.5" onSubmit={save}>
        <GramsField value={grams} onChange={setGrams} />
        {entry.state !== 'not_applicable' && (
          <label className="block font-semibold">
            Estado
            <select
              className={`${FIELD} mt-1 font-medium`}
              value={state}
              onChange={(event) => setState(event.target.value as Entry['state'])}
            >
              <option value="raw">Crudo</option>
              <option value="cooked">Cocido</option>
            </select>
          </label>
        )}
        <MealSelect value={meal} onChange={setMeal} />
        {error && (
          <p className="text-[13px] font-semibold" role="alert">
            {error}
          </p>
        )}
        <button
          type="button"
          className="self-start font-bold text-protein underline"
          disabled={busy}
          onClick={remove}
        >
          Eliminar
        </button>
        <div className="flex justify-end gap-2">
          <button type="button" className={SECONDARY} onClick={onClose}>
            Cancelar
          </button>
          <button className={BUTTON} disabled={busy}>
            {busy ? 'Guardando…' : 'Guardar'}
          </button>
        </div>
      </form>
    </Dialog>
  )
}
